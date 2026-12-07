import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'mt-validated-1207/ops/spug/release-center'))
from intruoyi_build import install_frontend
os.environ['PYTHONDONTWRITEBYTECODE']='1'
executor=SimpleNamespace(root=root/'state',log=lambda job,message:print(message,flush=True))
install_frontend(executor,{'id':'validated-1207-validation'},shutil.which('pnpm.cmd'),root/'app-validated-1207/IntRuoyiFronted')
