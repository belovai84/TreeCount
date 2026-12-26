"""Exercise the independent installer/launcher in a simulated relocated app."""
import os, shutil, subprocess, tempfile, unittest, tomllib
from pathlib import Path

HERE=Path(__file__).resolve().parent
@unittest.skipUnless(os.name == "posix", "macOS shell launcher test")
class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.home=self.root/'Pretend Home';self.home.mkdir()
        self.bundle=self.root/'Random Translocated Directory/TreeCount.app';self.bundle.parent.mkdir()
        shutil.copytree(HERE/'TreeCount.app',self.bundle)
        self.launcher=self.bundle/'Contents/MacOS/TreeCount'
        self.setup=self.bundle/'Contents/MacOS/setup-runtime.sh'
        self.env=os.environ.copy();self.env.update(HOME=str(self.home),TREECOUNT_NO_DIALOGS='1')
        self.log=self.home/'Library/Logs/TreeCount.log'
        self.runtime=self.home/f'Library/Application Support/TreeCount/runtime-v1-{os.uname().machine}'
    def run_script(self,script,env=None):
        return subprocess.run([str(script)],env=env or self.env,cwd='/',capture_output=True,timeout=15)
    def create_runtime(self):
        p=self.runtime/'bin/python';p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text('#!/bin/bash\nset -eu\nif [ "$1" = "-c" ]; then exit 0; fi\ntest -r "$1"\ntest -r "$(dirname "$1")/treecount_crowns.py"\ntest "$PWD" = "$HOME"\nprintf "SMOKE SCRIPT PRESENT\\n"\n');p.chmod(0o755)
        (self.runtime/'.treecount-ready').touch()
    def test_relocated_bundle_without_downloads_or_previous_app(self):
        self.create_runtime()
        self.assertFalse((self.home/'Downloads').exists())
        r=self.run_script(self.launcher)
        self.assertEqual(r.returncode,0,r.stderr);s=self.log.read_text()
        self.assertIn(str(self.runtime/'bin/python'),s)
        self.assertIn('SMOKE SCRIPT PRESENT',s)
        self.assertIn(str(self.bundle/'Contents/Resources/python/treecount_v09.py'),s)
    def test_old_environment_no_longer_used(self):
        p=self.home/'Downloads/TreeCount-v0.3/.venv/bin/python';p.parent.mkdir(parents=True)
        p.write_text('#!/bin/bash\ntouch "$HOME/old-was-run"\nexit 0\n');p.chmod(0o755)
        r=self.run_script(self.launcher)
        self.assertEqual(r.returncode,3);self.assertFalse((self.home/'old-was-run').exists())
        self.assertIn('Installera TreeCount.command',self.log.read_text())
    def fake_base(self):
        # Simulates venv creation and records package installation; no internet.
        p=self.root/'Fake base Python'
        p.write_text("""#!/bin/bash
set -eu
if [ "$1" = "-c" ]; then exit 0; fi
test "$1" = "-m"
test "$2" = "venv"
mkdir -p "$3/bin"
cat > "$3/bin/python" <<'PYTHON'
#!/bin/bash
set -eu
if [ "$1" = "-c" ]; then exit 0; fi
if [ "$1" = "-m" ]; then
    printf '%s\\n' "$*" >> "$HOME/install-calls"
    if [ "${FAIL_PIP:-0}" = 1 ]; then exit 9; fi
    exit 0
fi
test -r "$1"
test "$PWD" = "$HOME"
printf "SMOKE SCRIPT PRESENT\\n"
PYTHON
chmod +x "$3/bin/python"
""");p.chmod(0o755)
        return dict(self.env,TREECOUNT_PYTHON=str(p))
    def test_clean_install_and_second_run_offline(self):
        env=self.fake_base()
        r=self.run_script(self.setup,env)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertTrue((self.runtime/'.treecount-ready').is_file())
        calls=(self.home/'install-calls').read_text()
        self.assertIn('--only-binary=:all:',calls)
        self.assertIn('requirements.txt',calls)
        # Second setup doesn't call pip, even when pip would fail.
        self.assertEqual(self.run_script(self.setup,dict(env,FAIL_PIP='1')).returncode,0)
        self.assertEqual((self.home/'install-calls').read_text(),calls)
        self.assertEqual(self.run_script(self.launcher,dict(env,FAIL_PIP='1')).returncode,0)
    def test_failed_install_never_marked_ready_and_can_retry(self):
        env=self.fake_base()
        r=self.run_script(self.setup,dict(env,FAIL_PIP='1'))
        self.assertNotEqual(r.returncode,0)
        self.assertFalse((self.runtime/'.treecount-ready').exists())
        self.assertEqual(self.run_script(self.launcher).returncode,3)
        self.assertEqual(self.run_script(self.setup,env).returncode,0)
        self.assertTrue((self.runtime/'.treecount-ready').exists())
    def test_missing_python_clear_error(self):
        r=self.run_script(self.setup,dict(self.env,TREECOUNT_PYTHON=str(self.root/'missing')))
        self.assertEqual(r.returncode,3)
        self.assertIn(b'python.org/downloads/macos',r.stderr)
    def test_dependencies_match_project_metadata(self):
        requirements=(self.bundle/'Contents/Resources/requirements.txt').read_text().splitlines()
        expected=tomllib.loads((HERE/'pyproject.toml').read_text())['project']['dependencies']
        self.assertEqual([x for x in requirements if x and not x.startswith('#')],expected)

if __name__=='__main__':unittest.main()
