"""Adapt the audited previous validation harness to this pinned candidate."""
from pathlib import Path

task=Path(__file__).resolve().parent
previous=task.parent/'20261207-evening-test-prod/attempt-b711b76a/validate.py'
source=previous.read_text(encoding='utf-8')
source=source.replace('app-validated-1207','app-latest-1208').replace('mt-validated-1207','mt-latest-1208')
source=source.replace('private/validated-test-prod-20261207','private/latest-test-prod-20261208')
source=source.replace('ba733cc848c20c6e1050999fa3a3414291118f31','b711b76a329bf79ea66d79e85c1ee404ad573c09')
source=source.replace('2026-12-07-13-09-12','2026-12-07-22-02-52')
source=source.replace("assert names\n", "assert names\n    modules=sorted({p.split('/')[1] for p in changed if '/src/test/' in p and p.endswith('Test.java')})\n")
source=source.replace("'-pl','yudao-module-mes,yudao-module-signature'", "'-pl',','.join(modules)")
source=source.replace("env['JAVA_TOOL_OPTIONS']='-Dfile.encoding=UTF-8'", "env['JAVA_TOOL_OPTIONS']='-Dfile.encoding=UTF-8'\n    env['MAVEN_OPTS']='-Xmx4096m'")
(task/'validate.py').write_text(source,encoding='utf-8')
compile(source,str(task/'validate.py'),'exec')
print('Prepared current-candidate validation harness')
