import json
import os
from typing import Optional, Tuple
from llm_client import call_groq
from processing import extract_text_from_pdf, clean_text, clean_name, clean_education, clean_last_position, recalculate_experience, normalize_skills, extract_career_history, analyse_candidate
from scoring import calculate_dynamic_score, _score_to_recommendation, generate_insight
from cv_parser import parse_cv
from job_parser import parse_job_with_llm

def process_cv(input_data: str) -> Tuple[dict, str]:
    """
    Parse CV dari path PDF atau raw text.
    Return: (parsed_candidate_dict, cv_text)
    cv_text dikembalikan agar tidak extract ulang di evaluate_cv
    """
    if input_data.strip().endswith(".pdf") and os.path.exists(input_data):
        print("[INFO] Membaca dari PDF...")
        raw_text = extract_text_from_pdf(input_data)
    else:
        raw_text = input_data

    cv_text = clean_text(raw_text)

    print("[INFO] Parsing CV...")
    parsed = parse_cv(input_data)

    # Rule-based koreksi
    exp_rule = recalculate_experience(cv_text)
    if exp_rule is not None:
        parsed["experience_years"] = exp_rule

    parsed["name"]          = clean_name(parsed.get("name"))
    parsed["education"]     = clean_education(parsed.get("education"))
    parsed["last_position"] = clean_last_position(parsed.get("last_position"))
    parsed["skills"]        = normalize_skills(parsed.get("skills", []))

    for key in ["name", "education", "experience_years", "skills", "last_position", "summary"]:
        parsed.setdefault(key, None)

    return parsed, cv_text

def evaluate_cv(input_data: str, job_requirement: str, job_struct: dict) -> dict:
    parsed, cv_text = process_cv(input_data)
    career_detail   = extract_career_history(cv_text)

    score_result = calculate_dynamic_score(parsed, job_struct)

    print("[INFO] Analysing candidate...")
    # Kirim score_result ke analyse_candidate
    qualitative = analyse_candidate(parsed, job_requirement, career_detail, score_result)

    insight = generate_insight(parsed, job_struct, score_result)

    return {
        "candidate": parsed,
        "match": {
            "score"         : score_result["total"],
            "level"         : score_result["level"],
            "recommendation": _score_to_recommendation(score_result["total"]),
            "breakdown"     : score_result["breakdown"],
            "detail"        : score_result["detail"],
            "strengths"     : qualitative.get("strengths", []),
            "gaps"          : qualitative.get("gaps", []),
            "reason"        : qualitative.get("reason", "")
        },
        "insight": insight
    }