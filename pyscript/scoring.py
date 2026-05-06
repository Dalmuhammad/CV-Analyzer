import math
import re
from rapidfuzz import fuzz

# fuzzy match
def _fuzzy_match(candidate_skills: set, terms: set, threshold: int = 85) -> bool:
    for c_skill in candidate_skills:
        for term in terms:
            if fuzz.ratio(c_skill, term) >= threshold:
                return True
    return False

# skill match
def skill_match_score(candidate_skills: set, terms: set) -> float:
    """
    1.0 = exact match
    0.8 = fuzzy match (typo tolerance)
    0.7 = partial/substring match
    0.0 = no match
    """
    for term in terms:
        for c in candidate_skills:
            if term == c:
                return 1.0
            if term in c or c in term:
                return 0.7

    # Fuzzy fallback
    if _fuzzy_match(candidate_skills, terms):
        return 0.8

    return 0.0

# education match
def edu_match_score(field: str, terms: list) -> float:
    """
    Return best similarity score between field and required terms
    """
    if not field:
        return 0.0

    field = field.lower()
    scores = []

    for term in terms:
        term = term.lower()

        # exact / substring
        if term in field or field in term:
            scores.append(1.0)
            continue

        # fuzzy
        ratio = fuzz.partial_ratio(field, term)
        if ratio >= 85:
            scores.append(0.9)
        elif ratio >= 70:
            scores.append(0.7)

    return max(scores) if scores else 0.0

#main scoring
def calculate_dynamic_score(candidate: dict, job: dict) -> dict:
    candidate_skills = set(s.lower() for s in candidate.get("skills", []))
    job_hard_skills  = job.get("hard_skills", [])

    # hard skills
    skill_scores  = []
    matched_names = []
    missing_names = []

    for skill in job_hard_skills:
        name    = skill.get("name", "")
        related = [r.lower() for r in skill.get("related", [])]
        terms   = set([name.lower()] + related)

        score = skill_match_score(candidate_skills, terms)
        skill_scores.append(score)

        if score > 0:
            matched_names.append(name)
        else:
            missing_names.append(name)

    # hard_score = (sum(skill_scores) / len(skill_scores)) * 100 if job_hard_skills else 70
    hard_score = (sum(1 for s in skill_scores if s > 0) / len(skill_scores)) * 100 if skill_scores else 70

    # experience
    exp_candidate = float(candidate.get("experience_years") or 0)
    exp_required  = float(job.get("min_experience") or 1)

    if exp_candidate > 0:
        exp_score = 100 * (1 - math.exp(-exp_candidate / exp_required))
    else:
        exp_score = 0

    exp_score = min(exp_score, 100)

    # education
    edu_data = candidate.get("education") or {}

    if isinstance(edu_data, str):
        edu_field = edu_data.lower().strip()
    else:
        edu_field = (edu_data.get("field") or "").lower().strip()

    edu_field = re.sub(r'\(.*?\)', '', edu_field)
    edu_field = re.sub(r'[^a-zA-Z\s]', '', edu_field)
    edu_field = ' '.join(edu_field.split())
    edu_field = edu_field.strip().lower()

    job_edu        = job.get("education", {}) or {}
    required_terms = [r.lower() for r in job_edu.get("required_terms", [])]
    related_terms  = [r.lower() for r in job_edu.get("related", [])]

    FILLER_WORDS = [
        "degree in", "bachelor of", "master of", "diploma in",
        "sarjana", "jurusan", "program studi", "s1", "s2", "d3",
        "a related field", "or a related field", "related field"
    ]

    def strip_filler(text: str) -> str:
        for f in FILLER_WORDS:
            text = text.replace(f, "")
        text = re.sub(r'[^a-zA-Z\s]', '', text)
        text = ' '.join(text.split())
        return text.strip().lower()

    required_terms_clean = [strip_filler(t) for t in required_terms]
    related_terms_clean  = [strip_filler(t) for t in related_terms]

    # filter kosong setelah strip
    required_terms_clean = [t for t in required_terms_clean if t]
    related_terms_clean  = [t for t in related_terms_clean  if t]

    # exact / substring match
    required_match = any(
        term in edu_field or edu_field in term or
        fuzz.partial_ratio(edu_field, term) >= 80
        for term in required_terms_clean
    )

    related_match = any(
        term in edu_field or edu_field in term or
        fuzz.partial_ratio(edu_field, term) >= 80
        for term in related_terms_clean
    )

    # fuzzy fallback
    if not required_match:
        required_match = any(
            fuzz.ratio(edu_field, term) >= 85
            for term in required_terms_clean
        )

    if not related_match:
        related_match = any(
            fuzz.ratio(edu_field, term) >= 85
            for term in related_terms_clean
        )

    # edu score
    if required_match:
        edu_score = 100
    elif related_match:
        edu_score = 70
    elif edu_field:
        edu_score = 40
    else:
        edu_score = 0

    # total weight
    raw_total = (
        0.4 * hard_score +
        0.3 * exp_score +
        0.2 * edu_score
    )

    
    # bonus
    skill_diversity = min(len(candidate_skills) / 10, 1)
    bonus = 10 * skill_diversity

    total = min(raw_total + bonus, 100)

    # confidence
    if job_hard_skills:
        skill_coverage = sum(1 for s in skill_scores if s > 0) / len(skill_scores)
    else:
        skill_coverage = 0.7

    confidence = (
        0.5 * skill_coverage +
        0.3 * min(exp_candidate / exp_required, 1) +
        0.2 * (1 if edu_score >= 70 else 0)
    )

    # level
    if total >= 80:
        level = "Strong Match"
    elif total >= 65:
        level = "Good Match"
    elif total >= 45:
        level = "Partial Match"
    else:
        level = "Not Qualified"

    return {
        "total": round(total),
        "level": level,
        "confidence": round(confidence, 2),
        "breakdown": {
            "hard_skill": round(hard_score),
            "experience": round(exp_score),
            "education": round(edu_score),
            "bonus": round(bonus, 1)
        },
        "detail": {
            "matched_skills": matched_names,
            "missing_skills": missing_names,
            "skills_matched": f"{len(matched_names)}/{len(job_hard_skills)}" if job_hard_skills else "N/A"
        }
    }

#recomendation
def _score_to_recommendation(score: int) -> str:
    if score >= 80: return "Highly Recommended"
    if score >= 65: return "Recommended"
    if score >= 45: return "Consider"
    return "Reject"

# #Insight
# def generate_insight(candidate: dict, job: dict, score_result: dict) -> dict:
#     exp_candidate = float(candidate.get("experience_years") or 0)
#     exp_required  = float(job.get("min_experience") or 1)
#     ratio         = exp_candidate / exp_required if exp_required else 0

#     matched        = len(score_result["detail"]["matched_skills"])
#     missing        = len(score_result["detail"]["missing_skills"])
#     total_required = matched + missing

#     skill_coverage = (matched / total_required) if total_required > 0 else 0
#     hard_score     = score_result["breakdown"]["hard_skill"]
#     edu_score      = score_result["breakdown"]["education"]

#     # labelling
#     if ratio >= 3 and hard_score >= 85:
#         fit_label = "Overqualified"
#     elif ratio >= 3:
#         fit_label = "Overqualified (Skill Gap)"
#     elif ratio >= 1 and hard_score >= 80:
#         fit_label = "Well Qualified"
#     elif ratio >= 1:
#         fit_label = "Qualified (Skill Gap)"
#     elif ratio >= 0.5 and hard_score >= 80:
#         fit_label = "Potential"
#     elif ratio >= 0.5:
#         fit_label = "Underqualified"
#     else:
#         fit_label = "Not Qualified"

#     # risk
#     risk_map = {
#         "Overqualified": "Medium",
#         "Overqualified (Skill Gap)": "Medium",
#         "Well Qualified": "Low",
#         "Qualified (Skill Gap)": "Medium",
#         "Potential": "Medium",
#         "Underqualified": "High",
#         "Not Qualified": "Very High"
#     }

#     hiring_risk = risk_map.get(fit_label, "Medium")

#     # short note
#     if fit_label == "Overqualified":
#         note = "Strong experience and skills above requirement."
#     elif fit_label == "Overqualified (Skill Gap)":
#         note = f"High experience but {missing} skill gap(s)."
#     elif fit_label == "Well Qualified":
#         note = "Good balance of experience and skills."
#     elif fit_label == "Qualified (Skill Gap)":
#         note = f"Meets experience, missing {missing} skill(s)."
#     elif fit_label == "Potential":
#         note = "Strong skills but limited experience."
#     elif fit_label == "Underqualified":
#         note = "Below experience with some skill gaps."
#     else:
#         note = "Does not meet core requirements."

#     # flagging
#     flags = []

#     if ratio >= 3:
#         flags.append("High experience")
#     if skill_coverage == 1:
#         flags.append("Full skill match")
#     if missing > 0:
#         flags.append(f"{missing} skill gap(s)")
#     if edu_score >= 90:
#         flags.append("Relevant education")

#     # output
#     return {
#         "fit_label": fit_label,
#         "risk": hiring_risk,
#         "note": note,
#         "skill_coverage": f"{round(skill_coverage * 100)}%",
#         "exp_ratio": f"{ratio:.1f}x",
#         "flags": flags
#     }
def generate_insight(candidate: dict, job: dict, score_result: dict) -> dict:

    exp_candidate = float(candidate.get("experience_years") or 0)
    exp_required  = float(job.get("min_experience") or 1)
    ratio         = exp_candidate / exp_required if exp_required else 0

    missing       = score_result["detail"]["missing_skills"]
    has_skill_gap = len(missing) > 0   # ← pakai ini, bukan hard_score

    matched        = len(score_result["detail"]["matched_skills"])
    total_required = matched + len(missing)
    skill_coverage = (matched / total_required) if total_required > 0 else 0

    edu_score = score_result["breakdown"]["education"]

    # --- FIT LABEL ---
    if ratio >= 3 and not has_skill_gap:
        fit_label = "Overqualified"
    elif ratio >= 3 and has_skill_gap:
        fit_label = "Overqualified (Skill Gap)"
    elif ratio >= 1 and not has_skill_gap:
        fit_label = "Well Qualified"
    elif ratio >= 1 and has_skill_gap:
        fit_label = "Qualified (Skill Gap)"
    elif ratio >= 0.5 and not has_skill_gap:
        fit_label = "Potential"
    elif ratio >= 0.5 and has_skill_gap:
        fit_label = "Underqualified"
    else:
        fit_label = "Not Qualified"

    # --- RISK ---
    risk_map = {
        "Overqualified"         : "Medium",
        "Overqualified (Skill Gap)": "Medium",
        "Well Qualified"        : "Low",
        "Qualified (Skill Gap)" : "Medium",
        "Potential"             : "Medium",
        "Underqualified"        : "High",
        "Not Qualified"         : "Very High"
    }
    hiring_risk = risk_map.get(fit_label, "Medium")

    # --- NOTE ---
    note_map = {
        "Overqualified"            : "Strong experience and skills above requirement.",
        "Overqualified (Skill Gap)": "{} skill gap(s) despite high experience.".format(len(missing)),
        "Well Qualified"           : "Good balance of experience and skills.",
        "Qualified (Skill Gap)"    : "Meets experience, missing {}.".format(", ".join(missing)),
        "Potential"                : "Strong skills but limited experience.",
        "Underqualified"           : "Below experience with some skill gaps.",
        "Not Qualified"            : "Does not meet core requirements."
    }
    note = note_map.get(fit_label, "")

    # --- FLAGS ---
    flags = []
    if ratio >= 3:
        flags.append("High experience")
    if not has_skill_gap:
        flags.append("Full skill match")
    if has_skill_gap:
        flags.append("{} skill gap(s)".format(len(missing)))
    if edu_score >= 90:
        flags.append("Relevant education")

    return {
        "fit_label"    : fit_label,
        "risk"         : hiring_risk,
        "note"         : note,
        "skill_coverage": "{}%".format(round(skill_coverage * 100)),
        "exp_ratio"    : "{:.1f}x".format(ratio),
        "flags"        : flags
    }