"""Derive this installation from the previously exercised atomic installer."""
from pathlib import Path
task=Path(__file__).resolve().parent
repo=task.parents[3]
text=(repo/'doc/tasks/20261207-release-pipeline-optimization/install-pipeline.py').read_text('utf-8')
start=text.index("BASE = ");end=text.index("NODE = ",start)
text=text[:start]+'''BASE = '2db8d911961834daf930e15caf1178b378516d58'
FILES = [PREFIX + name for name in ('intruoyi_executor.py', 'intruoyi_runtime.py',
    'intruoyi_runtime_agent.py', 'intruoyi_remote.py', 'registered_operational_events.py')]
NEW_FILES = {PREFIX+'registered_operational_events.py'}
'''+text[end:]
text=text.replace("worktree = Path(__file__).resolve().parents[3]  # main maintenance repository, not a presumed worktree", "worktree = ROOT / 'mt-events-install-1208'")
start=text.index('    ui_original = ');end=text.index('    for name, raw in candidate.items():',start)
text=text[:start]+'''    assert args.commit == '219577b0d7d4d7b7801c551ed4922612d3263461'
    assert not git('status','--porcelain').strip()
    main_repo = task.parents[3]
    subprocess.run(['git','-C',str(main_repo),'merge-base','--is-ancestor',args.commit,'HEAD'],check=True,capture_output=True)
    for report in ('integration-result.json','main-regression.json','install-regression.json','live-readonly-install-result.json'):
        assert json.loads((task/report).read_text('utf-8'))['status']=='PASS'
'''+text[end:]
text=text.replace('psutil.Process(69876)','psutil.Process(66224)').replace('1796616290.325044','1796635286.079358')
text=text.replace("    assert identity(config)['application']['id'] == 'intruoyi'", """    assert identity(config)['application']['id'] == 'intruoyi'
    contract=json.loads((ROOT/'private/final-test-prod-20261208/prod/operational-event-registration.private.json').read_text('utf-8'))
    assert 'registeredOperationalEvents' not in config['targets']['prod']
    from registered_operational_events import digest,require_release_window
    live=json.loads((task/'live-readonly-install-result.json').read_text('utf-8'))
    assert digest(contract)==live['contractSha256']
    config['targets']['prod']['registeredOperationalEvents']=contract
    config_candidate=(json.dumps(config,ensure_ascii=False,indent=2)+'\\n').encode('utf-8')
    from intruoyi_runtime import Runtime
    proof=Runtime(config).observe('prod')['operationalEventProof']
    assert proof['contractSha256']==live['contractSha256'] and proof['fullSchemaSha256']==live['fullSchemaSha256']
    require_release_window(proof,max(3600,config.get('operationTimeout',3600))+600)
    original_bundle=Path('C:/Users/D01021/Documents/spug-handoff-work-20261030/package/integrity.json')
    original_bundle_pin=sha(original_bundle.read_bytes())""",1)
start=text.index('    assert (SOURCE/UI_FILE).read_bytes() == ui_original');end=text.index('    plan = dict',start)
text=text[:start]+text[end:]
text=text.replace('uiDelivery=ui_delivery,','contractSha256=live[\'contractSha256\'], originalBundleManifestSha256=original_bundle_pin,')
text=text.replace('configurationChanged=False','configurationChanged=True')
text=text.replace("backup = ROOT / 'private/release-pipeline-20261207'","backup = ROOT / 'private/final-test-prod-20261208/prod/operational-events-install'")
text=text.replace("    (backup / 'ui-original-test.cjs').write_bytes(ui_test_original)\n    (backup / 'ui-delivery.json').write_text(json.dumps(ui_delivery, indent=2)+'\\n', encoding='utf-8')\n",'')
needle="    (backup / 'entries.json').write_text(json.dumps(entries), encoding='utf-8')"
text=text.replace(needle,"""    staged_config=backup/'staged/config.json'
    staged_config.write_bytes(config_candidate)
    entries.append(dict(target=str(CONFIG),staged=str(staged_config),backup=str(backup/'replaced-config'),reference=str(CONFIG)))
"""+needle)
text=text.replace('    process.suspend()',"""    with (task/'execution-log.md').open('a',encoding='utf-8') as stream:
        stream.write('\\nGREEN: experience-preflight -> PASS; committed dependency closure, both 184-test suites, real read-only event proof, idle state, exact original process/files/config, SQLite backup, atomic replacement and ACL probe verified. Install only five runtime files and the approved event registration.\\n')
    process.suspend()""")
text=text.replace("    assert CONFIG.read_bytes() == config_raw, 'Private configuration changed'", "    assert CONFIG.read_bytes() == config_candidate, 'Candidate configuration differs'\n    assert sha(original_bundle.read_bytes())==original_bundle_pin")
text=text.replace("configurationPreserved=CONFIG.read_bytes()==config_raw", "configurationPreservedExceptApprovedContract=CONFIG.read_bytes()==config_candidate")
(task/'install-events.py').write_text(text,encoding='utf-8')
compile(text,'install-events.py','exec')
print('Prepared atomic installer')
