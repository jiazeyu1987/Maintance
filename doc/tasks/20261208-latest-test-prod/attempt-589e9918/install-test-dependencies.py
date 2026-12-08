import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'mt-repaired-1208/ops/spug/release-center'))
from intruoyi_build import install_frontend
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',NODE_OPTIONS='--max-old-space-size=4096')
executor=SimpleNamespace(c={},root=root/'state',log=lambda job,message:print(message,flush=True))
install_frontend(executor,{'id':'repaired-1208-validation'},shutil.which('pnpm.cmd'),root/'app-repaired-1208/IntRuoyiFronted',env=env)
