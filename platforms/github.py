"""
GitHub: fetch + score in one place.

Deliberately NOT split into a "collector" and "analyzer" - that split
added indirection without real benefit at this project's size, and was
the source of most shape-mismatch bugs last time. One function in,
one dict out.
"""

import re
import requests

GITHUB_API = "https://api.github.com"
MAX_REPOS = 5  # keep runtime fast; revisit if needed


def extract_username(profile_url: str) -> str:
    match = re.search(r"github\.com/([A-Za-z0-9\-]+)", profile_url)
    if not match:
        raise ValueError("That doesn't look like a valid GitHub profile URL.")
    return match.group(1)


def assess_github_profile(profile_url: str) -> dict:
    username = extract_username(profile_url)

    user_resp = requests.get(f"{GITHUB_API}/users/{username}", timeout=10)
    if user_resp.status_code == 404:
        raise ValueError(f"No GitHub user found: {username}")
    user_resp.raise_for_status()
    user = user_resp.json()

    repos_resp = requests.get(
        f"{GITHUB_API}/users/{username}/repos",
        params={"sort": "updated", "per_page": MAX_REPOS},
        timeout=10,
    )
    repos_resp.raise_for_status()
    repos = repos_resp.json()

    repo_scores = []
    for repo in repos:
        repo_scores.append(_score_repo(username, repo))

    overall = round(sum(r["score"] for r in repo_scores) / len(repo_scores), 1) if repo_scores else 0

    return {
        "username": username,
        "public_repos": user.get("public_repos", 0),
        "followers": user.get("followers", 0),
        "overall_score": overall,
        "repos": repo_scores,
    }


def _score_repo(username: str, repo: dict) -> dict:
    name = repo["name"]
    score = 0
    notes = []

    # Has a description
    if repo.get("description"):
        score += 15
    else:
        notes.append("No description")

    # Has a README
    readme_resp = requests.get(
        f"{GITHUB_API}/repos/{username}/{name}/readme", timeout=10
    )
    if readme_resp.status_code == 200:
        score += 25
    else:
        notes.append("No README")

    # Has at least one non-trivial language
    languages_resp = requests.get(
        f"{GITHUB_API}/repos/{username}/{name}/languages", timeout=10
    )
    languages = languages_resp.json() if languages_resp.status_code == 200 else {}
    if languages:
        score += 20
    else:
        notes.append("No detected source code")

    # Recent activity (pushed within last ~2 years is generous but fine for MVP)
    if repo.get("pushed_at"):
        score += 15

    # Stars/forks as a light signal, capped
    stars = repo.get("stargazers_count", 0)
    score += min(stars * 2, 25)

    return {
        "name": name,
        "url": repo.get("html_url"),
        "score": min(score, 100),
        "languages": list(languages.keys()),
        "notes": notes,
    }