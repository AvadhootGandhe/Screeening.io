"""
ai/gemini_analyzer.py
Sends structured context to Gemini and returns JSON analysis.
"""

import logging
import os
import json
import re
from bytez import Bytez

logger = logging.getLogger("screening_io.gemini")


def _configure():
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set in environment variables.")
    global sdk
    sdk = Bytez(api_key)


def _build_prompt(company: dict, github: dict, resume: dict, jd: dict) -> str:
    """
    Builds a structured, context-rich prompt for Gemini.
    The prompt is engineered to produce a consistent JSON response.
    """

    # ── Summarise inputs ────────────────────────────────────────────────────
    company_block = f"""
COMPANY OVERVIEW:
- Name: {company.get('company_name', 'N/A')}
- Description: {company.get('description', 'N/A')}
- Domains/Industries: {', '.join(company.get('domains', [])) or 'Unknown'}
- Detected Tech Stack: {', '.join(company.get('tech_stack', [])) or 'Unknown'}
- Key Products/Services (from headings): {', '.join(company.get('products_services', [])[:8]) or 'N/A'}
- Website snippet: {company.get('raw_text_snippet', '')[:800]}
"""

    github_repos = github.get("repositories", [])
    repo_summaries = "\n".join(
        f"  • [{r['name']}] {r['description']} | Lang: {r['language']} | ⭐{r['stars']}"
        for r in github_repos[:12]
    ) or "  No repositories found."

    github_block = f"""
GITHUB PROFILE:
- Username: {github.get('user_info', {}).get('username', 'N/A')}
- Bio: {github.get('user_info', {}).get('bio', 'N/A')}
- Top Languages: {', '.join(github.get('top_languages', {}).keys()) or 'N/A'}
- Public Repos (non-fork): {len(github_repos)}
- Repositories:
{repo_summaries}
"""

    resume_block = f"""
RESUME:
- Skills: {', '.join(resume.get('skills', [])) or 'N/A'}
- Summary: {resume.get('summary', 'N/A')}
- Experience highlights:
  {chr(10).join('  • ' + e for e in resume.get('experience', [])[:10])}
- Projects mentioned:
  {chr(10).join('  • ' + p for p in resume.get('projects', [])[:10])}
- Certifications:
  {chr(10).join('  • ' + c for c in resume.get('certifications', [])[:8]) or '  None listed.'}
- Education:
  {chr(10).join('  • ' + e for e in resume.get('education', [])[:5])}
"""

    jd_block = f"""
JOB DESCRIPTION:
- Required Skills: {', '.join(jd.get('required_skills', [])) or 'N/A'}
- Preferred Skills: {', '.join(jd.get('preferred_skills', [])) or 'N/A'}
- Key Responsibilities:
  {chr(10).join('  • ' + r for r in jd.get('responsibilities', [])[:10])}
- Role Overview: {jd.get('about_role', 'N/A')}
- Detected Keywords: {', '.join(jd.get('keywords', [])[:25]) or 'N/A'}
"""

    prompt = f"""
You are an expert technical recruiter and career coach. You have been given structured data about:
1. A target company
2. A candidate's GitHub profile
3. A candidate's resume
4. A job description at the target company

Your task is to produce a thorough, honest, and actionable analysis to help the candidate understand
how well they fit the role and what they should improve.

══════════════════════════════════════════════
INPUT DATA
══════════════════════════════════════════════

{company_block}

{github_block}

{resume_block}

{jd_block}

══════════════════════════════════════════════
YOUR TASK
══════════════════════════════════════════════

Analyse all the data above and return a JSON object with exactly the following structure.
Do NOT include markdown fences, preamble, or explanation — return only the raw JSON.
Do not add any extra commentary, titles, or notes before or after the JSON object.
Ensure the JSON is valid: no trailing commas, all strings properly quoted, all required fields present.
Return the COMPLETE JSON object - do not truncate or cut off any sections.

{{
  "overall_fit_score": <integer 0-100>,
  "overall_fit_summary": "<2-3 sentence honest assessment of candidacy>",

  "project_feedback": {{
    "strong_projects": [
      {{
        "name": "<project name from GitHub or resume>",
        "reason": "<why this project is relevant to the company/role>"
      }}
    ],
    "weak_or_irrelevant_projects": [
      {{
        "name": "<project name>",
        "reason": "<why it's weak or missing relevance>"
      }}
    ],
    "suggested_new_projects": [
      {{
        "title": "<project title>",
        "description": "<what to build and why it aligns with the company>",
        "tech_to_use": ["<tech1>", "<tech2>"]
      }}
    ]
  }},

  "skill_gap_analysis": {{
    "matched_skills": ["<skill1>", "<skill2>"],
    "missing_critical_skills": [
      {{
        "skill": "<skill name>",
        "importance": "critical|important|nice-to-have",
        "how_to_learn": "<brief suggestion>"
      }}
    ],
    "recommended_skills_to_add": ["<skill1>", "<skill2>"]
  }},

  "certification_suggestions": [
    {{
      "name": "<certification name>",
      "provider": "<e.g. AWS, Google, Coursera, etc.>",
      "reason": "<why it's relevant to this role and company>",
      "priority": "high|medium|low"
    }}
  ],

  "resume_improvement_tips": [
    "<actionable tip 1>",
    "<actionable tip 2>",
    "<actionable tip 3>"
  ]
}}
"""
    return prompt


def _clean_raw_output(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    raw = re.sub(r"\s*```$", "", raw, flags=re.MULTILINE)
    return raw.strip()


def _extract_json_block(raw: str) -> str:
    cleaned = _clean_raw_output(raw)
    start = cleaned.find('{')
    end = cleaned.rfind('}')
    if start != -1 and end != -1 and end > start:
        json_block = cleaned[start:end+1]
        # Remove trailing commas before } or ]
        json_block = re.sub(r',\s*([}\]])', r'\1', json_block)
        # Fix common JSON issues
        json_block = re.sub(r',\s*([}\]])', r'\1', json_block)  # Remove trailing commas again
        json_block = re.sub(r'([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', json_block)  # Quote unquoted keys
        return json_block
    return cleaned


def _robust_json_parse(json_str: str) -> dict:
    """Try multiple strategies to parse potentially malformed JSON."""
    # Strategy 1: Direct parse
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # Strategy 2: Fix trailing commas and Python literals
    try:
        fixed = re.sub(r',\s*([}\]])', r'\1', json_str)
        fixed = fixed.replace("None", "null").replace("True", "true").replace("False", "false")
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    # Strategy 3: Extract and clean JSON-like content
    try:
        # Find JSON-like structure
        start = json_str.find('{')
        end = json_str.rfind('}')
        if start != -1 and end != -1 and end > start:
            candidate = json_str[start:end+1]
            candidate = re.sub(r',\s*([}\]])', r'\1', candidate)
            candidate = candidate.replace("None", "null").replace("True", "true").replace("False", "false")
            return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    # Strategy 4: Last resort - create a complete analysis object with extracted data
    try:
        # This is a fallback for severely malformed or incomplete JSON
        result = {
            "overall_fit_score": 50,  # Default score
            "overall_fit_summary": "Analysis completed with limited data. Some sections may be incomplete.",
            "project_feedback": {
                "strong_projects": [],
                "weak_or_irrelevant_projects": [],
                "suggested_new_projects": []
            },
            "skill_gap_analysis": {
                "matched_skills": [],
                "missing_critical_skills": [],
                "recommended_skills_to_add": []
            },
            "certification_suggestions": [],
            "resume_improvement_tips": []
        }

        # Try to extract overall_fit_score
        score_match = re.search(r'"overall_fit_score"\s*:\s*(\d+)', json_str)
        if score_match:
            result["overall_fit_score"] = int(score_match.group(1))

        # Try to extract overall_fit_summary
        summary_match = re.search(r'"overall_fit_summary"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', json_str, re.DOTALL)
        if summary_match:
            result["overall_fit_summary"] = summary_match.group(1).replace('\\n', '\n').replace('\\t', '\t').replace('\\"', '"')

        # Try to extract project feedback - look for arrays within the structure
        strong_projects = []
        weak_projects = []
        suggested_projects = []

        # Extract strong projects
        strong_section = re.search(r'"strong_projects"\s*:\s*\[([^\]]*)\]', json_str, re.DOTALL)
        if strong_section:
            strong_content = strong_section.group(1)
            # Simple extraction of project names
            names = re.findall(r'"name"\s*:\s*"([^"]*)"', strong_content)
            reasons = re.findall(r'"reason"\s*:\s*"([^"]*)"', strong_content)
            for i, name in enumerate(names):
                reason = reasons[i] if i < len(reasons) else "Strong project identified"
                strong_projects.append({"name": name, "reason": reason})

        # Extract weak projects
        weak_section = re.search(r'"weak_or_irrelevant_projects"\s*:\s*\[([^\]]*)\]', json_str, re.DOTALL)
        if weak_section:
            weak_content = weak_section.group(1)
            names = re.findall(r'"name"\s*:\s*"([^"]*)"', weak_content)
            reasons = re.findall(r'"reason"\s*:\s*"([^"]*)"', weak_content)
            for i, name in enumerate(names):
                reason = reasons[i] if i < len(reasons) else "Project needs improvement"
                weak_projects.append({"name": name, "reason": reason})

        # Extract suggested projects
        suggested_section = re.search(r'"suggested_new_projects"\s*:\s*\[([^\]]*)\]', json_str, re.DOTALL)
        if suggested_section:
            suggested_content = suggested_section.group(1)
            titles = re.findall(r'"title"\s*:\s*"([^"]*)"', suggested_content)
            descriptions = re.findall(r'"description"\s*:\s*"([^"]*)"', suggested_content)
            techs = re.findall(r'"tech_to_use"\s*:\s*\[([^\]]*)\]', suggested_content)
            for i, title in enumerate(titles):
                description = descriptions[i] if i < len(descriptions) else "Suggested project"
                tech_list = []
                if i < len(techs):
                    tech_list = re.findall(r'"([^"]*)"', techs[i])
                suggested_projects.append({
                    "title": title,
                    "description": description,
                    "tech_to_use": tech_list
                })

        result["project_feedback"]["strong_projects"] = strong_projects
        result["project_feedback"]["weak_or_irrelevant_projects"] = weak_projects
        result["project_feedback"]["suggested_new_projects"] = suggested_projects

        # Try to extract skill gap analysis
        matched_skills = []
        missing_skills = []
        recommended_skills = []

        # Extract matched skills
        matched_section = re.search(r'"matched_skills"\s*:\s*\[([^\]]*)\]', json_str, re.DOTALL)
        if matched_section:
            matched_content = matched_section.group(1)
            matched_skills = re.findall(r'"([^"]*)"', matched_content)

        # Extract missing critical skills
        missing_section = re.search(r'"missing_critical_skills"\s*:\s*\[([^\]]*)\]', json_str, re.DOTALL)
        if missing_section:
            missing_content = missing_section.group(1)
            skills = re.findall(r'"skill"\s*:\s*"([^"]*)"', missing_content)
            importances = re.findall(r'"importance"\s*:\s*"([^"]*)"', missing_content)
            how_tos = re.findall(r'"how_to_learn"\s*:\s*"([^"]*)"', missing_content)
            for i, skill in enumerate(skills):
                importance = importances[i] if i < len(importances) else "important"
                how_to = how_tos[i] if i < len(how_tos) else "Research and practice"
                missing_skills.append({
                    "skill": skill,
                    "importance": importance,
                    "how_to_learn": how_to
                })

        # Extract recommended skills to add
        recommended_section = re.search(r'"recommended_skills_to_add"\s*:\s*\[([^\]]*)\]', json_str, re.DOTALL)
        if recommended_section:
            recommended_content = recommended_section.group(1)
            recommended_skills = re.findall(r'"([^"]*)"', recommended_content)

        result["skill_gap_analysis"]["matched_skills"] = matched_skills
        result["skill_gap_analysis"]["missing_critical_skills"] = missing_skills
        result["skill_gap_analysis"]["recommended_skills_to_add"] = recommended_skills

        # Try to extract certification suggestions
        certs = []
        cert_section = re.search(r'"certification_suggestions"\s*:\s*\[((?:[^\[\]]|(?:\[(?:[^\[\]]|(?:\[(?:[^\[\]])*\]))*\]))*)\]', json_str, re.DOTALL)
        if cert_section:
            cert_content = cert_section.group(1)
            # Extract all certification objects
            cert_objects = re.findall(r'\{[^}]*\}', cert_content, re.DOTALL)
            for cert_obj in cert_objects:
                name_match = re.search(r'"name"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', cert_obj)
                provider_match = re.search(r'"provider"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', cert_obj)
                reason_match = re.search(r'"reason"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', cert_obj)
                priority_match = re.search(r'"priority"\s*:\s*"([^"]*)"', cert_obj)
                
                if name_match:
                    name = name_match.group(1).replace('\\"', '"').replace('\\n', '\n')
                    provider = provider_match.group(1).replace('\\"', '"').replace('\\n', '\n') if provider_match else "Online Platform"
                    reason = reason_match.group(1).replace('\\"', '"').replace('\\n', '\n') if reason_match else "Relevant certification"
                    priority = priority_match.group(1) if priority_match else "medium"
                    certs.append({
                        "name": name,
                        "provider": provider,
                        "reason": reason,
                        "priority": priority
                    })

        result["certification_suggestions"] = certs

        # Try to extract resume improvement tips
        tips = []
        tips_section = re.search(r'"resume_improvement_tips"\s*:\s*\[((?:[^\[\]]|(?:\[(?:[^\[\]]|(?:\[(?:[^\[\]])*\]))*\]))*)\]', json_str, re.DOTALL)
        if tips_section:
            tips_content = tips_section.group(1)
            # Find all quoted strings that represent tips
            tips = re.findall(r'"([^"]*(?:\\.[^"]*)*)"', tips_content)
            # Unescape the tips
            tips = [tip.replace('\\"', '"').replace('\\n', '\n').replace('\\t', '\t') for tip in tips]

        result["resume_improvement_tips"] = tips

        return result
    except Exception as e:
        logger.warning("Last resort parsing failed: %s", e)
        # Return minimal valid structure
        return {
            "overall_fit_score": 50,
            "overall_fit_summary": "Analysis could not be completed. Please try again.",
            "project_feedback": {"strong_projects": [], "weak_or_irrelevant_projects": [], "suggested_new_projects": []},
            "skill_gap_analysis": {"matched_skills": [], "missing_critical_skills": [], "recommended_skills_to_add": []},
            "certification_suggestions": [],
            "resume_improvement_tips": []
        }


def run_analysis(company: dict, github: dict, resume: dict, jd: dict) -> dict:
    """
    Calls Gemini API with structured prompt and returns parsed analysis dict.
    """
    _configure()

    prompt = _build_prompt(company, github, resume, jd)
    logger.debug(
        "Building Gemini prompt: company=%s github_user=%s resume_skills=%s jd_keywords=%s prompt_length=%s",
        company.get("company_name"),
        github.get("user_info", {}).get("username"),
        len(resume.get("skills", [])),
        len(jd.get("keywords", [])),
        len(prompt),
    )

    model = sdk.model("google/gemini-2.5-pro")
    response = model.run([
        {
            "role": "user",
            "content": prompt
        }
    ])

    # Check for API errors
    if response.error:
        logger.error("Bytez API error: %s", response.error)
        return {
            "error": f"Bytez API error: {response.error}",
            "raw_response": ""
        }

    # Handle response.output - Bytez returns message objects
    if isinstance(response.output, dict):
        # Extract content from message format: {"role": "assistant", "content": "..."}
        raw = response.output.get("content", "")
    else:
        raw = response.output or ""
    
    logger.debug("Gemini raw response length=%s", len(raw))
    cleaned = _extract_json_block(raw)
    logger.debug("Gemini cleaned response length=%s", len(cleaned))

    try:
        analysis = _robust_json_parse(cleaned)
        logger.debug("Gemini JSON parse succeeded")
    except json.JSONDecodeError as e:
        logger.error(
            "Gemini JSON parsing failed after all strategies; cleaned_excerpt=%s; raw_excerpt=%s",
            cleaned[:300].replace("\n", " "),
            raw[:300].replace("\n", " "),
        )
        return {
            "error": f"Gemini returned non-JSON output: {str(e)}",
            "raw_response": raw[:2000]
        }

    if not isinstance(analysis, dict):
        logger.error("Gemini output parsed to non-dict type: %s", type(analysis))
        return {
            "error": "Gemini returned invalid JSON output.",
            "raw_response": raw[:2000]
        }

    required_keys = [
        "overall_fit_score",
        "overall_fit_summary",
        "project_feedback",
        "skill_gap_analysis",
        "certification_suggestions",
        "resume_improvement_tips",
    ]
    missing_keys = [k for k in required_keys if k not in analysis]
    if missing_keys:
        logger.error(
            "Gemini returned incomplete analysis: missing keys %s; raw_excerpt=%s",
            missing_keys,
            raw[:500].replace("\n", " "),
        )
        return {
            "error": f"Gemini returned incomplete analysis: missing keys {', '.join(missing_keys)}.",
            "raw_response": raw[:2000]
        }

    logger.debug(
        "Gemini analysis parsed successfully keys=%s score=%s",
        list(analysis.keys()),
        analysis.get("overall_fit_score"),
    )
    return analysis
