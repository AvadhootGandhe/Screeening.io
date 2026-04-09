"""
api/main.py
FastAPI backend for Screening.IO
"""

import logging
import os
import uuid
import shutil
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[
        logging.StreamHandler(),  # Console output
        logging.FileHandler("screening_io.log", mode='a')  # File output
    ]
)
logger = logging.getLogger("screening_io")

load_dotenv()

from scraper import scrape_company
from github import analyze_github
from parser import parse_resume, parse_jd
from ai import run_analysis

app = FastAPI(
    title="Screening.IO API",
    description="AI-powered resume screening against company + JD",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"message": "Screening.IO API is running 🚀"}


@app.get("/health")
def health():
    return {"status": "ok"}


# ── Main Analyze Endpoint ─────────────────────────────────────────────────────

@app.post("/analyze")
async def analyze(
    resume: UploadFile = File(...),
    job_description: UploadFile = File(...),
    github_url: str = Form(...),
    company_url: str = Form(...),
):
    """
    Full pipeline:
    1. Save uploaded PDFs
    2. Scrape company website
    3. Analyze GitHub profile
    4. Parse resume PDF
    5. Parse JD PDF
    6. Run AI analysis via Gemini
    7. Return structured results
    """
    session_id = str(uuid.uuid4())[:8]
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    resume_path = session_dir / "resume.pdf"
    jd_path = session_dir / "jd.pdf"

    logger.debug(
        "Starting analysis session %s company_url=%s github_url=%s",
        session_id,
        company_url,
        github_url,
    )

    try:
        # ── Save files ──────────────────────────────────────────────────────
        with open(resume_path, "wb") as f:
            shutil.copyfileobj(resume.file, f)
        with open(jd_path, "wb") as f:
            shutil.copyfileobj(job_description.file, f)

        logger.debug(
            "Saved upload files for session %s: resume=%s jd=%s",
            session_id,
            resume_path,
            jd_path,
        )

        # ── Step 1: Scrape company ──────────────────────────────────────────
        company_data = scrape_company(company_url)
        logger.debug(
            "Company scrape result for session %s: name=%s domains=%s tech=%s description_length=%s",
            session_id,
            company_data.get("company_name"),
            company_data.get("domains", []),
            company_data.get("tech_stack", []),
            len(company_data.get("description", "")),
        )

        # ── Step 2: GitHub analysis ─────────────────────────────────────────
        github_data = analyze_github(github_url)
        logger.debug(
            "GitHub analysis result for session %s: username=%s repos=%s top_languages=%s",
            session_id,
            github_data.get("user_info", {}).get("username"),
            len(github_data.get("repositories", [])),
            github_data.get("top_languages", {}),
        )

        # ── Step 3: Parse resume ────────────────────────────────────────────
        resume_data = parse_resume(str(resume_path))
        logger.debug(
            "Resume parse result for session %s: skills=%s experience=%s projects=%s certifications=%s error=%s",
            session_id,
            len(resume_data.get("skills", [])),
            len(resume_data.get("experience", [])),
            len(resume_data.get("projects", [])),
            len(resume_data.get("certifications", [])),
            resume_data.get("error"),
        )
        if resume_data.get("error"):
            raise HTTPException(status_code=400, detail=f"Resume parse error: {resume_data['error']}")

        # ── Step 4: Parse JD ────────────────────────────────────────────────
        jd_data = parse_jd(str(jd_path))
        logger.debug(
            "JD parse result for session %s: required_skills=%s preferred_skills=%s responsibilities=%s keywords=%s error=%s",
            session_id,
            len(jd_data.get("required_skills", [])),
            len(jd_data.get("preferred_skills", [])),
            len(jd_data.get("responsibilities", [])),
            len(jd_data.get("keywords", [])),
            jd_data.get("error"),
        )
        if jd_data.get("error"):
            raise HTTPException(status_code=400, detail=f"JD parse error: {jd_data['error']}")

        # ── Step 5: AI Analysis ─────────────────────────────────────────────
        logger.debug(
            "Calling run_analysis for session %s",
            session_id,
        )
        analysis = run_analysis(company_data, github_data, resume_data, jd_data)
        if not isinstance(analysis, dict):
            logger.error("Session %s: AI analysis returned invalid response type: %s", session_id, type(analysis))
            raise HTTPException(status_code=500, detail="AI analysis returned invalid response.")
        if analysis.get("error"):
            raw = analysis.get("raw_response", "")
            short_raw = (raw[:420] + '...') if len(raw) > 420 else raw
            logger.error(
                "Session %s: AI analysis error=%s raw_excerpt=%s",
                session_id,
                analysis.get("error"),
                short_raw,
            )
            raise HTTPException(
                status_code=500,
                detail=f"AI analysis error: {analysis['error']} Raw response excerpt: {short_raw}"
            )

        logger.debug(
            "Session %s: AI analysis completed. score=%s summary=%s",
            session_id,
            analysis.get("overall_fit_score"),
            analysis.get("overall_fit_summary", "")[:120],
        )

        return JSONResponse(content={
            "session_id": session_id,
            "status": "success",
            "inputs_summary": {
                "company": company_data.get("company_name", company_url),
                "github_user": github_data.get("user_info", {}).get("username", github_url),
                "resume_skills_count": len(resume_data.get("skills", [])),
                "jd_keywords_count": len(jd_data.get("keywords", [])),
            },
            "analysis": analysis,
        })

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Session %s: unexpected error", session_id)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # Clean up uploaded files
        try:
            shutil.rmtree(session_dir, ignore_errors=True)
            logger.debug("Session %s: cleaned up session directory %s", session_id, session_dir)
        except Exception as cleanup_err:
            logger.warning(
                "Session %s: failed to clean up session directory %s: %s",
                session_id,
                session_dir,
                cleanup_err,
            )


# ── Run directly ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
