#!/usr/bin/env python3
"""Refresh the "Recently updated" block in the profile README.

Lists the organisation's most recently pushed public repositories.
Any network or data problem leaves the README untouched.

Usage: update_recent.py README.md [repos.json]
"""
import datetime
import html
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

ORG = "RunIO-dev"
API = f"https://api.github.com/orgs/{ORG}/repos?type=public&sort=pushed&per_page=100"
LIMIT = 5
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
BLOCK = re.compile(r"(<!-- recent:start -->\n).*?(\n<!-- recent:end -->)", re.DOTALL)


class DataError(Exception):
    pass


def recent(repos, limit=LIMIT):
    """Public, active repositories, newest first."""
    if not isinstance(repos, list):
        raise DataError("expected a list of repositories")
    picked = []
    for repo in repos:
        if not isinstance(repo, dict) or repo.get("private") is not False:
            continue
        name = repo.get("name") or "."
        if repo.get("fork") or repo.get("archived") or name.startswith("."):
            continue
        try:
            pushed = datetime.datetime.fromisoformat(repo["pushed_at"].replace("Z", "+00:00"))
        except (KeyError, AttributeError, ValueError):
            continue
        picked.append({
            "name": name,
            "url": f"https://github.com/{ORG}/{name}",
            "description": (repo.get("description") or "").strip(),
            "pushed": pushed,
        })
    if not picked:
        raise DataError("no public repositories found")
    picked.sort(key=lambda r: (-r["pushed"].timestamp(), r["name"]))
    return picked[:limit]


def render(rows):
    items = []
    for r in rows:
        date = f"{r['pushed'].day} {MONTHS[r['pushed'].month - 1]} {r['pushed'].year}"
        items.append(f"<a href=\"{r['url']}\">{html.escape(r['name'])}</a> <sub>({date})</sub>")
    return "<p>" + " · ".join(items) + "</p>"


def replace_block(text, rows):
    match = BLOCK.search(text)
    if not match:
        raise ValueError("recent markers not found")
    return text[: match.start()] + match.group(1) + render(rows) + match.group(2) + text[match.end():]


def fetch_repos():
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "runio-profile"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(API, headers=headers), timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise DataError(f"could not read repositories: {error}") from error


def main(argv):
    path = pathlib.Path(argv[1] if len(argv) > 1 else "profile/README.md")
    text = path.read_text(encoding="utf-8")
    try:
        repos = json.loads(pathlib.Path(argv[2]).read_text(encoding="utf-8")) if len(argv) > 2 else fetch_repos()
        rows = recent(repos)
    except (DataError, ValueError, OSError) as error:
        print(f"::warning::Recent list not updated: {error}")
        return 0
    updated = replace_block(text, rows)
    if updated != text:
        path.write_text(updated, encoding="utf-8")
        print("Recent list updated.")
    else:
        print("Recent list already current.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
