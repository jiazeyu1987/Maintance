"""Preserve the failed observer, then align it with the committed date/button UI."""
import hashlib
import json
from pathlib import Path
import subprocess

task = Path(__file__).resolve().parent
base = Path('C:/SpugHandoff/release/private/validated-test-prod-20261207')
candidate = Path('C:/SpugHandoff/release/app-validated-1207')
relative = 'IntRuoyiFronted/src/components/ReleaseInfoDock/ReleaseInfoDock.vue'
source = (candidate / relative).read_text(encoding='utf-8')
committed = subprocess.run(['git', '-C', str(candidate), 'show', 'b711b76a329bf79ea66d79e85c1ee404ad573c09:' + relative], capture_output=True, check=True).stdout.decode('utf-8')
assert source == committed.replace('\r\n', '\n')
assert "currentReleaseTag.value.slice(0, 10)" in source
assert 'class="release-info-dock__version"' in source and 'class="release-info-dock__refresh"' in source
test = base / 'pages-test'
archive = test / 'failed-original-dock'
archive.mkdir()
preserved = []
for name in ('menu-page-check.cjs', 'menu-page.private.json', 'menu-page.private.png', 'menu-page-progress.private.json'):
    raw = (test / name).read_bytes()
    with (archive / name).open('xb') as stream:
        stream.write(raw)
    assert (archive / name).read_bytes() == raw
    preserved.append({'name': name, 'sha256': hashlib.sha256(raw).hexdigest()})
old = "const dock=page.getByTestId('release-info-dock').getByRole('button');if((await dock.innerText()).trim()!==tag)throw Error('PAGE_RELEASE_TAG_MISMATCH');"
new = "const dockRoot=page.getByTestId('release-info-dock');const dock=dockRoot.locator('button.release-info-dock__version');if((await dock.innerText()).trim()!==tag.slice(0,10))throw Error('PAGE_RELEASE_DATE_MISMATCH');if(!(await dockRoot.getByRole('button',{name:'刷新',exact:true}).isVisible()))throw Error('PAGE_REFRESH_CONTROL_MISSING');"
records = []
node = 'C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
for folder in (test, base / 'prod/pages-prod-acceptance'):
    script = folder / 'menu-page-check.cjs'
    raw = script.read_bytes()
    with (folder / 'menu-page-check.before-version-dock.cjs').open('xb') as stream:
        stream.write(raw)
    text = raw.decode('utf-8').replace('\r\n', '\n')
    assert text.count(old) == 1
    updated = text.replace(old, new)
    assert "releaseInfo?.releaseTag!==tag||releaseInfo?.sourceCommit!==process.argv[4]" in updated
    with script.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write(updated)
    assert script.read_text(encoding='utf-8') == updated
    subprocess.run([node, '--check', str(script)], capture_output=True, check=True)
    records.append({'script': str(script), 'beforeSha256': hashlib.sha256(raw).hexdigest(),
                    'afterSha256': hashlib.sha256(script.read_bytes()).hexdigest()})
report = {'status': 'SYNTAX_PASS_AWAITING_REAL_UI', 'sourceCommit': 'b711b76a329bf79ea66d79e85c1ee404ad573c09',
          'componentSha256': hashlib.sha256(committed.encode('utf-8')).hexdigest(), 'preservedFailure': preserved,
          'scripts': records, 'scope': 'Observer only; visible date and separate refresh control match committed UI. Exact metadata tag/commit and actual changelog checks remain required.'}
(task / 'dock-observer-update.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'status': report['status'], 'scripts': len(records), 'preservedFiles': len(preserved)}))
