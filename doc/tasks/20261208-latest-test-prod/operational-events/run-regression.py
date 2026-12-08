import json,re,subprocess,sys
from pathlib import Path
task=Path(__file__).parent;mode=sys.argv[1];assert mode in ('main','install')
work=Path('C:/SpugHandoff/release')/('mt-operational-events-1208' if mode=='main' else 'mt-events-install-1208')
modules='test_registered_operational_events test_operational_event_workflow test_direct_release test_intruoyi_runtime test_technical_verification test_release_precheck test_registered_backend_network test_source_runtime test_source_binding_entry test_database_contract_gate test_resume_test_tail test_three_server_schema test_pending_opening_entry test_runtime_metadata_entry test_target_registration'.split()
commit=subprocess.check_output(['git','-C',str(work),'rev-parse','HEAD']).decode().strip()
assert not subprocess.check_output(['git','-C',str(work),'status','--porcelain']).strip()
run=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest',*modules],cwd=work/'ops/spug/release-center',capture_output=True,timeout=180)
log=run.stdout+run.stderr
private=Path('C:/SpugHandoff/release/private/final-test-prod-20261208/prod')
(private/('event-'+mode+'-regression.log')).write_bytes(log)
counts=re.findall(rb'Ran (\d+) tests? in ',log)
report=dict(status='PASS' if run.returncode==0 else 'FAIL',commit=commit,modules=modules,
            tests=int(counts[-1]) if counts else None,exitCode=run.returncode,
            skipped=bool(re.search(rb'skipped[= ]',log)))
(task/(mode+'-regression.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
if run.returncode:print(log.decode('utf-8',errors='replace'))
raise SystemExit(run.returncode)
