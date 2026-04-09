"""
scraper/company_scraper.py
Scrapes the company website to extract company info, domain, tech stack, etc.
"""

import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin, urlparse


TECH_KEYWORDS = [
    "python", "javascript", "typescript", "react", "angular", "vue", "node",
    "django", "flask", "fastapi", "spring", "java", "kotlin", "swift", "go",
    "rust", "c++", "c#", ".net", "ruby", "rails", "php", "laravel", "aws",
    "azure", "gcp", "docker", "kubernetes", "terraform", "postgres", "mysql",
    "mongodb", "redis", "elasticsearch", "kafka", "graphql", "rest", "grpc",
    "machine learning", "deep learning", "ai", "nlp", "llm", "data science",
    "pytorch", "tensorflow", "scikit-learn", "spark", "hadoop", "snowflake",
    "android", "ios", "flutter", "react native", "unity", "unreal", "blockchain",
    "solidity", "devops", "ci/cd", "jenkins", "github actions", "microservices"
]

DOMAIN_KEYWORDS = {
    "fintech": ["finance", "banking", "payment", "fintech", "investment", "trading", "insurance", "lending"],
    "healthtech": ["health", "medical", "clinical", "hospital", "pharma", "biotech", "wellness", "telemedicine"],
    "edtech": ["education", "learning", "edtech", "courses", "tutoring", "school", "university", "elearning"],
    "ecommerce": ["ecommerce", "e-commerce", "retail", "marketplace", "shop", "store", "commerce"],
    "saas": ["saas", "software as a service", "platform", "subscription", "enterprise software"],
    "cybersecurity": ["security", "cybersecurity", "threat", "vulnerability", "compliance", "soc", "siem"],
    "logistics": ["logistics", "supply chain", "shipping", "delivery", "warehouse", "fleet", "transport"],
    "media": ["media", "content", "streaming", "entertainment", "news", "publishing", "podcast"],
    "ai/ml": ["artificial intelligence", "machine learning", "deep learning", "nlp", "computer vision", "generative ai"],
    "cloud": ["cloud", "infrastructure", "devops", "platform engineering", "serverless"],
}


def scrape_company(url: str) -> dict:
    """
    Scrapes a company website and returns structured info.
    """
    result = {
        "url": url,
        "company_name": "",
        "description": "",
        "domains": [],
        "tech_stack": [],
        "products_services": [],
        "raw_text_snippet": ""
    }

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        result["error"] = f"Failed to fetch company URL: {str(e)}"
        return result

    soup = BeautifulSoup(resp.text, "lxml")

    # Remove script/style noise
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    # Extract company name from title or og:site_name
    og_name = soup.find("meta", property="og:site_name")
    if og_name:
        result["company_name"] = og_name.get("content", "").strip()
    elif soup.title:
        result["company_name"] = soup.title.string.strip() if soup.title.string else ""

    # Extract meta description
    meta_desc = soup.find("meta", attrs={"name": "description"})
    og_desc = soup.find("meta", property="og:description")
    if og_desc:
        result["description"] = og_desc.get("content", "").strip()
    elif meta_desc:
        result["description"] = meta_desc.get("content", "").strip()

    # Collect all visible text
    body_text = soup.get_text(separator=" ", strip=True)
    body_lower = body_text.lower()

    # Limit snippet
    result["raw_text_snippet"] = body_text[:3000]

    # Detect tech stack
    found_tech = []
    for tech in TECH_KEYWORDS:
        if tech in body_lower:
            found_tech.append(tech)
    result["tech_stack"] = list(set(found_tech))

    # Detect domain/industry
    found_domains = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for kw in keywords:
            if kw in body_lower:
                found_domains.append(domain)
                break
    result["domains"] = list(set(found_domains))

    # Try to extract key services/products from headings
    headings = soup.find_all(["h1", "h2", "h3"])
    heading_texts = [h.get_text(strip=True) for h in headings if h.get_text(strip=True)]
    result["products_services"] = heading_texts[:15]  # top 15 headings as proxy for products/services

    return result
