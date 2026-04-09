"""
parser/jd_parser.py
Parses a job description PDF to extract requirements, responsibilities, skills.
"""

import logging
import re
import pdfplumber

logger = logging.getLogger("screening_io.parser.jd")


SECTION_PATTERNS = {
    "required_skills": r"(?i)\b(required skills?|must have|requirements|qualifications|what you.ll need|you have)\b",
    "preferred_skills": r"(?i)\b(preferred skills?|nice to have|bonus|good to have|plus|preferred qualifications)\b",
    "responsibilities": r"(?i)\b(responsibilities|what you.ll do|duties|job description|role|your role|key responsibilities)\b",
    "about_role": r"(?i)\b(about the role|about this role|the role|role overview|position overview)\b",
    "about_company": r"(?i)\b(about us|about the company|who we are|our mission|company overview)\b",
}


def extract_text(pdf_path: str) -> str:
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text += t + "\n"
    if not text.strip():
        logger.debug("JD PDF text empty from pdfplumber, trying PyMuPDF: %s", pdf_path)
        try:
            import fitz
            doc = fitz.open(pdf_path)
            for page in doc:
                text += page.get_text() + "\n"
            doc.close()
        except Exception as e:
            logger.warning("JD PyMuPDF fallback failed for %s: %s", pdf_path, e)
    logger.debug("JD PDF text length for %s: %s", pdf_path, len(text))
    return text


def split_sections(text: str) -> dict:
    sections = {k: [] for k in SECTION_PATTERNS}
    sections["other"] = []
    current = "other"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        matched = False
        for sec, pat in SECTION_PATTERNS.items():
            if len(stripped) < 60 and re.search(pat, stripped):
                current = sec
                matched = True
                break
        if not matched:
            sections[current].append(stripped)
    return sections


def extract_keywords(text: str) -> list:
    """Simple keyword extraction: capitalized noun phrases and tech terms."""
    # Find common tech/skill patterns
    patterns = [
        r"\b[A-Z][a-zA-Z0-9+#.]*(?:\s[A-Z][a-zA-Z0-9+#.]*){0,2}\b",   # CamelCase phrases
        r"\b(?:Python|Java|JavaScript|TypeScript|React|Angular|Vue|Node\.js|SQL|NoSQL|AWS|GCP|Azure|"
        r"Docker|Kubernetes|REST|GraphQL|CI/CD|Agile|Scrum|Git|Linux|ML|AI|NLP|LLM|"
        r"TensorFlow|PyTorch|Spark|Kafka|Redis|MongoDB|PostgreSQL|Microservices)\b",
    ]
    keywords = set()
    for pat in patterns:
        matches = re.findall(pat, text)
        keywords.update(m.strip() for m in matches if 2 < len(m.strip()) < 40)
    return sorted(list(keywords))[:50]


def parse_jd(pdf_path: str) -> dict:
    result = {
        "raw_text": "",
        "required_skills": [],
        "preferred_skills": [],
        "responsibilities": [],
        "about_role": "",
        "keywords": [],
        "error": None
    }

    try:
        logger.debug("Parsing JD PDF: %s", pdf_path)
        text = extract_text(pdf_path)
        if not text.strip():
            result["error"] = "Could not extract text from JD PDF"
            logger.error("JD parse error: no text extracted from %s", pdf_path)
            return result

        result["raw_text"] = text[:4000]
        sections = split_sections(text)
        logger.debug(
            "JD parse extracted text length %s for %s",
            len(text),
            pdf_path,
        )

        result["required_skills"] = sections.get("required_skills", [])[:20]
        result["preferred_skills"] = sections.get("preferred_skills", [])[:20]
        result["responsibilities"] = sections.get("responsibilities", [])[:25]
        result["about_role"] = " ".join(sections.get("about_role", []))[:500]
        result["keywords"] = extract_keywords(text)

    except Exception as e:
        result["error"] = str(e)
        logger.exception("JD parse exception for %s", pdf_path)

    return result
