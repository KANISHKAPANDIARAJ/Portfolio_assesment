"""
Portfolio Assessment - lean rebuild.

GitHub + Kaggle wired in, one combined submit form. LeetCode next.
No dashboards, no PDFs, no separate collector/analyzer layers -
just fetch + score in one place per platform.
"""

from flask import Flask, render_template, request, redirect, url_for

from platforms.github import assess_github_profile
from platforms.kaggle import assess_kaggle_profile
from platforms.leetcode import assess_leetcode_profile

app = Flask(__name__)

# In-memory store. Fine for now - don't build persistence until you need it.
LAST_RESULT = {}


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/submit", methods=["POST"])
def submit():
    github_url = request.form.get("github_url", "").strip()
    kaggle_url = request.form.get("kaggle_url", "").strip()
    leetcode_url = request.form.get("leetcode_url", "").strip()

    if not github_url and not kaggle_url and not leetcode_url:
        return render_template("index.html", error="Please enter at least one profile URL.")

    combined = {}

    if github_url:
        try:
            combined["github"] = assess_github_profile(github_url)
        except Exception as e:
            return render_template("index.html", error=f"GitHub: {e}")

    if kaggle_url:
        try:
            combined["kaggle"] = assess_kaggle_profile(kaggle_url)
        except Exception as e:
            return render_template("index.html", error=f"Kaggle: {e}")

    if leetcode_url:
        try:
            combined["leetcode"] = assess_leetcode_profile(leetcode_url)
        except Exception as e:
            return render_template("index.html", error=f"LeetCode: {e}")

    LAST_RESULT["data"] = combined
    return redirect(url_for("show_result"))


@app.route("/result")
def show_result():
    if "data" not in LAST_RESULT:
        return redirect(url_for("index"))
    return render_template("result.html", result=LAST_RESULT["data"])




if __name__ == "__main__":
    app.run(debug=True)