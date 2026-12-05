import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).parent
VENV = ROOT / ".venv"
IS_WIN = sys.platform.startswith("win")
PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")

def run(*args, env=None):
    subprocess.check_call([str(a) for a in args], cwd=ROOT, env=env)

def load_env(path):
    env = os.environ.copy()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env

if sys.version_info < (3, 9):
    sys.exit("Python 3.9+ needed. Install it from python.org")

if not PY.exists():
    print("Creating environment...")
    venv.create(VENV, with_pip=True)

print("Installing packages (already installed ones are skipped)...")
run(PY, "-m", "pip", "install", "-r", "requirements.txt")

env_file = ROOT / ".env"
if not env_file.exists():
    shutil.copy(ROOT / ".env.example", env_file)
    print("\nOpen the .env file, fill in your values, save, then run this again.")
    sys.exit(0)

env = load_env(env_file)
host = env.get("HOST", "0.0.0.0") or "0.0.0.0"
port = env.get("PORT", "8765") or "8765"
print(f"\nStarting Sparlio on http://{host}:{port} (also try http://127.0.0.1:{port})")
run(
    PY,
    "-m",
    "uvicorn",
    "main:app",
    "--host",
    host,
    "--port",
    str(port),
    "--reload",
    env=env,
)
