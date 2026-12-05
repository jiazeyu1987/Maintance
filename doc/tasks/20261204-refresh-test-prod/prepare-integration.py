from pathlib import Path
task=Path(__file__).parent
s=(task.parent/'20261204-latest-test-prod/integrate-candidate.py').read_text(encoding='utf-8')
old="candidate=json.loads((task/'candidate-preflight.json').read_text(encoding='utf-8'))['commit']"
assert old in s
s=s.replace(old,"candidate='aa59d211c5ae27f55cf4623a14f0510a24b35afe'")
(task/'integrate-candidate.py').write_text(s,encoding='utf-8')
