import json
from llm_client import call_groq
from processing import extract_text_from_pdf, clean_text

def parse_job_with_llm(file) -> tuple:
    text = extract_text_from_pdf(file)
    text = clean_text(text)

    prompt = f"""You are an AI that extracts structured job data.

Return ONLY valid JSON. No explanation.

Schema:
{{
  "title": string,
  "hard_skills": [{{"name": string, "related": [string], "group_id": string or null, "is_optional_group": boolean}}],
  "soft_skills": [string],
  "min_experience": number or null,
  "education": {{
    "required_terms": [string],
    "related": [string]
  }},
  "responsibilities": [string]
}}

Rules:
- hard_skills = software/tools only (e.g. AutoCAD, Revit, SketchUp, Photoshop)
- Extract ALL software names mentioned ANYWHERE in the text, including responsibilities section
- If you see a comma-separated list of software tools, extract each one individually
- related = ONLY alternative names or abbreviations of the exact same tool.
  AutoCAD → ["auto cad", "cad"]. Revit → ["autodesk revit"]. SketchUp → ["sketch up", "sketchup 3d"].
  Do NOT add broad categories like "3d modeling" or "bim".
- group_id: if skills are listed together with "or" OR as a comma list implying alternatives,
  assign same group_id string (e.g. "grp_cad"). Otherwise null.
- is_optional_group: true if the group implies "any one of these is enough", false otherwise
- required_terms MUST include Indonesian translation
- Do NOT hallucinate skills not present in the text

Job description:
{text}"""

    FALLBACK = {
        "title"           : "",
        "hard_skills"     : [],
        "soft_skills"     : [],
        "min_experience"  : None,
        "education"       : {"required_terms": [], "related": []},
        "responsibilities": []
    }

    try:
        raw    = call_groq(prompt)
        parsed = json.loads(raw)

        job_struct = {
            "title"           : str(parsed.get("title", "")),
            "hard_skills"     : parsed.get("hard_skills", []),
            "soft_skills"     : parsed.get("soft_skills", []),
            "min_experience"  : parsed.get("min_experience"),
            "education"       : parsed.get("education", {"required_terms": [], "related": []}),
            "responsibilities": parsed.get("responsibilities", [])
        }

        return job_struct, text

    except Exception as e:
        print(f"[ERROR] Failed parsing LLM output: {e}")
        return FALLBACK, text