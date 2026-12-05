"""Append the verified task closeout to its own and shared request records."""
import json
from pathlib import Path

here = Path(__file__).parent
task = here.parent
repo = task.parents[2]
proof = json.loads((here/'final-release-proof.json').read_text('utf8'))
assert proof['status'] == 'PASS'
paragraph = '- 2026-12-05 最终收口：用户明确允许短暂停止并恢复本机8081前端。原进程链及控制台宿主身份核验后，正式清理器完成app-refresh-1204残留删除，全部任务工作区登记和物理路径均清除，slot11已释放。按原脚本、cwd及受保护环境恢复前端，根进程62880/Vite65576；冷启动首次就绪超时保留，后续首页与Vite客户端HTTP200通过，48081后端和稳定发布执行器未重启。两服同一021952包运行态再次复核PASS；final-release-proof.json为PASS，任务completed，最终任务记录单独提交。无凭据输出。'
for path in (task/'request-command-log.md', repo/'docs/request-command-log.md'):
    text = path.read_text('utf8')
    assert paragraph not in text
    with path.open('a', encoding='utf8', newline='\n') as output:
        output.write('\n\n'+paragraph+'\n')
    assert paragraph in path.read_text('utf8')
entry = '''

## 最终收口验证
- GREEN: finish-authorized-frontend-closeout.py -> 正式清理app-refresh-1204 PASS；原启动脚本、cwd和环境恢复；首次120秒就绪检查FAIL，保留原进程和真实失败。Vite报告97280ms冷启动，随后首页请求49.36秒返回200；未改启动配置或再次重启。
- GREEN: verify-restored-frontend.py -> PASS；原脚本摘要一致，根进程62880、Vite65576，首页200/3667字节/3.39秒、Vite客户端200/99228字节/0.39秒；原旧进程已结束，48081进程早于停止时间且不在停止集合，发布执行器68024创建时间和稳定目录保持。
- GREEN: verify-release.py test / prod -> PASS；再次核同一2026-12-05-02-19-52、d7a029af8、operation SUCCESS、原manifest、IMAGE_TAG、双镜像、UP/200、维护关闭及全部4阶段各10项数据库契约。
- 最终证明汇总首次FAIL：Windows路径比较仅规范化左侧斜杠，导致相同目录字符串不等；改为两侧Path.resolve后严格路径比较通过，未修改执行器、路径或环境。
- GREEN: collect-final-proof.py -> PASS；两服同包与页面、原调度恢复、4个任务工作区及独立构建工作区删除、slot11释放、原本机前端恢复和稳定执行器全部闭合。task.md及最新源码子任务标记completed，最终记录单独提交，历史失败保持。
- 归属：app1204目标7e48ceec无新提交；app1205目标d7a029af8已合回int_main并752/280验证；两个维护工作区e798b1b无新提交；构建工作区d7a029af8无新提交。详细构建/验证命令、提交和删除回执见worktree-record.md及对应脚本/JSON。本任务未删除或停止范围外资源。
'''
with (task/'execution-log.md').open('a', encoding='utf8', newline='\n') as output:
    output.write(entry)
assert entry.strip() in (task/'execution-log.md').read_text('utf8')
print('PASS: verified closeout records appended with explicit UTF-8')
