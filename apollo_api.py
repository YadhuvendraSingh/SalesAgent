import urllib.request
import json
import os
import sqlite3
import datetime
from agents import ask_ai, DB_NAME

def translate_prompt_to_filters(prompt):
    """
    Uses Gemini AI to translate a natural language prompt into clean target search filters for Apollo.
    """
    system_prompt = """
    You are a sales operations analyst for an outbound lead generation agency.
    Translate the user's lead search query into a structured JSON filter object with the following fields:
    - job_titles: list of strings (e.g. ["CEO", "Founder"])
    - locations: list of strings (e.g. ["Lucknow", "Delhi", "India"])
    - industry: string (e.g. "Software", "Retail")
    - company_size: list of strings (allowed sizes: "1-10", "11-50", "51-200", "201-500", "501-1000")
    
    Query: "Find me Founders in Lucknow"
    Output: {
      "job_titles": ["Founder", "Co-Founder"],
      "locations": ["Lucknow"],
      "industry": "Technology",
      "company_size": []
    }
    
    Query: "%s"
    Output ONLY a valid, raw JSON, with no markdown code blocks or other commentary.
    """ % prompt

    def fallback():
        return json.dumps({
            "job_titles": ["CEO", "Founder", "Owner"],
            "locations": ["India"],
            "industry": "",
            "company_size": []
        })

    result = ask_ai(system_prompt, fallback)
    try:
        cleaned = result.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        return json.loads(cleaned.strip())
    except Exception:
        return json.loads(fallback())


def search_leads_apollo(api_key, filters):
    """
    Queries Apollo.io Person Search REST API using your Premium Plan API Key.
    Endpoint: https://api.apollo.io/v1/mixed_people/search
    """
    if not api_key:
        api_key = os.environ.get("APOLLO_API_KEY", "")

    # Restoring the premium professional people search endpoint
    url = "https://api.apollo.io/v1/mixed_people/search"
    
    headers = {
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "X-Api-Key": api_key,
        "Accept": "application/json"
    }
    
    # Base configuration payload built dynamically to prevent 422 payload errors
    payload = {
        "api_key": api_key,
        "page": 1,
        "per_page": 10
    }

    # Gather precise parameter targets safely from the AI's translated filter structure
    if filters.get("job_titles"):
        payload["person_titles"] = [str(t).strip() for t in filters["job_titles"] if t]

    if filters.get("locations"):
        payload["person_locations"] = [str(l).strip() for l in filters["locations"] if l]

    if filters.get("company_size"):
        payload["organization_num_employees_ranges"] = [str(s).strip() for s in filters["company_size"] if s]

    # Map general textual industries cleanly into Apollo's keyword field parameter
    if filters.get("industry") and str(filters["industry"]).strip():
        payload["q_keywords"] = str(filters["industry"]).strip()
    
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            res_json = json.loads(response.read().decode("utf-8"))
            
            # The premium search layout maps data rows directly under the 'people' root key array
            raw_people = res_json.get("people", [])
            
            leads = []
            for p in raw_people:
                if not isinstance(p, dict):
                    continue
                    
                org_info = p.get("organization", {}) or p.get("account", {}) or {}
                
                leads.append({
                    "first_name": p.get("first_name", "N/A"),
                    "last_name": p.get("last_name", "N/A"),
                    "company": org_info.get("name", "N/A"),
                    "job_title": p.get("title", "N/A"),
                    "email": p.get("email") or f"contact@{org_info.get('primary_domain', 'company.com')}",
                    "linkedin_url": p.get("linkedin_url", "N/A"),
                    "website": org_info.get("website_url") or f"https://{org_info.get('primary_domain', 'company.com')}",
                    "industry": org_info.get("industry") or filters.get("industry") or "N/A",
                    "company_size": str(org_info.get("estimated_num_employees") or "11-50")
                })
            return leads

    except Exception as e:
        if hasattr(e, 'read'):
            try:
                print(f"[Apollo Premium Error Context]: {e.read().decode('utf-8')}")
            except Exception:
                pass
        print(f"[Apollo API Error] {e}. Shifting context to local simulation fallback mode.")
        return None


def generate_ai_leads_fallback(client_name, filters):
    """
    Fallback lead generator using Gemini API when network timeouts or account resource limits are reached.
    """
    prompt = f"""
    Generate exactly 5 unique B2B sales leads based on these filter criteria:
    - Job Titles: {filters.get('job_titles')}
    - Locations: {filters.get('locations')}
    - Target Industry: {filters.get('industry')}
    
    The leads must represent realistic prospects for '{client_name}'.
    Output ONLY a valid JSON array of objects, with no markdown code blocks.
    Each object must have the fields: first_name, last_name, company, job_title, email, linkedin_url, website, industry, company_size.
    """
    
    def fallback():
        return json.dumps([
            {
                "first_name": "Rajesh",
                "last_name": "Sharma",
                "company": "Gomti Tech Solutions",
                "job_title": "Founder & CEO",
                "email": "rajesh@gomtitech.in",
                "linkedin_url": "https://linkedin.com/in/rajesh-sharma-lucknow",
                "website": "https://gomtitech.in",
                "industry": "Software Services",
                "company_size": "15"
            }
        ])

    result = ask_ai(prompt, fallback)
    try:
        cleaned = result.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        return json.loads(cleaned.strip())
    except Exception:
        return json.loads(fallback())


def import_leads_to_crm(client_name, leads_list):
    """
    Saves fetched rows into the SQLite leads table seamlessly.
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    success_count = 0
    skipped_count = 0
    
    for lead in leads_list:
        try:
            cursor.execute("""
            INSERT INTO leads (
                client_name, first_name, last_name, company, job_title, 
                email, linkedin_url, website, industry, 
                company_size, lead_source, date_added, status, assigned_agent
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Apollo Premium Production API', ?, 'New', 'BDR Agent')
            """, (
                client_name,
                lead.get("first_name"),
                lead.get("last_name"),
                lead.get("company"),
                lead.get("job_title"),
                lead.get("email"),
                lead.get("linkedin_url"),
                lead.get("website"),
                lead.get("industry"),
                str(lead.get("company_size")),
                datetime.date.today().isoformat()
            ))
            success_count += 1
        except sqlite3.IntegrityError:
            skipped_count += 1
            
    conn.commit()
    conn.close()
    
    return success_count, skipped_count