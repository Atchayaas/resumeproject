import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ResumeRankingSystem"))

from main import app  # noqa: E402

client = app.test_client()


def test_home_and_health():
    res = client.get("/")
    assert res.status_code == 200
    assert b"AI-Powered Resume Ranking System" in res.data

    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.get_json()
    assert body["status"] == "healthy"
    assert body["sample_resumes"] >= 1


def test_demo_ranks_builtin_resumes():
    res = client.post("/demo", data={"job_description": "Python Machine Learning Backend SQL"})
    assert res.status_code == 200
    assert b"Candidate Ranking Results" in res.data
    assert b"#1" in res.data


def test_upload_and_api_rank():
    r1 = (
        io.BytesIO(
            b"Ananya Krishnan\nSenior AI Engineer with 6 years of experience in Python, FastAPI, PyTorch, LangChain, RAG, Docker, AWS Certified."
        ),
        "ananya_ai.txt",
    )
    r2 = (
        io.BytesIO(
            b"Rahul Verma\nJunior Marketing Intern with 1 year of experience in social media and branding."
        ),
        "rahul_mkt.txt",
    )
    res = client.post(
        "/api/rank",
        data={
            "job_description": "Python FastAPI LangChain PyTorch AI Engineer",
            "files": [r1, r2],
        },
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    results = res.get_json()["results"]
    assert len(results) == 2
    assert results[0]["FileName"] == "ananya_ai.txt"
    assert results[0]["Rank"] == "1"
    assert results[0]["Score"] > results[1]["Score"]
