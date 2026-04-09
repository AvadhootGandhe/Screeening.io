# Screening.IO 🚀

> AI-powered platform that analyzes your profile against a target company and job description.

## What it does

Given your **resume**, a **job description**, your **GitHub profile**, and a **company URL**, Screening.IO:

1. Scrapes the company website for domain, tech stack, and product context
2. Analyzes your GitHub repositories and language usage
3. Parses your resume for skills, experience, and projects
4. Parses the job description for requirements and keywords
5. Runs everything through **Google Gemini AI** to produce:
   - An **Overall Fit Score** (0–100)
   - **Project feedback** (strong, weak, what to build next)
   - **Skill gap analysis** (what you have vs. what's needed)
   - **Certification suggestions** tailored to the company and role
   - **Resume improvement tips**

## Quick Start

See **[steps.md](./steps.md)** for full installation instructions.

```bash
# Backend
cd backend
pip install -r requirements.txt
cp .env.example .env   # add your GEMINI_API_KEY
cd api && uvicorn main:app --reload --port 8000

# Frontend
cd frontend && python -m http.server 3000
# Open http://localhost:3000
```

## Tech Stack

- **Backend:** Python, FastAPI, pdfplumber, PyMuPDF, BeautifulSoup4, google-generativeai
- **Frontend:** Vanilla HTML/CSS/JS (zero dependencies)
- **AI:** Google Gemini 1.5 Flash
