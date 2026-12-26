"""Experimental native build of the lightweight, model-free edition."""
from pathlib import Path
import subprocess
import sys
import os
import tempfile

root = Path(__file__).resolve().parents[1]
args = [sys.executable, '-m', 'PyInstaller',
        '--noconfirm', '--clean', '--onedir', '--windowed',
        '--name', 'TreeCount',
        '--exclude-module', 'deepforest', '--exclude-module', 'torch',
        '--exclude-module', 'torchvision', '--exclude-module', 'lightning',
        '--collect-all', 'rasterio',
        '--collect-all', 'skimage',
        '--hidden-import', 'rasterio.vrt',
        '--hidden-import', 'rasterio.warp']
if sys.platform == 'darwin':
    args += ['--icon', str(root/'TreeCount.app/Contents/Resources/TreeCount.icns'),
             '--osx-bundle-identifier', 'org.treecount.local']
args += [str(root/'treecount_v09.py')]
subprocess.run(args, cwd=root, check=True)

# Exercise the packaged program using a fictional fixture, without cloud AI.
# This intentionally fails the workflow when a required frozen dependency is missing.
with tempfile.TemporaryDirectory() as temp:
    subprocess.run([sys.executable, str(root/'scripts/make_demo.py'), temp], check=True)
    name = ('TreeCount.exe' if sys.platform == 'win32' else 'TreeCount')
    executable = (root/'dist/TreeCount.app/Contents/MacOS/TreeCount' if sys.platform == 'darwin'
                  else root/'dist/TreeCount'/name)
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    subprocess.run([str(executable), '--smoke-test', str(Path(temp)/'synthetic_ortho.tif')],
                   cwd=temp, env=env, check=True, timeout=180)
