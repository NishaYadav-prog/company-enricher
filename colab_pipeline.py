# ================================================================
# COMPANY INTELLIGENCE PIPELINE — Hackathon Subtask 1
# 100% FREE — Uses Google Gemini API (free tier)
# Get free key at: https://aistudio.google.com/app/apikey
# ================================================================
# Copy each section below into a separate Google Colab cell
# ================================================================


# ==== CELL 1: Install Dependencies (run this first) ====
# Paste in Colab and run:
# !pip install -q beautifulsoup4 google-generativeai httpx


# ==== CELL 2: Imports ====
import json
import re
import time
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from difflib import SequenceMatcher
import google.generativeai as genai


# ==== CELL 3: Set Your FREE Gemini API Key ====
# Get it free at: https://aistudio.google.com/app/apikey
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY_HERE"  # <-- paste your key here

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")
print("✅ Gemini configured successfully")


# ==== CELL 4: Scraping Utilities ====
TARGET_KEYWORDS = [
    "about", "about-us", "company", "who-we-are", "our-story",
    "contact", "contact-us", "get-in-touch",
    "services", "solutions", "what-we-do", "offerings", "products",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

def fuzzy_score(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def score_url(url):
    path = urlparse(url).path.lower().strip("/")
    parts = re.split(r"[-_/]", path)
    best = 0.0
    for part in parts:
        for kw in TARGET_KEYWORDS:
            s = fuzzy_score(part, kw)
            if s > best:
                best = s
    return best

def clean_html(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script","style","noscript","header","footer",
                     "nav","aside","form","iframe","img","svg","meta","link","button"]):
        tag.decompose()
    for tag in soup.find_all(True, class_=re.compile(
            r"cookie|banner|popup|modal|overlay|ad-|advertisement", re.I)):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text[:8000]

def extract_links(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    links = set()
    base_domain = urlparse(base_url).netloc
    for a in soup.find_all("a", href=True):
        full = urljoin(base_url, a["href"].strip())
        if urlparse(full).netloc == base_domain:
            links.add(full)
    return list(links)

def get_sitemap_urls(sitemap_text, base_url):
    urls = re.findall(r"<loc>(.*?)</loc>", sitemap_text)
    base_domain = urlparse(base_url).netloc
    return [u for u in urls if urlparse(u).netloc == base_domain]

def safe_fetch(url, timeout=15):
    for _ in range(2):
        try:
            with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=timeout) as c:
                r = c.get(url)
                if r.status_code == 200:
                    return r.text
        except Exception:
            time.sleep(1)
    return None

print("✅ Scraping utilities loaded")


# ==== CELL 5: Main Scraper Function ====
def scrape_company(url):
    """
    3-approach smart scraper:
    1. sitemap.xml + fuzzy URL matching
    2. Homepage link crawl + fuzzy matching
    3. Fallback: homepage only
    """
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    collected, visited, candidates = [], set(), []

    # Approach 1: Sitemap
    sitemap_text = safe_fetch(urljoin(base, "/sitemap.xml"))
    if sitemap_text and "<loc>" in sitemap_text:
        all_urls = get_sitemap_urls(sitemap_text, base)
        scored = sorted([(score_url(u), u) for u in all_urls], reverse=True)
        candidates = [u for s, u in scored[:6] if s > 0.4]

    # Approach 2: Homepage
    hp = safe_fetch(url)
    if hp:
        collected.append(f"[Homepage]\n{clean_html(hp)}")
        visited.add(url)
        if not candidates:
            links = extract_links(hp, base)
            scored = sorted([(score_url(u), u) for u in links], reverse=True)
            candidates = [u for s, u in scored[:6] if s > 0.35]

    # Approach 3: Fetch top candidate pages
    for cu in candidates[:4]:
        if cu in visited:
            continue
        time.sleep(0.5)
        html = safe_fetch(cu)
        if html:
            collected.append(f"[Page: {urlparse(cu).path}]\n{clean_html(html)}")
            visited.add(cu)

    if not collected:
        return "No content could be scraped."

    return ("\n\n---\n\n".join(collected))[:12000]

print("✅ Scraper loaded")


# ==== CELL 6: AI Enrichment Function ====
def enrich_with_ai(url, scraped_text):
    prompt = f"""You are a precise business intelligence analyst.
Extract structured company information from scraped website text.

CRITICAL RULES:
1. NEVER invent or hallucinate contact details. Only use what is explicitly in the text.
2. Return ONLY valid JSON — no markdown, no backticks, no extra explanation.
3. Use "" for missing string fields, [] for missing array fields.

Website URL: {url}

--- SCRAPED CONTENT ---
{scraped_text}
--- END ---

Return EXACTLY this JSON and nothing else:
{{
  "website_name": "short website or brand name",
  "company_name": "full legal or trading company name",
  "address": "full physical address if found, else empty string",
  "mobile_number": "primary phone number if found, else empty string",
  "mail": ["list of email addresses found"],
  "core_service": "one sentence describing the main service or product",
  "target_customer": "who are their primary customers or clients",
  "probable_pain_point": "the likely business problem their customers face",
  "outreach_opener": "Hi team, [1-2 sentence personalized opener using real info from the site]"
}}"""

    response = model.generate_content(prompt)
    raw = response.text.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        profile = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        profile = json.loads(match.group()) if match else {}

    # Guarantee schema stability
    defaults = {
        "website_name": url, "company_name": "", "address": "",
        "mobile_number": "", "mail": [], "core_service": "",
        "target_customer": "", "probable_pain_point": "", "outreach_opener": ""
    }
    for k, v in defaults.items():
        if k not in profile:
            profile[k] = v
    if isinstance(profile.get("mail"), str):
        profile["mail"] = [profile["mail"]] if profile["mail"] else []

    return profile

print("✅ AI enricher loaded")


# ==== CELL 7: MAIN PIPELINE — JUDGES RUN THIS CELL ====
def run_pipeline():
    """
    Asks for a JSON array of URLs via input prompt.
    Scrapes and enriches each. Prints + saves results.json
    """
    print("="*60)
    print("COMPANY INTELLIGENCE PIPELINE")
    print("="*60)
    raw_input_str = input(
        "\nPaste your URL array (JSON format) then press Enter:\n"
        "Example: [\"https://stripe.com\", \"https://notion.so\"]\n\n> "
    ).strip()

    try:
        urls = json.loads(raw_input_str)
        assert isinstance(urls, list), "Must be a JSON array"
        assert all(isinstance(u, str) for u in urls), "All items must be strings"
    except Exception as e:
        print(f"\n❌ Invalid input: {e}")
        print("Expected: [\"https://company1.com\", \"https://company2.com\"]")
        return

    print(f"\n📋 Processing {len(urls)} URL(s)...\n")
    results = []

    for i, url in enumerate(urls):
        print(f"🔍 [{i+1}/{len(urls)}] {url}")
        try:
            print("   ↳ Scraping...")
            text = scrape_company(url)
            print(f"   ↳ Scraped {len(text)} chars. Sending to Gemini...")
            profile = enrich_with_ai(url, text)
            results.append(profile)
            print(f"   ✅ {profile.get('company_name') or profile.get('website_name', 'Done')}")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            results.append({
                "website_name": url, "company_name": "", "address": "",
                "mobile_number": "", "mail": [], "core_service": "",
                "target_customer": "", "probable_pain_point": "",
                "outreach_opener": "", "error": str(e)
            })
        if i < len(urls) - 1:
            time.sleep(1)

    print("\n" + "="*60)
    print("📤 FINAL OUTPUT:")
    print("="*60 + "\n")
    output = json.dumps(results, indent=2, ensure_ascii=False)
    print(output)

    with open("results.json", "w") as f:
        f.write(output)
    print("\n✅ Saved to results.json")
    return results

# Run it!
results = run_pipeline()
