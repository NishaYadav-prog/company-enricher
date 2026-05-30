from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import json
import os
from scraper import scrape_company
from ai_enricher import enrich_with_ai

app = FastAPI(title="Company Enricher API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RESULTS_FILE = "results.json"

def load_results():
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, "r") as f:
            return json.load(f)
    return []

def save_results(data):
    with open(RESULTS_FILE, "w") as f:
        json.dump(data, f, indent=2)

class EnrichRequest(BaseModel):
    url: str
    website_name: str = ""

@app.post("/enrich")
async def enrich(req: EnrichRequest):
    try:
        scraped_text = await scrape_company(req.url)
        profile = await enrich_with_ai(req.url, req.website_name, scraped_text)
        results = load_results()
        results = [r for r in results if r.get("url") != req.url]
        profile["url"] = req.url
        results.append(profile)
        save_results(results)
        return profile
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/results")
def get_results():
    return load_results()

@app.get("/health")
def health():
    return {"status": "ok"}

# Serve frontend from /static and root /
frontend_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

    @app.get("/")
    def serve_frontend():
        return FileResponse(os.path.join(frontend_path, "index.html"))
