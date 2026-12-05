import getpass
import os
import subprocess
import sys

print("==================================================")
print("Welcome to Sparlio Setup Assistant!")
print("==================================================")

# 1. Install dependencies automatically
if os.path.exists("requirements.txt"):
    print("\nInstalling Python requirements...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("Dependencies installed successfully!")
    except Exception as e:
        print(f"Error installing dependencies: {e}")
elif os.path.exists("package.json"):
    print("\nFound Node.js project. Installing npm packages...")
    try:
        subprocess.check_call(["npm", "install"], shell=True)
        print("npm packages installed successfully!")
    except Exception as e:
        print(f"Error running npm install: {e}")
else:
    print("No requirements.txt or package.json found, skipping dependency installation.")

# 2. Interactive .env and API Key configuration (hidden input — never echo the key)
env_path = ".env"
if not os.path.exists(env_path):
    print("\n--------------------------------------------------")
    print("API Key Setup: Let's configure your local environment.")
    print("--------------------------------------------------")
    print("Get a free key at: https://aistudio.google.com/apikey")

    gemini_key = getpass.getpass(
        "Paste your Gemini API Key (hidden while typing) and press Enter: "
    ).strip()

    with open(env_path, "w", encoding="utf-8") as f:
        if gemini_key:
            f.write(f"GEMINI_API_KEY={gemini_key}\n")
            print("Your personal API key has been securely saved to a local .env file!")
        else:
            print("No key entered. Remember to add your API key to a .env file before running the app.")
else:
    print("\nA local .env file already exists on this machine. Skipping key configuration.")

print("\n==================================================")
print("Setup is complete! You are ready to run Sparlio.")
print("Prefer:  python start_sparlio.py")
print("Or:      python -m uvicorn main:app --host 127.0.0.1 --port 8765 --reload")
print("Then open:  http://127.0.0.1:8765/")
print("==================================================")
