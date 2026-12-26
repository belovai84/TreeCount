"""Refresh source copies in the legacy macOS test launcher."""
from pathlib import Path
import shutil
import tomllib

root = Path(__file__).resolve().parents[1]
dst = root / 'TreeCount.app/Contents/Resources/python'
dst.mkdir(parents=True, exist_ok=True)
if __import__("os").name == "posix":
    launcher = root / "TreeCount.app/Contents/MacOS/TreeCount"
    launcher.chmod(launcher.stat().st_mode | 0o111)
for path in root.glob('treecount*.py'):
    shutil.copy2(path, dst / path.name)

# The installer and the source package use exactly the same base dependencies.
metadata = tomllib.loads((root / "pyproject.toml").read_text())
(dst.parent / "requirements.txt").write_text(
    "# Generated from pyproject.toml by scripts/sync_legacy_bundle.py\n"
    + "\n".join(metadata["project"]["dependencies"]) + "\n",
    encoding="utf-8",
)
