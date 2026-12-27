"""Read-only classification relative to the actual two programs, never the checkout."""
import re
import subprocess

from backend_patch_contract import validate_changes
from executor import require
from intruoyi_release_contract import COMMIT_PATTERN, REMOTE_PATTERN

FRONT = 'IntRuoyiFronted/'
BACK = 'IntRuoyiBackend/'
UI_SOURCE = re.compile(r'IntRuoyiFronted/src/.+\.(?:vue|[jt]sx?|s?css|less|svg|png|webp|jpe?g|gif|woff2?)$')
CONTRACT = re.compile(
    r'@(?:[\w.]+\.)?(?:PostConstruct|PreDestroy|EventListener|Scheduled|Enable\w+|Configuration\w*|'
    r'Bean|Value|TableName|TableField|TableId|DS|MapperScan)\b|ApplicationRunner|CommandLineRunner|'
    r'InitializingBean|Flyway|Liquibase|\b(?:create|alter|drop|truncate)\s+(?:table|index|view|database)\b',
    re.I)


def fetch_tip(config, run):
    remote = config.get('sourceRemote')
    require(isinstance(remote, str) and REMOTE_PATTERN.fullmatch(remote), '未登记固定源码远端')
    ref = 'refs/heads/int_main'
    command = ['git', '-C', config['repo']]
    try:
        run(command + ['remote', 'get-url', remote])
        run(command + ['fetch', '--no-tags', '--no-recurse-submodules', '--no-write-fetch-head',
                       remote, ref + ':refs/remotes/' + remote + '/int_main'])
        tip = run(command + ['rev-parse', '--verify', 'refs/remotes/' + remote + '/int_main^{commit}']).decode().strip()
        advertised = run(command + ['ls-remote', '--exit-code', '--refs', remote, ref]).decode().split()
    except Exception:
        raise ValueError('拉取登记远端 int_main 失败，检查执行器的 Git 连接和权限') from None
    require(COMMIT_PATTERN.fullmatch(tip) and advertised == [tip, ref], '远端 int_main 已变化，请重新分析')
    return tip


def classify(paths, java_diff):
    reasons, modules, sides, ignored = [], set(), set(), []
    for path in paths:
        if path.startswith(('doc/tasks/', 'docs/')) and path.endswith('.md'):
            ignored.append(path)
            continue
        if UI_SOURCE.fullmatch(path):
            sides.add('frontend')
            modules.add('/'.join(path.split('/')[:4]))
        elif path.startswith(BACK):
            try:
                validate_changes([path])
            except ValueError as error:
                reasons.append(str(error))
                continue
            sides.add('backend')
            modules.add('/'.join(path.split('/')[:2]))
        else:
            reasons.append('超出可增量发布的源码范围 · ' + path)
    if CONTRACT.search(java_diff):
        reasons.append('Java 差异涉及启动、调度、配置、数据映射或数据库契约')
    mode = 'full' if reasons else 'joint' if len(sides) == 2 else next(iter(sides), 'none')
    return dict(mode=mode, reasons=reasons, modules=sorted(modules), ignoredDocumentation=ignored,
                changedFiles=[p for p in paths if p not in ignored])


def verified_target(git, base, remote):
    """A divergent local tip must be exactly Git's clean merge, including parent order."""
    common = git('merge-base', base, remote)
    if common == base:
        return remote
    require(common != remote, '远端 int_main 落后于运行版本，禁止增量覆盖')
    local = git('rev-parse', '--verify', 'refs/heads/int_main^{commit}')
    require(COMMIT_PATTERN.fullmatch(local)
            and git('rev-list', '--parents', '-n1', local).split() == [local, base, remote],
            '本地 int_main 必须以测试服运行版本和远端最新 int_main 为唯一两个父提交，顺序不可交换')
    try:
        tree = git('merge-tree', '--write-tree', base, remote)
    except (RuntimeError, subprocess.CalledProcessError) as error:
        raise ValueError('int_main 合并有冲突或无法复算，禁止增量覆盖') from error
    require(COMMIT_PATTERN.fullmatch(tree) and tree == git('rev-parse', '--verify', local+'^{tree}'),
            '本地 int_main 与复算合并树不一致，禁止附加改动')
    return local


def source_delta(git, front, back, remote):
    """A previously patched side may be ahead, but must not hide unrelated changes."""
    for revision in (front, back, remote):
        require(isinstance(revision, str) and COMMIT_PATTERN.fullmatch(revision), '程序缺少完整源码提交')
    base, drift = front, False
    if front != back:
        common = git('merge-base', front, back)
        require(common in (front, back), '前后端不在同一源码历史')
        base, side = (back, FRONT) if common == front else (front, BACK)
        drift = bool(git('diff', '--no-ext-diff', '--name-only', '-z', common, base, '--', side))
    target = verified_target(git, base, remote)
    # --no-renames keeps both paths. Raw modes prevent symlinks or gitlinks masquerading as code.
    entries = git('diff', '--no-ext-diff', '--raw', '--no-renames', '-z', base, target, '--').rstrip('\0').split('\0')
    if entries == ['']:
        entries = []
    require(len(entries) % 2 == 0, 'Git 文件清单不完整')
    paths, unsafe = [], False
    for row, path in zip(entries[::2], entries[1::2]):
        old, new, _, _, status = row[1:].split()
        unsafe |= (old not in ('100644', '000000') or new not in ('100644', '000000')
                   or status not in ('A', 'M', 'D') or any(ord(c) < 32 for c in path))
        paths.append(path)
    java = ''
    if any(p.startswith(BACK) and p.endswith('.java') for p in paths):
        raw = git('diff', '--no-ext-diff', '--no-textconv', '--no-renames', '--unified=0',
                  base, target, '--', ':(glob)IntRuoyiBackend/**/*.java')
        unsafe |= 'Binary files ' in raw
        java = '\n'.join(line for line in raw.splitlines() if line.startswith(('+', '-')))
    result = classify(paths, java)
    if drift:
        result['reasons'].append('两端现有提交之间包含未部署到另一端的变化')
    if unsafe:
        result['reasons'].append('包含特殊文件、权限变化或无法检查的二进制差异')
    if result['reasons']:
        result['mode'] = 'full'
    return dict(result, baseGitCommit=base, remoteGitCommit=remote, gitCommit=target)
