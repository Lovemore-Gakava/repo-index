#!/usr/bin/env python3
"""Build README.md: my repos grouped by theme topic.

Own repos are grouped by their `theme-*` topic (set in each repo's
About > Topics). Org repos are listed statically from themes.json.

Rules:
  - archived repos with no theme topic go to the archive theme
  - repos with no theme topic go to an "Untagged" section at the top
  - a repo with several theme topics appears under each

Usage:
  GITHUB_TOKEN=... python scripts/build_readme.py           # live API
  python scripts/build_readme.py --input repos.json         # offline test
Standard library only.
"""
import argparse
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE_TOPIC = "theme-archive"


def fetch_repos(token):
    repos, page = [], 1
    while True:
        url = (
            "https://api.github.com/user/repos"
            f"?affiliation=owner&per_page=100&page={page}"
        )
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "repo-index-builder",
            },
        )
        with urllib.request.urlopen(req) as resp:
            batch = json.load(resp)
        if not batch:
            return repos
        repos.extend(batch)
        page += 1


def esc(text):
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def repo_row(r):
    flags = []
    if r.get("private"):
        flags.append("🔒")
    if r.get("fork"):
        flags.append("🍴")
    if r.get("archived"):
        flags.append("🗄️")
    name = f"[{r['name']}]({r['html_url']})" + (" " + " ".join(flags) if flags else "")
    updated = (r.get("pushed_at") or "")[:10]
    return f"| {name} | {esc(r.get('description'))} | {r.get('language') or ''} | {updated} |"


def table(repos):
    lines = ["| Repo | Description | Lang | Last push |", "|---|---|---|---|"]
    repos = sorted(repos, key=lambda r: r.get("pushed_at") or "", reverse=True)
    lines += [repo_row(r) for r in repos]
    return lines


def build(repos, config):
    owner = config["owner"]
    exclude = set(config.get("exclude", []))
    repos = [r for r in repos if r["name"] not in exclude]
    theme_topics = [t["topic"] for t in config["themes"]]

    grouped = {t: [] for t in theme_topics}
    untagged = []
    for r in repos:
        tags = [t for t in r.get("topics", []) if t in grouped]
        if not tags and r.get("archived"):
            tags = [ARCHIVE_TOPIC]
        if not tags:
            untagged.append(r)
        for t in tags:
            grouped[t].append(r)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [
        "# My repos by theme",
        "",
        f"_Generated {now} from `theme-*` topics. Don't edit by hand: "
        "change a repo's topics or `themes.json`, then re-run the workflow._",
        "",
        "🔒 private · 🍴 fork · 🗄️ archived",
        "",
        "**Jump to:** "
        + " · ".join(
            f"[{t['title'].split(' (')[0]}](#{slug(t['title'])})" for t in config["themes"]
        ),
        "",
    ]

    if untagged:
        out += [
            "## ⚠️ Untagged",
            "",
            "Add a `theme-*` topic to these so they find their section.",
            "",
            *table(untagged),
            "",
        ]

    for t in config["themes"]:
        own = grouped[t["topic"]]
        orgs = t.get("org_repos", [])
        search = f"https://github.com/search?q=user%3A{owner}+topic%3A{t['topic']}&type=repositories"
        body = []
        if t.get("blurb"):
            body += [t["blurb"], ""]
        if own:
            body += table(own) + [""]
        if orgs:
            body += ["**Contributor to:**", ""]
            body += [f"- [{o}](https://github.com/{o})" for o in orgs]
            body += [""]
        if not own and not orgs:
            body += ["_Nothing here yet._", ""]

        count = len(own) + len(orgs)
        heading = f"## {t['title']}"
        meta = f"{count} repos · [live topic search]({search})"
        if t.get("collapsed"):
            out += [heading, "", meta, "", "<details><summary>Show</summary>", "", *body, "</details>", ""]
        else:
            out += [heading, "", meta, "", *body]

    out += [
        "---",
        "",
        "<details><summary>How this page works</summary>",
        "",
        "- **New repo?** Add a `theme-*` topic in its About settings. It appears here on the next run.",
        "- **New theme or org repo?** Edit `themes.json` (pushing it triggers a rebuild).",
        "- **Rebuild now:** Actions → *Build README* → *Run workflow*. It also runs every Monday.",
        "- Topics are read with the `REPO_INDEX_TOKEN` secret (fine-grained PAT, all repos, Metadata: read).",
        "- `topics.tsv` + `scripts/apply_topics.sh` were the one-off initial tagging.",
        "",
        "</details>",
    ]
    return "\n".join(out).rstrip() + "\n"


def slug(title):
    # GitHub heading anchors: lowercase, drop punctuation except - and space, spaces -> -
    keep = "".join(c for c in title.lower() if c.isalnum() or c in " -")
    return keep.replace(" ", "-")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="read repos from a JSON file instead of the API")
    ap.add_argument("--output", default=str(ROOT / "README.md"))
    args = ap.parse_args()

    config = json.loads((ROOT / "themes.json").read_text())
    if args.input:
        repos = json.loads(Path(args.input).read_text())
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit("GITHUB_TOKEN is not set")
        repos = fetch_repos(token)

    Path(args.output).write_text(build(repos, config))
    print(f"Wrote {args.output} from {len(repos)} repos")


if __name__ == "__main__":
    main()
