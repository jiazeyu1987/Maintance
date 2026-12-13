import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
mt=root/'mt-latest-1213-followup'
sys.path[:0]=[str(mt/'ops/spug/release-center'),str(mt)]
from intruoyi_build import migration_inputs
m,r,a=migration_inputs(root/'app-latest-1213-followup')
report={'status':'PASS','migrationCount':len(m),'sourceReferenceCount':len(r),'artifactCount':len(a),'entry':'intruoyi_build.migration_inputs'}
Path(__file__).with_name('release-inputs-result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
