import asyncio
import httpx
import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from difflib import SequenceMatcher

TARGET_KEYWORDS = [
    "about", "about-us", "company", "who-we-are", "our-story",
    "contact", "contact-us", "get-in-touch", "reach-us",
    "services", "solutions", "what-we-do", "offerings", "products",
    "home", "index"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Connection": "keep-alive",
}

def fuzzy_score(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def score_url(url: str) -> float:
    path = urlparse(url).path.lower().strip("/")
    parts = re.split(r"[-_/]", path)
    best = 0.0
    for part in parts:
        for kw in TARGET_KEYWORDS:
            s = fuzzy_score(part, kw)
            if s > best:
                best = s
    return best

def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer",
                     "nav", "aside", "form", "iframe", "img", "svg",
                     "meta", "link", "button", "input", "select"]):
        tag.decompose()
    for tag in soup.find_all(True, class_=re.compile(
            r"cookie|banner|popup|modal|overlay|ad-|advertisement", re.I)):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text[:8000]

def extract_links(html: str, base_url: str) -> list:
    soup = BeautifulSoup(html, "html.parser")
    links = set()
    base_domain = urlparse(base_url).netloc
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        full = urljoin(base_url, href)
        if urlparse(full).netloc == base_domain:
            links.add(full)
    return list(links)

def get_sitemap_urls(sitemap_text: str, base_url: str) -> list:
    urls = re.findall(r"<loc>(.*?)</loc>", sitemap_text)
    base_domain = urlparse(base_url).netloc
    return [u for u in urls if urlparse(u).netloc == base_domain]

async def fetch(client: httpx.AsyncClient, url: str, retries=2):
    for attempt in range(retries):
        try:
            r = await client.get(url, headers=HEADERS, follow_redirects=True, timeout=15)
            if r.status_code == 200:
                return r.text
        except Exception:
            await asyncio.sleep(1)
    return None

async def scrape_company(url: str) -> str:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    collected_texts = []
    visited = set()

    async with httpx.AsyncClient(follow_redirects=True, timeout=20) as client:

        # Approach 1: Sitemap
        candidate_urls = []
        sitemap_text = await fetch(client, urljoin(base, "/sitemap.xml"))
        if sitemap_text and "<loc>" in sitemap_text:
            all_urls = get_sitemap_urls(sitemap_text, base)
            scored = sorted([(score_url(u), u) for u in all_urls], reverse=True)
            candidate_urls = [u for s, u in scored[:6] if s > 0.4]

        # Approach 2: Homepage
        homepage_html = await fetch(client, url)
        if homepage_html:
            collected_texts.append(f"[Homepage]\n{clean_html(homepage_html)}")
            visited.add(url)
            if not candidate_urls:
                links = extract_links(homepage_html, base)
                scored = sorted([(score_url(u), u) for u in links], reverse=True)
                candidate_urls = [u for s, u in scored[:6] if s > 0.35]

        # Approach 3: Fetch candidate pages
        for cu in candidate_urls[:4]:
            if cu in visited:
                continue
            await asyncio.sleep(0.5)
            html = await fetch(client, cu)
            if html:
                label = urlparse(cu).path or "/"
                collected_texts.append(f"[Page: {label}]\n{clean_html(html)}")
                visited.add(cu)

    if not collected_texts:
        return "No content could be scraped from this website."

    combined = "\n\n---\n\n".join(collected_texts)
    return combined[:12000]
