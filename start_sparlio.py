import os
import getpass
import subprocess
import sys
from pathlib import Path

# Always run from the project root (this file's directory)
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)

ENV_FILE = ".env"
GITIGNORE_FILE = ".gitignore"
CURSORIGNORE_FILE = ".cursorignore"


def _ensure_ignore_patterns(path: str, patterns: list[str], label: str) -> None:
    """Append missing ignore patterns so .env never leaks to Git/AI index."""
    existing: list[str] = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            existing = [line.strip() for line in f.readlines()]
    missing = [p for p in patterns if p not in existing]
    if not missing:
        return
    with open(path, "a", encoding="utf-8") as f:
        if existing and existing[-1] != "":
            f.write("\n")
        for p in missing:
            f.write(p + "\n")
    print(f"Protected secrets in {label}: {', '.join(missing)}")


def ensure_gitignore():
    """Make sure .env / .env.* are never uploaded to GitHub or AI-indexed."""
    patterns = [".env", ".env.*", "!.env.example"]
    _ensure_ignore_patterns(GITIGNORE_FILE, patterns, ".gitignore")
    _ensure_ignore_patterns(CURSORIGNORE_FILE, patterns, ".cursorignore")


def get_or_ask_api_key():
    """Check for GEMINI_API_KEY in .env; if missing, ask secretly and save it."""
    api_key = None
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("GEMINI_API_KEY="):
                    val = line.strip().split("=", 1)[1].strip('"').strip("'")
                    if val and val != "your_new_key_here":
                        api_key = val
                        break

    if not api_key:
        print("\nNo Gemini API Key found yet.")
        print("Get a free key at: https://aistudio.google.com/apikey")
        # getpass hides what you type so nobody can see your key on screen
        api_key = getpass.getpass(
            "Paste your NEW Gemini API Key (hidden while typing) and press Enter: "
        ).strip()
        if not api_key:
            print("No key entered. Exiting.")
            sys.exit(1)

        with open(ENV_FILE, "a", encoding="utf-8") as f:
            f.write(f"\nGEMINI_API_KEY={api_key}\n")
        print("Key saved secretly to .env! You won't be asked again.\n")
    else:
        print("Private API Key loaded securely from .env.")

    os.environ["GEMINI_API_KEY"] = api_key


def start_app():
    """Automatically run the Sparlio backend (serves UI + /api/chat)."""
    port = (os.environ.get("PORT") or "8765").strip() or "8765"
    host = (os.environ.get("HOST") or "0.0.0.0").strip() or "0.0.0.0"
    print("Starting Sparlio Backend automatically...\n")
    print(f"  App:            http://127.0.0.1:{port}/")
    print(f"  Rezept AI:      http://127.0.0.1:{port}/  (Start → AI-Chat / Ersatz)")
    print(f"  AI Hilfsdienst: http://127.0.0.1:{port}/help.html#sparlio-ai-hilfsdienst")
    print(f"  Chat API:       POST /api/chat  (modes: recipe | help)\n")

    env = os.environ.copy()
    env["GEMINI_API_KEY"] = os.environ.get("GEMINI_API_KEY", "")
    env.setdefault("HOST", host)
    env.setdefault("PORT", port)

    # Prefer production entry (reads PORT/HOST from env + .env via env_bootstrap)
    if (ROOT / "server.py").exists():
        subprocess.run([sys.executable, "server.py"], env=env, cwd=str(ROOT))
    elif (ROOT / "main.py").exists():
        subprocess.run(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--host",
                host,
                "--port",
                port,
            ],
            env=env,
            cwd=str(ROOT),
        )
    else:
        print("Could not find server.py / main.py. Run your normal backend start command now!")
        sys.exit(1)


if __name__ == "__main__":
    ensure_gitignore()
    get_or_ask_api_key()
    start_app()
