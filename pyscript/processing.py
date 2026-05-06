import pdfplumber
import re
import json
from typing import Optional, Tuple
from llm_client import call_groq

#================================
# get the file
#================================
def extract_text_from_pdf(pdf_path: str) -> str:
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(
                x_tolerance=3,
                y_tolerance=3,
                keep_blank_chars=False,
                use_text_flow=False
            )

            if not words:
                text += (page.extract_text() or "") + "\n"
                continue

            x_midpoint = page.width / 2
            left_words  = [w for w in words if w["x1"] <= x_midpoint]
            right_words = [w for w in words if w["x0"] >= x_midpoint]

            is_two_column = len(right_words) > 20 and len(left_words) > 20 and \
                            len(right_words) / max(len(left_words), 1) > 0.3

            if not is_two_column:
                text += (page.extract_text() or "") + "\n"
                continue

            def words_to_text(word_list):
                lines = {}
                for w in word_list:
                    y_key = round(w["top"] / 5) * 5
                    lines.setdefault(y_key, []).append(w)
                result = []
                for y in sorted(lines.keys()):
                    line_words = sorted(lines[y], key=lambda w: w["x0"])
                    result.append(" ".join(w["text"] for w in line_words))
                return "\n".join(result)

            text += words_to_text(left_words) + "\n"
            text += words_to_text(right_words) + "\n"

    return text


#================================
# cleaning
#================================
def clean_text(text: str) -> str:
    text = re.sub(r'\n+', '\n', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.strip().lower()
    for pattern in [r'dibuat dengan profil jobstreet', r'jobstreet', r'profil jobstreet']:
        text = re.sub(pattern, '', text)
    return text

def clean_name(name: str) -> Optional[str]:
    if not name:
        return None
    name = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '', name)
    name = re.sub(r'\+?\d[\d\s\-]{7,}', '', name)
    name = name.strip().title()
    return name if name else None

def clean_education(edu) -> Optional[dict]:
    if not edu:
        return None

    # for string
    if isinstance(edu, str):
        edu = edu.strip()
        return {
            "degree": None,
            "field": edu.lower(),
            "university": None
        }

    # for dict
    if isinstance(edu, dict):
        degree     = edu.get("degree")
        field      = edu.get("field")
        university = edu.get("university")

        # clean field
        if isinstance(field, str):
            field = re.sub(r'\(.*?\)', '', field)  # hapus bracket
            field = field.strip().lower()

        # clean university
        if isinstance(university, str):
            university = university.strip()

        return {
            "degree": degree.lower() if isinstance(degree, str) else None,
            "field": field,
            "university": university
        }

    return None

def clean_last_position(position: str) -> Optional[str]:
    if not position:
        return None
    position = re.split(r'\s+(?:di|at|-)\s+', position, maxsplit=1)[0]
    return position.strip().title()


#================================
# extraction
#================================
def recalculate_experience(cv_text: str) -> Optional[float]:
    text = cv_text.lower()

    edu_idx = next(
        (text.find(t) for t in ["pendidikan", "education"] if text.find(t) != -1), -1
    )
    career_text = cv_text[:edu_idx] if edu_idx > 100 else cv_text

    total_months = 0
    seen = set()

    for match in re.finditer(
        r'\((\d+)\s*tahun(?:\s*(\d+)\s*bulan)?\)|\((\d+)\s*bulan\)',
        career_text, re.IGNORECASE
    ):
        raw = match.group().strip()
        if raw in seen:
            continue
        seen.add(raw)
        if match.group(1):
            total_months += int(match.group(1)) * 12 + (int(match.group(2)) if match.group(2) else 0)
        else:
            total_months += int(match.group(3))

    return round(total_months / 12, 1) if total_months > 0 else None

# career_history
def extract_career_history(cv_text: str) -> str:
    CAREER_TRIGGERS = [
        "riwayat karier", "riwayat pekerjaan", "pengalaman kerja",
        "work experience", "career history", "experience"
    ]
    END_TRIGGERS = [
        "keahlian", "skills", "pendidikan", "education",
        "bahasa", "language", "sertifikasi", "certification"
    ]

    text_lower = cv_text.lower()
    start_idx  = next(
        (text_lower.find(t) for t in CAREER_TRIGGERS if text_lower.find(t) != -1), -1
    )

    if start_idx == -1:
        return cv_text[:1500]

    end_idx = next(
        (text_lower.find(t, start_idx + 50) for t in END_TRIGGERS
         if text_lower.find(t, start_idx + 50) != -1),
        len(cv_text)
    )

    return cv_text[start_idx:end_idx].strip()


#================================
# normalization
#================================
SKILL_ALIASES = {
    # === ADOBE ===
    "adobe photoshop": "Photoshop",
    "photoshop": "Photoshop",
    "ps": "Photoshop",

    "adobe illustrator": "Illustrator",
    "illustrator": "Illustrator",
    "ai": "Illustrator",

    "adobe indesign": "InDesign",
    "indesign": "InDesign",
    "id": "InDesign",

    # === MICROSOFT ===
    "ms office": "Microsoft Office",
    "microsoft office": "Microsoft Office",
    "office": "Microsoft Office",

    "excel": "Microsoft Excel",
    "ms excel": "Microsoft Excel",

    "word": "Microsoft Word",
    "ms word": "Microsoft Word",

    "powerpoint": "Microsoft PowerPoint",
    "ppt": "Microsoft PowerPoint",

    # === CAD / ARCHITECTURE ===
    "autocad": "AutoCAD",
    "auto cad": "AutoCAD",
    "cad": "AutoCAD",

    "sketchup": "SketchUp",
    "sketch up": "SketchUp",

    "revit architecture": "Revit",
    "revit": "Revit",

    "vray": "V-Ray",
    "v-ray": "V-Ray",

    "lumion": "Lumion",
    "twinmotion": "Twinmotion",

    # === GENERAL TECH ===
    "python": "Python",
    "py": "Python",

    "sql": "SQL",

    "tableau": "Tableau",
    "power bi": "Power BI",
}

def normalize_skills(skills: list) -> list:
    result = {}

    for skill in skills:
        if not isinstance(skill, str):
            continue

        raw = skill.strip().lower()

        # 1. exact alias
        if raw in SKILL_ALIASES:
            normalized = SKILL_ALIASES[raw]

        else:
            # 2. fallback → title case
            normalized = skill.strip().title()

        if normalized.lower() not in result:
            result[normalized.lower()] = normalized

    return list(result.values())


#================================
# analyze candidate
#================================
def analyse_candidate(parsed_cv: dict, job_requirement: str, career_detail: str, score_detail: dict) -> dict:

    missing_skills = score_detail["detail"]["missing_skills"]
    matched_skills = score_detail["detail"]["matched_skills"]
    skills_summary = "Matched: {}. Missing: {}.".format(
        ", ".join(matched_skills) if matched_skills else "none",
        ", ".join(missing_skills) if missing_skills else "none"
    )

    prompt = f"""You are a fair and experienced HR evaluator. Analyze this candidate against the job requirement.

JOB REQUIREMENT:
{job_requirement}

CANDIDATE PROFILE:
{json.dumps(parsed_cv, ensure_ascii=False, indent=2)}

CANDIDATE CAREER HISTORY:
{career_detail}

SKILL ANALYSIS (already verified, do not contradict this):
{skills_summary}

Return JSON with these exact fields:
- "strengths": array of strings, what the candidate clearly meets from requirements
- "gaps": array of strings, what the candidate is clearly missing
- "reason": 2-3 sentence overall summary

Evaluation rules:
- The skill analysis above is factual — if a skill is listed as Missing, it MUST appear in gaps
- Only list a gap if there is ZERO evidence in both profile and career history
- If candidate exceeds a minimum requirement, list it as a strength, never a gap
- "design and build" includes interior design, architecture, and construction work
- Do not penalize for things not explicitly required"""

    try:
        raw = call_groq(prompt)
        return json.loads(raw)
    except Exception as e:
        print(f"[ANALYSE ERROR] {e}")
        return {"strengths": [], "gaps": [], "reason": str(e)}

