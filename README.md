# Company Intelligence Enricher
## 100% FREE — No paid APIs or services required

---

## Free Tools Used
- **AI**: Google Gemini 1.5 Flash (free at aistudio.google.com)
- **Backend**: FastAPI + Python (free/open source)
- **Deployment**: Render.com free tier OR Railway.app free tier
- **Scraping**: httpx + BeautifulSoup (free/open source)

---

## Project Structure
```
company-enricher/
├── backend/
│   ├── main.py          ← FastAPI server (POST /enrich, GET /results)
│   ├── scraper.py       ← Multi-approach smart web scraper
│   ├── ai_enricher.py   ← Gemini AI enrichment
│   ├── requirements.txt
│   └── Procfile
├── frontend/
│   └── index.html       ← Full UI (no build step needed)
└── colab_pipeline.py    ← Subtask 1: paste into Google Colab
```

---

## Step 1 — Get FREE Gemini API Key
1. Go to https://aistudio.google.com/app/apikey
2. Sign in with Google
3. Click "Create API Key"
4. Copy your key

---

## Step 2 — Run Locally

```bash
# 1. Go into backend folder
cd backend

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set your free Gemini key
# Mac/Linux:
export GEMINI_API_KEY=your_key_here
# Windows CMD:
set GEMINI_API_KEY=your_key_here
# Windows PowerShell:
$env:GEMINI_API_KEY="your_key_here"

# 4. Start the server
uvicorn main:app --reload --port 8000
```

Open http://localhost:8000

---

## Step 3 — Deploy FREE on Render.com

1. Push this project to GitHub (free)
2. Go to https://render.com → Sign up free
3. Click "New" → "Web Service"
4. Connect your GitHub repo
5. Set these:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
6. Under "Environment Variables" add:
   - Key: `GEMINI_API_KEY`
   - Value: your key
7. Click Deploy → Get your free public URL

---

## Step 4 — Google Colab Setup (Subtask 1)

1. Open https://colab.research.google.com → New Notebook
2. Open `colab_pipeline.py` in a text editor
3. Create cells by splitting at each `# ==== CELL N ====` comment
4. In **Cell 3**, replace `"YOUR_GEMINI_API_KEY_HERE"` with your actual key
5. Run **Runtime → Run all**
6. When prompted in **Cell 7**, paste your URL array:
   ```
   ["https://stripe.com", "https://notion.so"]
   ```
7. Press Enter — results print and save to results.json

---

## API Reference

### POST /enrich
```json
{ "url": "https://company.com", "website_name": "Company (optional)" }
```

### GET /results
Returns array of all enriched companies.

---

## Output Schema
```json
{
  "website_name": "...",
  "company_name": "...",
  "address": "...",
  "mobile_number": "...",
  "mail": ["..."],
  "core_service": "...",
  "target_customer": "...",
  "probable_pain_point": "...",
  "outreach_opener": "..."
}
```

---

## Good Test URLs (scrape-friendly)
- https://stripe.com
- https://notion.so
- https://linear.app
- https://vercel.com
- https://railway.app
