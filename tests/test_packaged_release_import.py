"""The core container runs app.py as a top-level module, not core.app."""
from pathlib import Path
import os
import subprocess
import sys

def test_release_discovery_packaged_import(tmp_path):
    root=Path(__file__).resolve().parents[1]/"core"
    subprocess.run([sys.executable,"-c",
        "import app; assert app.core_releases.discover; assert app.module_releases.discover"],
        cwd=root,env={**os.environ,"AFTERGRID_DATA":str(tmp_path),"PYTHONDONTWRITEBYTECODE":"1"},
        check=True,timeout=30)
