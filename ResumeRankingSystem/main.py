"""
AI-Powered Resume Ranking System (Vercel Serverless & Local Flask Ready).

Features:
- In-memory PDF (pypdf), DOCX (python-docx), and TXT resume text extraction (zero read-only FS errors on Vercel)
- Multi-domain NLP skill extraction, experience estimation, JD keyword matching, and transparent scoring (0-100)
- Optional live LLM ranking via Azure OpenAI (AZURE_OPENAI_API_KEY + ENDPOINT_URL) or Groq Free Tier (GROQ_API_KEY)
- Built-in 1-click sample resume demo using resumes in ResumeRankingSystem/Resume/
"""

from __future__ import annotations

import io
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx
from docx import Document
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_RESUME_DIR = BASE_DIR / "Resume"

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)
CORS(app)

DOMAIN_SKILLS: dict[str, list[str]] = {
    "Machine Learning/AI": [
        "machine learning", "deep learning", "nlp", "llm", "langchain", "langgraph", "rag",
        "pytorch", "tensorflow", "scikit-learn", "keras", "transformers", "hugging face",
        "openai", "watsonx", "generative ai", "computer vision", "data science", "bert",
    ],
    "Backend": [
        "python", "fastapi", "flask", "django", "java", "spring boot", "node.js", "express",
        "golang", "go", "c#", ".net", "microservices", "rest api", "graphql", "postgresql",
        "mysql", "mongodb", "redis", "kafka", "sql",
    ],
    "Frontend": [
        "react", "react.js", "next.js", "angular", "vue", "typescript", "javascript",
        "html", "css", "tailwind", "redux", "sass", "webpack", "vite", "figma", "ui/ux",
    ],
    "Data Engineer": [
        "spark", "pyspark", "hadoop", "airflow", "dbt", "snowflake", "databricks",
        "etl", "data pipeline", "bigquery", "redshift", "power bi", "tableau", "pandas", "numpy",
    ],
    "Cloud Engineer": [
        "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible", "ci/cd",
        "github actions", "jenkins", "linux", "devops", "helm", "prometheus", "grafana",
    ],
    "Network": [
        "cisco", "ccna", "ccnp", "tcp/ip", "bgp", "ospf", "vlan", "firewall", "vpn",
        "routing", "switching", "wireshark", "dns", "dhcp", "lan", "wan",
    ],
    "Security Engineer": [
        "cybersecurity", "siem", "soc", "penetration testing", "owasp", "iam", "zero trust",
        "splunk", "burp suite", "iso 27001", "vulnerability", "encryption", "devsecops",
    ],
    "Marketing / Business": [
        "marketing", "seo", "sem", "digital marketing", "campaign", "crm", "salesforce",
        "analytics", "branding", "lead generation", "content strategy", "market research",
        "social media", "sales", "business development",
    ],
}

CERT_KEYWORDS = [
    "certified", "certification", "aws certified", "azure", "ccna", "pmp", "scrum",
    "ibm", "google cloud", "coursera", "udemy", "oracle certified", "microsoft certified",
]


def extract_pdf_bytes(raw_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw_bytes))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def extract_docx_bytes(raw_bytes: bytes) -> str:
    doc = Document(io.BytesIO(raw_bytes))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_txt:
                parts.append(row_txt)
    return "\n".join(parts).strip()


def extract_resume_text(filename: str, raw_bytes: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return extract_pdf_bytes(raw_bytes)
    if lower.endswith(".docx"):
        return extract_docx_bytes(raw_bytes)
    return raw_bytes.decode("utf-8", errors="replace").strip()


def _guess_name(filename: str, text: str) -> str:
    blocked = {
        "resume", "curriculum", "vitae", "cv", "profile", "summary", "contact", "email", "phone",
        "technical", "skills", "experience", "education", "projects", "objective", "github",
        "linkedin", "portfolio", "engineer", "developer", "analyst", "manager", "data", "software",
        "senior", "junior", "lead", "intern", "marketing", "backend", "frontend", "stack", "cloud",
        "professional", "work", "career", "certifications", "achievements", "details", "personal",
    }
    for line in text.splitlines()[:6]:
        clean = re.sub(r"[^A-Za-z.\s]", " ", line).strip()
        clean = re.sub(r"\s+", " ", clean)
        words = clean.split()
        if 2 <= len(words) <= 4 and not any(w.lower().strip(".") in blocked for w in words):
            if all(len(w.strip(".")) >= 2 for w in words):
                return " ".join(w.capitalize() for w in words)

    # Clean fallback from filename
    stem = Path(filename).stem
    stem = re.sub(r"(?i)\b(resume|cv|latest|main|updated|final|marketing|\d{4}|jul|jan|feb|mar|apr|may|jun|aug|sep|oct|nov|dec)\b", " ", stem)
    stem = re.sub(r"[_\-–.0-9]+", " ", stem)
    stem = re.sub(r"\bs\b", " ", stem, flags=re.I)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem.title() if stem else Path(filename).stem


def _estimate_experience_years(text: str) -> float:
    explicit = re.findall(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)", text, re.I)
    if explicit:
        return min(25.0, max(float(x) for x in explicit))
    years = [int(y) for y in re.findall(r"\b(20[0-2]\d)\b", text)]
    if len(years) >= 2:
        span = max(years) - min(years)
        if 1 <= span <= 20:
            return float(min(span, 15))
    return 1.5


def _infer_position(category: str, years: float, text_lower: str) -> str:
    seniority = "Senior " if years >= 5 else ("Mid-Level " if years >= 2.5 else "")
    if "lead" in text_lower or "architect" in text_lower:
        seniority = "Lead "
    mapping = {
        "Machine Learning/AI": f"{seniority}AI / ML Engineer",
        "Backend": f"{seniority}Backend Engineer",
        "Frontend": f"{seniority}Frontend Developer",
        "Full Stack": f"{seniority}Full Stack Developer",
        "Data Engineer": f"{seniority}Data Engineer",
        "Cloud Engineer": f"{seniority}Cloud / DevOps Engineer",
        "Network": f"{seniority}Network Engineer",
        "Security Engineer": f"{seniority}Security Engineer",
        "Marketing / Business": f"{seniority}Marketing & Growth Specialist",
    }
    return mapping.get(category, f"{seniority}Software Engineer")


def _analyze_locally(candidates: list[dict[str, str]], job_description: str = "") -> list[dict[str, Any]]:
    jd_tokens = set(re.findall(r"[a-z0-9+#.]{2,}", job_description.lower())) if job_description.strip() else set()
    stopwords = {"the", "and", "for", "with", "that", "this", "from", "are", "you", "will", "have", "our", "your"}
    jd_tokens -= stopwords

    scored: list[dict[str, Any]] = []
    for item in candidates:
        fname = item["filename"]
        text = item["text"]
        text_lower = text.lower()

        domain_hits: dict[str, list[str]] = {}
        all_skills: list[str] = []
        for domain, skills in DOMAIN_SKILLS.items():
            hits = [s for s in skills if re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])", text_lower)]
            if hits:
                domain_hits[domain] = hits
                all_skills.extend(hits)

        unique_skills = sorted(set(all_skills))
        # Determine category (detect Full Stack when both Backend & Frontend are strong)
        if domain_hits:
            sorted_domains = sorted(domain_hits.items(), key=lambda x: len(x[1]), reverse=True)
            top_domain = sorted_domains[0][0]
            if len(domain_hits.get("Backend", [])) >= 2 and len(domain_hits.get("Frontend", [])) >= 2:
                category = "Full Stack"
            else:
                category = top_domain
        else:
            category = "Other"

        years = _estimate_experience_years(text)
        certs_found = sum(1 for c in CERT_KEYWORDS if c in text_lower)
        project_mentions = len(re.findall(r"\b(project|built|developed|architected|deployed|implemented)\b", text_lower))

        # JD Alignment score
        if jd_tokens:
            res_tokens = set(re.findall(r"[a-z0-9+#.]{2,}", text_lower))
            jd_match_ratio = len(jd_tokens & res_tokens) / max(1, len(jd_tokens))
            jd_score = min(35.0, jd_match_ratio * 55.0)
        else:
            jd_score = 0.0

        skill_score = min(40.0, len(unique_skills) * 4.0)
        exp_score = min(25.0, years * 3.5)
        cert_proj_score = min(20.0, certs_found * 4.5 + min(project_mentions, 6) * 2.0)

        if jd_tokens:
            total_score = round(min(99.0, skill_score * 0.7 + exp_score * 0.7 + cert_proj_score * 0.6 + jd_score), 1)
        else:
            total_score = round(min(98.0, 15.0 + skill_score + exp_score + cert_proj_score), 1)

        name = _guess_name(fname, text)
        position = _infer_position(category, years, text_lower)

        scored.append(
            {
                "FileName": fname,
                "Name": name,
                "Category": category,
                "Position": position,
                "Score": total_score,
                "ExperienceYears": round(years, 1),
                "Skills": unique_skills[:8],
                "Highlights": f"{len(unique_skills)} skills matched · ~{round(years, 1)} yrs exp · {certs_found} cert signal(s)",
                "Engine": "NLP-Heuristic-Ranker",
            }
        )

    scored.sort(key=lambda x: x["Score"], reverse=True)
    for idx, row in enumerate(scored, start=1):
        row["Rank"] = str(idx)
    return scored


def _try_llm_ranking(candidates: list[dict[str, str]], job_description: str = "") -> list[dict[str, Any]] | None:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    azure_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
    azure_endpoint = os.getenv("ENDPOINT_URL", "").strip().rstrip("/")

    if not groq_key and not (azure_key and azure_endpoint and azure_key != "AZURE_OPENAI_API_KEY"):
        return None

    combined = "\n\n---\n\n".join(
        f"FileName: {c['filename']}\nContent:\n{c['text'][:2500]}" for c in candidates
    )
    prompt = (
        "You are an expert technical recruiter. Analyze and rank all candidates below. "
        + (f"Target Job Description:\n{job_description[:1200]}\n\n" if job_description.strip() else "")
        + "Return ONLY a valid JSON array sorted from best (Rank 1) to lowest. Each object must have keys: "
        "FileName, Name, Category, Position, Rank (string '1','2'...), Score (number 0-100), Skills (array of top 6 strings), Highlights (short string).\n\n"
        + combined
    )

    try:
        with httpx.Client(timeout=25.0) as client:
            if groq_key:
                resp = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                    json={
                        "model": os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
                        "temperature": 0.0,
                        "messages": [
                            {"role": "system", "content": "Return ONLY a valid JSON array. No markdown."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    raw = resp.json()["choices"][0]["message"]["content"]
                    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
                    parsed = json.loads(cleaned)
                    if isinstance(parsed, list):
                        for p in parsed:
                            p["Engine"] = "Groq-LLM"
                        return parsed
            elif azure_key and azure_endpoint:
                dep = os.getenv("DEPLOYMENT_NAME", "gpt-4o")
                url = f"{azure_endpoint}/openai/deployments/{dep}/chat/completions?api-version=2024-02-15-preview"
                resp = client.post(
                    url,
                    headers={"api-key": azure_key, "Content-Type": "application/json"},
                    json={
                        "temperature": 0.0,
                        "messages": [
                            {"role": "system", "content": "Return ONLY a valid JSON array. No markdown."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    raw = resp.json()["choices"][0]["message"]["content"]
                    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
                    parsed = json.loads(cleaned)
                    if isinstance(parsed, list):
                        for p in parsed:
                            p["Engine"] = "Azure-OpenAI"
                        return parsed
    except Exception:
        return None
    return None


def rank_candidates(candidates: list[dict[str, str]], job_description: str = "") -> list[dict[str, Any]]:
    llm_result = _try_llm_ranking(candidates, job_description)
    if llm_result:
        return llm_result
    return _analyze_locally(candidates, job_description)


def _list_sample_pdfs() -> list[Path]:
    if not SAMPLE_RESUME_DIR.exists():
        return []
    return sorted(p for p in SAMPLE_RESUME_DIR.glob("*.pdf") if p.is_file())


@app.route("/")
def index():
    samples = [p.name for p in _list_sample_pdfs()]
    return render_template("index.html", sample_count=len(samples), sample_files=samples)


@app.route("/health")
@app.route("/api/health")
def health():
    mode = (
        "groq-llm"
        if os.getenv("GROQ_API_KEY", "").strip()
        else (
            "azure-openai"
            if os.getenv("AZURE_OPENAI_API_KEY", "").strip() not in ("", "AZURE_OPENAI_API_KEY")
            else "nlp-heuristic-local"
        )
    )
    return jsonify({"status": "healthy", "mode": mode, "sample_resumes": len(_list_sample_pdfs())})


@app.route("/demo", methods=["GET", "POST"])
def run_demo():
    jd = request.form.get("job_description", "") if request.method == "POST" else request.args.get("job_description", "")
    candidates = []
    for path in _list_sample_pdfs():
        text = extract_resume_text(path.name, path.read_bytes())
        if text:
            candidates.append({"filename": path.name, "text": text})
    results = rank_candidates(candidates, jd) if candidates else []
    return render_template("result.html", results=results, job_description=jd, is_demo=True)


@app.route("/upload", methods=["POST"])
def upload_files():
    uploaded_files = request.files.getlist("files")
    jd = request.form.get("job_description", "")
    candidates = []
    for file in uploaded_files:
        if not file or not file.filename:
            continue
        raw = file.read()
        if not raw:
            continue
        text = extract_resume_text(file.filename, raw)
        if text:
            candidates.append({"filename": file.filename, "text": text})

    if not candidates:
        return render_template("result.html", results=[], error="Please upload at least one valid PDF, DOCX, or TXT resume.")

    results = rank_candidates(candidates, jd)
    return render_template("result.html", results=results, job_description=jd, is_demo=False)


@app.route("/api/rank", methods=["POST"])
def api_rank():
    uploaded_files = request.files.getlist("files")
    jd = request.form.get("job_description", "")
    candidates = []
    for file in uploaded_files:
        if file and file.filename:
            raw = file.read()
            if raw:
                text = extract_resume_text(file.filename, raw)
                if text:
                    candidates.append({"filename": file.filename, "text": text})

    if not candidates:
        return jsonify({"error": "No readable PDF, DOCX, or TXT resumes uploaded"}), 400

    return jsonify({"results": rank_candidates(candidates, jd)})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
