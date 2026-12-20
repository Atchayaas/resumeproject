# AI-Powered Resume Ranking System

A full-stack Flask web application that parses multiple candidate resumes (**PDF**, **DOCX**, **TXT**), classifies candidates across technical & business domains, scores alignment against an optional **Job Description**, and ranks candidates automatically.

## Features
- **In-Memory Document Parsing:** Extracts text from `.pdf` (`pypdf`), `.docx` (`python-docx`), and `.txt` resumes cleanly on serverless environments (Vercel-ready).
- **Multi-Domain Classification & Scoring:** Evaluates technical skills, estimated years of experience, project/certification signals, and Job Description keyword alignment (`0–100` score).
- **Zero-Cost Default + Optional Cloud LLM:** Works out of the box with no paid keys via the built-in NLP ranking engine, and automatically upgrades to **Groq (Free Tier Llama 3.1)** or **Azure OpenAI** when `GROQ_API_KEY` or `AZURE_OPENAI_API_KEY` + `ENDPOINT_URL` are set.
- **1-Click Built-In Demo:** Instantly ranks the sample resumes in `ResumeRankingSystem/Resume/`.

## Quick Start (Local)
```bash
pip install -r requirements.txt
python ResumeRankingSystem/main.py
```
Open `http://127.0.0.1:5000/`.

## Run Tests
```bash
python -m pytest -v tests/
```

## Deploy Free on Vercel
1. Open [vercel.com/new](https://vercel.com/new) and import `Atchayaas/resumeproject`.
2. Set **Application Preset** to `Other` (Root Directory `./`).
3. Click **Deploy** — both the UI and `/upload`, `/demo`, `/api/rank`, `/api/health` endpoints go live automatically!
