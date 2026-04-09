"""
github/github_analyzer.py
Fetches and analyzes a GitHub profile using the GitHub REST API.
"""

import re
import requests
import os


GITHUB_API = "https://api.github.com"


def _headers():
    token = os.getenv("GITHUB_TOKEN", "")
    h = {"Accept": "application/vnd.github+json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def extract_username(github_url: str) -> str:
    """Extract GitHub username from URL."""
    github_url = github_url.rstrip("/")
    match = re.search(r"github\.com/([^/]+)$", github_url)
    if match:
        return match.group(1)
    # If they just typed a username directly
    return github_url.split("/")[-1]


def get_user_info(username: str) -> dict:
    url = f"{GITHUB_API}/users/{username}"
    resp = requests.get(url, headers=_headers(), timeout=10)
    if resp.status_code != 200:
        return {}
    data = resp.json()
    return {
        "username": data.get("login"),
        "name": data.get("name"),
        "bio": data.get("bio"),
        "public_repos": data.get("public_repos"),
        "followers": data.get("followers"),
        "company": data.get("company"),
        "blog": data.get("blog"),
        "location": data.get("location"),
    }


def get_repositories(username: str, max_repos: int = 30) -> list:
    url = f"{GITHUB_API}/users/{username}/repos"
    params = {"per_page": max_repos, "sort": "updated", "direction": "desc"}
    resp = requests.get(url, headers=_headers(), params=params, timeout=10)
    if resp.status_code != 200:
        return []

    repos = []
    for r in resp.json():
        if r.get("fork"):
            continue  # skip forks, focus on original work
        repos.append({
            "name": r.get("name"),
            "description": r.get("description") or "",
            "language": r.get("language") or "Unknown",
            "stars": r.get("stargazers_count", 0),
            "forks": r.get("forks_count", 0),
            "topics": r.get("topics", []),
            "url": r.get("html_url"),
            "updated_at": r.get("updated_at"),
        })
    return repos


def get_language_stats(username: str, repos: list) -> dict:
    """Aggregate language usage across top repos."""
    lang_counts = {}
    for repo in repos[:15]:  # limit API calls
        if repo["language"] and repo["language"] != "Unknown":
            lang_counts[repo["language"]] = lang_counts.get(repo["language"], 0) + 1
    # Sort descending
    sorted_langs = dict(sorted(lang_counts.items(), key=lambda x: x[1], reverse=True))
    return sorted_langs


def analyze_github(github_url: str) -> dict:
    """Main function: analyze a GitHub profile URL."""
    result = {
        "github_url": github_url,
        "user_info": {},
        "repositories": [],
        "top_languages": {},
        "top_projects": [],
        "error": None
    }

    try:
        username = extract_username(github_url)
        if not username:
            result["error"] = "Could not extract GitHub username"
            return result

        user_info = get_user_info(username)
        if not user_info:
            result["error"] = f"GitHub user '{username}' not found or API limit reached"
            return result

        result["user_info"] = user_info
        repos = get_repositories(username)
        result["repositories"] = repos
        result["top_languages"] = get_language_stats(username, repos)

        # Top projects = sorted by stars, then pick top 5
        top = sorted(repos, key=lambda x: (x["stars"], x["forks"]), reverse=True)[:5]
        result["top_projects"] = top

    except Exception as e:
        result["error"] = str(e)

    return result
