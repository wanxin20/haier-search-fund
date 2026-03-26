"""Build script for PyInstaller packaging."""
import subprocess
import sys
from pathlib import Path


def main():
    spec = Path(__file__).parent / "haier-agent.spec"
    if not spec.exists():
        print(f"Error: {spec} not found")
        sys.exit(1)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        str(spec),
        "--clean",
        "--noconfirm",
        "--distpath", str(spec.parent.parent.parent / "dist"),
        "--workpath", str(spec.parent.parent.parent / "build"),
    ]
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
