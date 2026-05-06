# AI CV Screening Pipeline

This project is an AI-powered CV screening system that parses candidate CVs, extracts structured data using LLM, and ranks candidates based on job requirements.

The system combines rule-based scoring and LLM-based analysis to produce both quantitative scores and qualitative insights.

---

## How to Run

1. Clone repository

git clone https://github.com/Dalmuhammad/CV-Analyzer.git  
cd CV-Analyzer

2. Install dependencies

pip install -r requirements.txt

3. Setup Groq API Key

- Create account at: https://console.groq.com
- Login and go to API Keys
- Click "Create API Key"
- Copy the API key

Set it as environment variable:

Windows (CMD):
setx GROQ_API_KEY "your_api_key_here"

Windows (PowerShell):
$env:GROQ_API_KEY="your_api_key_here"

Mac/Linux:
export GROQ_API_KEY="your_api_key_here"

4. Prepare input

- Put CV files (PDF) inside a folder: data/cv
- Put Job description/requirement (PDF) inside a folder: data/requirement

5. Run the main script

python main.py

---

## What the Pipeline Does

- Parse job requirement using LLM
- Parse CVs from PDF files
- Extract candidate data (skills, experience, education)
- Calculate matching score
- Generate insights (fit label, risk, etc.)
- Rank all candidates
- Save results to JSON and CSV

---

## Project Structure

- main.py           : Main script
- pipeline.py       : Pipeline runner
- evaluator.py      : Main evaluation logic
- cv_parser.py      : Parse CV using LLM
- job_parser.py     : Parse job requirement using LLM
- processing.py     : Cleaning and normalization
- scoring.py        : Scoring logic
- llm_client.py     : Model LLM

---

## Output

After running, the system generates:

- data/result/results.json  : Full detailed results
- data/result/results.csv   : HR-friendly summary

Example:

#01 Bayu     Score: 100  Strong Match  Overqualified

---

## Model Used

MODEL = "llama-3.1-8b-instant"

---

## Notes

- Uses Groq API for fast LLM inference
- No hardcoded rules for job parsing
- Designed for scalability (batch CV processing)
- Includes delay to avoid API rate limit

---

## Future Improvements

- Integrate with job portals or email ingestion
- Store CV data in database
- Automate pipeline using scheduler (Airflow)
- Add dashboard (Streamlit)
- Improve bias mitigation and fairness

---

## Author

Muh. Afdal Abidin
