import google.generativeai as genai
import json
import re
import os

GOOGLE_API_KEY=os.getenv("GOOGLE_API_KEY")
model = genai.GenerativeModel("gemini-1.5-flash")

SYSTEM_PROMPT = """You are a precise business intelligence analyst. Extract structured company information from scraped website text.

CRITICAL RULES:
1. NEVER invent or hallucinate contact details (emails, phone numbers, addresses). Only use what is explicitly in the text.
2. Return ONLY valid JSON — no markdown fences, no backticks, no extra explanation.
3. Use empty string "" for missing string fields, empty array [] for missing array fields.
4. outreach_opener must reference something specific and real from the website content.
"""

async def enrich_with_ai(url: str, name_hint: str, scraped_text: str) -> dict:
    prompt = f"""{SYSTEM_PROMPT}

Website URL: {url}
Name hint (may be empty): {name_hint or "not provided"}

--- SCRAPED CONTENT ---
{scraped_text}
--- END ---

Return EXACTLY this JSON object and nothing else:
{{
  "website_name": "short website or brand name",
  "company_name": "full legal or trading company name",
  "address": "full physical address if found, else empty string",
  "mobile_number": "primary phone number if found, else empty string",
  "mail": ["list of email addresses found on the site"],
  "core_service": "one sentence describing the main service or product",
  "target_customer": "who are their primary customers or clients",
  "probable_pain_point": "the likely business problem their customers face that this company solves",
  "outreach_opener": "Hi team, [1-2 sentence personalized opener referencing something specific and real from their website]"
}}"""

    response = model.generate_content(prompt)
    raw = response.text.strip()

    # Strip markdown fences if Gemini adds them
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        profile = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        profile = json.loads(match.group()) if match else {}

    # Guarantee schema — never break on missing fields
    defaults = {
        "website_name": name_hint or url,
        "company_name": "",
        "address": "",
        "mobile_number": "",
        "mail": [],
        "core_service": "",
        "target_customer": "",
        "probable_pain_point": "",
        "outreach_opener": ""
    }
    for k, v in defaults.items():
        if k not in profile:
            profile[k] = v

    # Ensure mail is always a list
    if isinstance(profile.get("mail"), str):
        profile["mail"] = [profile["mail"]] if profile["mail"] else []

    return profile
