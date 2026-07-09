"""
Kaggle: fetch + score in one place.

Same pattern as platforms/github.py - no separate collector/analyzer.
One function in, one dict out.

Auth: relies on the `kaggle` package finding your API token automatically
at ~/.kaggle/kaggle.json (or KAGGLE_USERNAME / KAGGLE_KEY env vars).
"""

import json
import os
import re
import tempfile

from kaggle.api.kaggle_api_extended import KaggleApi

MAX_NOTEBOOKS = 5  # keep runtime fast; revisit if needed

# Rough heuristic keyword buckets, checked against notebook source code.
CLEANING_HINTS = ["dropna", "fillna", "isnull", "drop_duplicates", "astype"]
VIZ_HINTS = ["matplotlib", "seaborn", "plotly", ".plot(", "sns."]
MODEL_HINTS = ["sklearn", "tensorflow", "keras", "torch", "xgboost", "lightgbm", ".fit("]


def extract_username(profile_url: str) -> str:
    match = re.search(r"kaggle\.com/([A-Za-z0-9\-_]+)", profile_url)
    if not match:
        raise ValueError("That doesn't look like a valid Kaggle profile URL.")
    return match.group(1)


def _get_api() -> KaggleApi:
    api = KaggleApi()
    api.authenticate()  # raises clearly if kaggle.json isn't found/valid
    return api


def assess_kaggle_profile(profile_url: str) -> dict:
    username = extract_username(profile_url)
    api = _get_api()

    kernels = api.kernels_list(user=username, page_size=MAX_NOTEBOOKS)
    if not kernels:
        return {
            "username": username,
            "overall_score": 0,
            "notebooks": [],
            "notes": ["No public notebooks found for this user."],
        }

    notebook_scores = []
    with tempfile.TemporaryDirectory() as tmp_dir:
        for kernel in kernels:
            notebook_scores.append(_score_kernel(api, kernel, tmp_dir))

    overall = round(sum(n["score"] for n in notebook_scores) / len(notebook_scores), 1)

    return {
        "username": username,
        "overall_score": overall,
        "notebooks": notebook_scores,
    }


def _score_kernel(api: KaggleApi, kernel, tmp_dir: str) -> dict:
    ref = kernel.ref  # e.g. "username/notebook-slug"
    title = getattr(kernel, "title", ref)
    score = 0
    notes = []

    kernel_dir = os.path.join(tmp_dir, ref.replace("/", "_"))
    os.makedirs(kernel_dir, exist_ok=True)

    try:
        api.kernels_pull(ref, path=kernel_dir)
    except Exception as e:
        return {"name": title, "url": f"https://www.kaggle.com/code/{ref}", "score": 0, "notes": [f"Could not download: {e}"]}

    code_text, markdown_cell_count = _extract_notebook_text(kernel_dir)

    if not code_text:
        return {"name": title, "url": f"https://www.kaggle.com/code/{ref}", "score": 0, "notes": ["No source code found in notebook"]}

    lowered = code_text.lower()

    if markdown_cell_count > 0:
        score += 20
    else:
        notes.append("No markdown documentation cells")

    if any(hint in lowered for hint in CLEANING_HINTS):
        score += 25
    else:
        notes.append("No data cleaning detected")

    if any(hint in lowered for hint in VIZ_HINTS):
        score += 25
    else:
        notes.append("No visualization detected")

    if any(hint in lowered for hint in MODEL_HINTS):
        score += 30
    else:
        notes.append("No model-building detected")

    return {
        "name": title,
        "url": f"https://www.kaggle.com/code/{ref}",
        "score": min(score, 100),
        "notes": notes,
    }


def _extract_notebook_text(kernel_dir: str) -> tuple[str, int]:
    """Pull code + count markdown cells out of whatever .ipynb landed in kernel_dir."""
    for fname in os.listdir(kernel_dir):
        if fname.endswith(".ipynb"):
            with open(os.path.join(kernel_dir, fname), "r", encoding="utf-8") as f:
                notebook = json.load(f)

            code_parts = []
            markdown_count = 0
            for cell in notebook.get("cells", []):
                source = "".join(cell.get("source", []))
                if cell.get("cell_type") == "code":
                    code_parts.append(source)
                elif cell.get("cell_type") == "markdown":
                    markdown_count += 1

            return "\n".join(code_parts), markdown_count

    # Non-notebook kernels (plain .py scripts) - Kaggle allows these too.
    for fname in os.listdir(kernel_dir):
        if fname.endswith(".py"):
            with open(os.path.join(kernel_dir, fname), "r", encoding="utf-8") as f:
                return f.read(), 0

    return "", 0