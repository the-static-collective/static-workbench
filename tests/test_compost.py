"""Keep the standalone offline suite discoverable by Workbench's pytest invocation."""
from pathlib import Path
import subprocess
import sys


def test_compost_offline():
    subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-v"],
        cwd=Path(__file__).resolve().parents[1] / "tools" / "compost",
        check=True,
        timeout=90,
    )
