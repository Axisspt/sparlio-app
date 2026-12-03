import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).parent
VENV = ROOT / ".venv"
IS_WIN = sys.platform.startswith("win")
PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")

def run(*args):
    subprocess.check_call([str(a) for a in args], cwd=ROOT)

if sys.version_info < (3, 9):
    sys.exit("Python 3.9+ needed. Install it from python.org")

if not PY.exists():
    print("Creating environment...")
    venv.create(VENV, with_pip=True)

print("Installing packages (already installed ones are skipped)...")
run(PY, "-m", "pip", "install", "-r", "requirements.txt")

env = ROOT / ".env"
if not env.exists():
    shutil.copy(ROOT / ".env.example", env)
    print("\nOpen the .env file, fill in your values, save, then run this again.")
    sys.exit(0)

print("\nStarting at http://127.0.0.1:8000")
run(PY, "-m", "uvicorn", "main:app", "--reload")