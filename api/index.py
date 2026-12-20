"""Vercel Python Serverless WSGI entrypoint for AI Resume Ranking System."""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT_DIR, "ResumeRankingSystem")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from main import app  # noqa: E402

__all__ = ["app"]
