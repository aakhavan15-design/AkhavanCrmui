"""Create a local Python 3.12 environment and install the catalog runtime."""
import argparse
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--neural",action="store_true")
    p.add_argument("--skip-browser",action="store_true")
    args = p.parse_args()
    if sys.version_info[:2] != (3,12):
        p.error("Install 64-bit Python 3.12 for the locked dependencies")
    env = ROOT/".venv"
    venv.EnvBuilder(with_pip=True).create(env)
    python = env/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
    requirements = ROOT/("requirements-neural.txt" if args.neural else "requirements.txt")
    subprocess.run([str(python),"-m","pip","install","-r",str(requirements)],check=True)
    if not args.skip_browser:
        subprocess.run([str(python),"-m","playwright","install","chromium","--only-shell"],check=True)
    subprocess.run([str(python),str(ROOT/"akhavan.py"),"verify"],check=True)


if __name__ == "__main__":
    main()
