import json
from pathlib import Path
task=Path(__file__).resolve().parent
previous=json.loads((task/'installation-result.json').read_text('utf-8'))
target=json.loads((task/'registration-install-regression.json').read_text('utf-8'))['commit']
s=(task/'install-events.py').read_text('utf-8')
s=s.replace("BASE = '2db8d911961834daf930e15caf1178b378516d58'","BASE = '219577b0d7d4d7b7801c551ed4922612d3263461'")
start=s.index('FILES = ');end=s.index('NODE = ',start)
s=s[:start]+"FILES = [PREFIX+'intruoyi_executor.py']\nNEW_FILES = set()\n"+s[end:]
s=s.replace("assert args.commit == '219577b0d7d4d7b7801c551ed4922612d3263461'",'assert args.commit == '+repr(target))
s=s.replace("('integration-result.json','main-regression.json','install-regression.json','live-readonly-install-result.json')","('registration-integration-result.json','registration-main-regression.json','registration-install-regression.json','historical-link-result.json')")
s=s.replace('psutil.Process(66224)',f"psutil.Process({previous['newPid']})").replace('1796635286.079358',repr(previous['newCreated']))
s=s.replace("assert 'registeredOperationalEvents' not in config['targets']['prod']","assert config['targets']['prod']['registeredOperationalEvents']==contract")
s=s.replace("config_candidate=(json.dumps(config,ensure_ascii=False,indent=2)+'\\n').encode('utf-8')","config_candidate=config_raw")
s=s.replace("configurationChanged=True","configurationChanged=False")
s=s.replace("prod/operational-events-install'","prod/registration-fix-install'")
start=s.index('    staged_config=');end=s.index("    (backup / 'entries.json')",start)
s=s[:start]+s[end:]
s=s.replace('Install only five runtime files and the approved event registration.','Install only the committed registration guard; preserve existing configuration and all original records.')
s=s.replace("'installation-plan.json'","'registration-installation-plan.json'").replace("'installation-result.json'","'registration-installation-result.json'")
(task/'install-registration.py').write_text(s,encoding='utf-8');compile(s,'install-registration.py','exec')
print(target)
