"""
parser/resume_parser.py
Parses a resume PDF to extract structured information.
Uses pdfplumber as the primary extractor and PyMuPDF as a fallback.
"""

import logging
import re
import pdfplumber

logger = logging.getLogger("screening_io.parser.resume")


# ─── Section Heading Detection ───────────────────────────────────────────────

SECTION_PATTERNS = {
    "skills": r"(?i)\b(skills?|technical skills?|core competencies|technologies)\b",
    "experience": r"(?i)\b(experience|work experience|employment|professional experience|work history)\b",
    "projects": r"(?i)\b(projects?|personal projects?|academic projects?|key projects?)\b",
    "education": r"(?i)\b(education|academic background|qualifications)\b",
    "certifications": r"(?i)\b(certifications?|certificates?|credentials?|licenses?)\b",
    "summary": r"(?i)\b(summary|profile|objective|about me|professional summary)\b",
}


def extract_text_pdfplumber(pdf_path: str) -> str:
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text


def extract_text_pymupdf(pdf_path: str) -> str:
    try:
        import fitz
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        return text
    except Exception:
        return ""


def get_pdf_text(pdf_path: str) -> str:
    text = extract_text_pdfplumber(pdf_path)
    if not text.strip():
        logger.debug("Resume PDF text empty from pdfplumber, trying PyMuPDF: %s", pdf_path)
        text = extract_text_pymupdf(pdf_path)
    logger.debug("Resume PDF text length for %s: %s", pdf_path, len(text))
    return text


def split_into_sections(text: str) -> dict:
    """Naive line-based section splitter."""
    sections = {k: [] for k in SECTION_PATTERNS}
    sections["other"] = []

    current_section = "other"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        matched = False
        for section, pattern in SECTION_PATTERNS.items():
            if re.fullmatch(pattern, stripped) or (len(stripped) < 40 and re.search(pattern, stripped)):
                current_section = section
                matched = True
                break
        if not matched:
            sections[current_section].append(stripped)

    return sections


def extract_email(text: str) -> str:
    match = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else ""


def extract_phone(text: str) -> str:
    match = re.search(r"(\+?\d[\d\s\-().]{8,15})", text)
    return match.group(0).strip() if match else ""


def extract_linkedin(text: str) -> str:
    match = re.search(r"linkedin\.com/in/[A-Za-z0-9\-]+", text)
    return "https://" + match.group(0) if match else ""


def extract_github_url(text: str) -> str:
    match = re.search(r"github\.com/[A-Za-z0-9\-]+", text)
    return "https://" + match.group(0) if match else ""


def parse_skills(lines: list) -> list:
    """Turn skill lines into a flat list of skills."""
    skills = []
    for line in lines:
        # Skills are often comma or pipe separated
        parts = re.split(r"[,|•·\t]+", line)
        for p in parts:
            p = p.strip()
            if p and len(p) < 60:
                skills.append(p)
    return [s for s in skills if s]


def parse_resume(pdf_path: str) -> dict:
    """Main function: parse resume PDF and return structured data."""
    result = {
        "raw_text": "",
        "contact": {},
        "summary": "",
        "skills": [],
        "experience": [],
        "projects": [],
        "education": [],
        "certifications": [],
        "error": None
    }

    try:
        logger.debug("Parsing resume PDF: %s", pdf_path)
        text = get_pdf_text(pdf_path)
        if not text.strip():
            result["error"] = "Could not extract text from resume PDF"
            logger.error("Resume parse error: no text extracted from %s", pdf_path)
            return result

        result["raw_text"] = text[:5000]  # cap for AI prompt
        logger.debug(
            "Resume parse extracted text length %s for %s",
            len(text),
            pdf_path,
        )

        # Contact info
        result["contact"] = {
            "email": extract_email(text),
            "phone": extract_phone(text),
            "linkedin": extract_linkedin(text),
            "github": extract_github_url(text),
        }

        sections = split_into_sections(text)

        result["summary"] = " ".join(sections.get("summary", []))[:500]
        result["skills"] = parse_skills(sections.get("skills", []))
        result["experience"] = sections.get("experience", [])[:30]
        result["projects"] = sections.get("projects", [])[:30]
        result["education"] = sections.get("education", [])[:10]
        result["certifications"] = sections.get("certifications", [])[:15]

    except Exception as e:
        result["error"] = str(e)
        logger.exception("Resume parse exception for %s", pdf_path)

    return result
