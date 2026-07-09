"""
LeetCode: fetch + score in one place.

Same pattern as platforms/github.py and platforms/kaggle.py.

Honest limitation (same as the old project, not a bug): LeetCode's
public API does not expose a user's actual submitted solution code
for most problems, so real code-quality scoring isn't possible here.
Instead we score on solved-problem *volume*, weighted by difficulty
(hard > medium > easy), which is the real signal this data allows.
"""

import re
import requests

LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql"

# Weighting: harder problems count for more.
DIFFICULTY_WEIGHTS = {"Easy": 1, "Medium": 1.5, "Hard": 2}

# Rough scaling: solving this many weighted-points worth of problems = 100.
# Tune this once you've seen a handful of real profiles come through.
VOLUME_SCORE_CEILING = 250


QUERY = """
query userProblemsSolved($username: String!) {
  matchedUser(username: $username) {
    username
    submitStats {
      acSubmissionNum {
        difficulty
        count
      }
    }
  }
}
"""


def extract_username(profile_url: str) -> str:
    match = re.search(r"leetcode\.com/(?:u/)?([A-Za-z0-9\-_]+)", profile_url)
    if not match:
        raise ValueError("That doesn't look like a valid LeetCode profile URL.")
    return match.group(1).rstrip("/")


def assess_leetcode_profile(profile_url: str) -> dict:
    username = extract_username(profile_url)

    resp = requests.post(
        LEETCODE_GRAPHQL_URL,
        json={"query": QUERY, "variables": {"username": username}},
        headers={"Content-Type": "application/json", "Referer": "https://leetcode.com"},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()

    matched_user = data.get("data", {}).get("matchedUser")
    if not matched_user:
        raise ValueError(f"No LeetCode user found: {username}")

    solved_by_difficulty = {"Easy": 0, "Medium": 0, "Hard": 0}
    for entry in matched_user["submitStats"]["acSubmissionNum"]:
        difficulty = entry["difficulty"]
        if difficulty in solved_by_difficulty:
            solved_by_difficulty[difficulty] = entry["count"]

    weighted_points = sum(
        solved_by_difficulty[d] * DIFFICULTY_WEIGHTS[d] for d in DIFFICULTY_WEIGHTS
    )
    volume_score = min(round((weighted_points / VOLUME_SCORE_CEILING) * 100, 1), 100)

    total_solved = sum(solved_by_difficulty.values())

    return {
        "username": username,
        "total_solved": total_solved,
        "solved_by_difficulty": solved_by_difficulty,
        "overall_score": volume_score,
        "notes": [
            "Score reflects solved-problem volume only, weighted by difficulty.",
            "LeetCode's public API doesn't expose submitted code, so code-quality scoring isn't possible here.",
        ],
    }