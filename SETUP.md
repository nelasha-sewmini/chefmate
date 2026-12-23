# ChefMate AI — setup and launch

## 1. What is included
This is a working Streamlit application starter for ChefMate AI. It includes:
- AI recipe generation
- Food and ingredient photo analysis
- Ingredient substitutions
- Recipe scaling calculator
- Conversational cooking assistant with session history
- Food plating suggestions
- Restaurant menu generation
- Food cost and selling-price calculator
- Nutrition estimation
- Meal planning
- Pantry tracking and expiry-aware recipe suggestions
- Shopping-list generation
- Customer-review analysis
- International cuisine guide
- SQLite storage for pantry items and saved AI results

AI-powered features require a Gemini API key. The scaling and cost calculators work without one.

## 2. Run locally (Windows)
1. Install Python 3.10 or newer.
2. Extract this ZIP.
3. Open Command Prompt in the `chefmate_ai` folder.
4. Run:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## 3. Add your Gemini API key
Create `.streamlit/secrets.toml` and add:

```toml
GEMINI_API_KEY = "PASTE_YOUR_GEMINI_API_KEY_HERE"
```

Do not upload this file to GitHub. The included `.gitignore` excludes it.
Get a key from Google AI Studio: https://aistudio.google.com/app/apikey

Restart the app after adding the key.

## 4. Publish it on the internet
1. Create a GitHub account and a new **public** repository named `chefmate-ai`.
2. Upload `app.py`, `requirements.txt`, `README.md`, and `.gitignore`. Do not upload `.streamlit/secrets.toml` or `chefmate.db`.
3. Open https://share.streamlit.io and sign in with GitHub.
4. Choose **Create app**, select your repository, branch `main`, and file `app.py`.
5. In Advanced settings / Secrets, add your key as:
   `GEMINI_API_KEY = "your-key"`
6. Choose an available custom subdomain such as `chefmate-ai` before deploying.
7. Deploy.

Your public app will have a URL similar to `https://chefmate-ai.streamlit.app` if that subdomain is available.

## 5. Google Search
Streamlit Community Cloud documents automatic search-engine indexing for public apps, usually on a weekly basis. Use a descriptive app title and a custom subdomain. After deployment, search Google for:
`site:YOUR-SUBDOMAIN.streamlit.app`

Google controls its crawling and ranking; indexing and a high search ranking cannot be guaranteed. For a larger SEO-focused multi-page website, we can later build a separate Next.js public website and keep this Python app as its AI backend.

## 6. Important notes
- The Gemini API may have quotas, rate limits or billing requirements depending on your account and model availability.
- This starter stores SQLite data on the app filesystem. On hosted services, local files may not be durable across restarts/redeployments. For real multi-user accounts and persistent production data, connect a hosted database.
- The AI features are functional once the API key is configured, but generated food, nutrition, allergen and safety information must be checked.
- Do not use AI output as a substitute for professional food-safety standards.
