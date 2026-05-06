import json
from llm_client import call_groq
from processing import extract_text_from_pdf, clean_text

def parse_cv(file) -> dict:
    cv_text = extract_text_from_pdf(file)
    cv_text = clean_text(cv_text)

    if len(cv_text) <= 6000:
        cv_body = cv_text
    else:
        cv_body = cv_text[:4000] + "\n...\n" + cv_text[-2000:]

    prompt = f"""You are a CV parser. Extract structured information from the CV text below.

The text may be poorly formatted due to PDF column extraction — sections and words 
may appear out of order. Scan the ENTIRE text to find relevant information.

Return a single JSON object with these exact fields:

"name": 
  - The candidate's personal name only
  - Exclude job titles, roles, or designations (e.g. "Architect", "Drafter", "Engineer")
  - PDF artifacts may cause letters to appear spaced out (e.g. "A R C H I T E C T") — ignore these
  - Return only the human name (e.g. "Permana Abadi", "Dani", "John Smith")

"education":
  - Return the HIGHEST or most RECENT level only
  - If currently enrolled ("present" or ongoing year), prioritize that over completed lower-level education
  - degree: standardize to one of: "high school", "vocational", "diploma", "bachelor", "master", "phd" — or null
  - field: main field of study in English (e.g. "architecture", "civil engineering") — or null
  - university: institution name — or null
  - university: extract the FULL institution name as written in the CV, do not truncate
  - If you detect any university or college enrollment (even if text is fragmented),
    prioritize it over high school or vocational school entries
  - Keywords that indicate university: "university", "institut", "college", "fakultas", 
    "jurusan", "department of"

"experience_years":
  - Calculate total years from ALL work experience date ranges
  - Use May 2026 as today's date for any "present" entries
  - Sum all roles, round to 1 decimal
  - Return as number or null if no dates found

"skills":
  - Extract ALL technical tools and software found ANYWHERE in the CV
  - Scan every section: profile, work experience, skills, achievements
  - Normalize names (e.g. "3d sketchup" → "sketchup", "autodesk autocad" → "autocad")
  - Exclude soft skills (teamwork, communication, critical thinking, time management)
  - Return each as a lowercase string in an array
  - Never return empty array if any tools are mentioned

"last_position":
  - Most recent job title only
  - Exclude employment type words (full time, part time, freelance, contract, independent)
  - Exclude company name
  - Return as string or null

"summary":
  - 1-2 sentences summarizing the candidate's background and expertise
  - Write in third person (e.g. "Dani is a...")
  - Return as string or null

IMPORTANT: Return only valid JSON. No markdown, no explanation, no extra text.

CV TEXT:
{cv_body}"""

    try:
        raw = call_groq(prompt)
        clean = raw.strip()
        if clean.startswith("```json"):
            clean = clean[7:]
        elif clean.startswith("```"):
            clean = clean[3:]
        if clean.endswith("```"):
            clean = clean[:-3]
        clean = clean.strip()
        return json.loads(clean)
    
    except json.JSONDecodeError as e:
        return {}
    except Exception as e:
        print(f"[PARSE CV ERROR] {e}")
        return {}