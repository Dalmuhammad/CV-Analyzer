import os
import json
import csv
import time
from pathlib import Path
from evaluator import evaluate_cv
from job_parser import parse_job_with_llm

def _save_csv(results: list, csv_path: str):
    fieldnames = [
        "rank", "file", "name", "score", "level", "recommendation",
        "fit_label", "risk", "experience_years", "education",
        "last_position", "skills_matched", "missing_skills",
        "strengths", "gaps", "reason"
    ]

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for i, r in enumerate(results, 1):
            c = r["candidate"]
            m = r["match"]
            ins = r["insight"]

            writer.writerow({
                "rank"           : i,
                "file"           : r.get("file", ""),
                "name"           : c.get("name", ""),
                "score"          : m.get("score"),
                "level"          : m.get("level"),
                "recommendation" : m.get("recommendation"),
                "fit_label"      : ins.get("fit_label"),
                "risk"           : ins.get("risk"),
                "experience_years": c.get("experience_years"),
                "education"      : c.get("education", ""),
                "last_position"  : c.get("last_position", ""),
                "skills_matched" : m["detail"].get("skills_matched"),
                "missing_skills" : ", ".join(m["detail"].get("missing_skills", [])),
                "strengths"      : " | ".join(m.get("strengths", [])),
                "gaps"           : " | ".join(m.get("gaps", [])),
                "reason"         : m.get("reason", "")
            })


def _print_ranking(results: list):
    print("\n" + "=" * 55)
    print("RANKING KANDIDAT")
    print("=" * 55)
    for i, r in enumerate(results, 1):
        c   = r["candidate"]
        m   = r["match"]
        ins = r["insight"]
        print(
            f"#{i:02d} {c.get('name', 'Unknown'):<20} "
            f"Score: {m['score']:>3}/100  "
            f"{m['level']:<15} "
            f"{ins['fit_label']}"
        )
    print("=" * 55)


def run_pipeline(job_path: str, cv_folder: str, output_dir: str = "output") -> list:
    """
    1. Parse job requirement sekali
    2. Batch process semua CV di folder
    3. Simpan hasil ke JSON dan CSV
    """
    os.makedirs(output_dir, exist_ok=True)

    # STEP 1: Parse job sekali
    print("[PIPELINE] Parsing job requirement...")
    job_struct, job_raw_text = parse_job_with_llm(job_path)
    print(f"[PIPELINE] Job: {job_struct.get('title', 'Unknown')}")

    # STEP 2: Batch CV
    cv_files = list(Path(cv_folder).glob("*.pdf"))
    if not cv_files:
        print(f"[PIPELINE] Tidak ada PDF di folder: {cv_folder}")
        return []

    print(f"[PIPELINE] Ditemukan {len(cv_files)} CV\n")

    results = []
    for i, cv_path in enumerate(cv_files, 1):
        print(f"[{i}/{len(cv_files)}] Processing: {cv_path.name}")
        try:
            result = evaluate_cv(str(cv_path), job_raw_text, job_struct)
            result["file"] = cv_path.name
            results.append(result)
        except Exception as e:
            print(f"  [ERROR] {cv_path.name}: {e}")
            continue

        if i < len(cv_files):
            time.sleep(2)

    # STEP 3: Ranking
    results.sort(key=lambda x: x["match"]["score"], reverse=True)

    # STEP 4: Save JSON
    json_path = os.path.join(output_dir, "results.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "job"    : job_struct,
            "results": results
        }, f, indent=2, ensure_ascii=False)
    print(f"\n[PIPELINE] JSON saved → {json_path}")

    # STEP 5: Save CSV (summary untuk HR)
    csv_path = os.path.join(output_dir, "results.csv")
    _save_csv(results, csv_path)
    print(f"[PIPELINE] CSV saved  → {csv_path}")

    # STEP 6: Print ranking
    _print_ranking(results)

    return results