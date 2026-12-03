# Sparlio App

## Local Setup
1. Install dependencies:
   pip install -r requirements.txt
2. Copy .env.example to .env and fill in your own DATABASE_URL, BREVO_API_KEY, and SENDER_EMAIL.
3. Run the server:
   uvicorn main:app --reload
4. Open http://127.0.0.1:8000 in your browser.
