#!/usr/bin/env python3
"""Generate grouped Markdown release notes from git history (stdlib only).

Usage:
    python changelog.py [--repo PATH] [--from REF] [--to REF] [--version TEXT] [--json]
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import subprocess
import sys

CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^)]+)\))?(?P<breaking>!)?:\s*(?P<subject>.+)$"
)

TYPE_SECTIONS = (
    ("feat", "Features"),
    ("fix", "Bug Fixes"),
    ("perf", "Performance"),
    ("refactor", "Refactoring"),
    ("docs", "Documentation"),
    ("test", "Tests"),
    ("build", "Build System"),
    ("ci", "CI"),
    ("style", "Styles"),
    ("chore", "Chores"),
    ("revert", "Reverts"),
)
KNOWN_TYPES = {key for key, _ in TYPE_SECTIONS}
OTHER_SECTION = "Other Changes"
BREAKING_SECTION = "Breaking Changes"

FIELD_SEP = "\x1f"
RECORD_SEP = "\x1e"


def _git(repo, *args):
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _git_ok(repo, *args):
    proc = _git(repo, *args)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def last_tag(repo):
    proc = _git(repo, "describe", "--tags", "--abbrev=0")
    if proc.returncode != 0:
        return None
    tag = proc.stdout.strip()
    return tag or None


def collect_commits(repo, rev_range):
    fmt = (
        f"%h{FIELD_SEP}%s{FIELD_SEP}%an{FIELD_SEP}%ad{FIELD_SEP}%b{RECORD_SEP}"
    )
    output = _git_ok(
        repo, "log", "--no-merges", "--date=short", f"--pretty=format:{fmt}", rev_range
    )
    commits = []
    for record in output.split(RECORD_SEP):
        record = record.strip("\r\n")
        if not record.strip():
            continue
        parts = record.split(FIELD_SEP)
        if len(parts) < 4:
            continue
        body = parts[4].strip() if len(parts) > 4 else ""
        commits.append(
            {
                "short": parts[0].strip(),
                "subject": parts[1].strip(),
                "author": parts[2].strip(),
                "date": parts[3].strip(),
                "body": body,
            }
        )
    return commits


def classify(commit):
    subject = commit["subject"]
    body = commit.get("body", "")
    body_breaking = "BREAKING CHANGE:" in body or "BREAKING-CHANGE:" in body
    match = CONVENTIONAL_RE.match(subject)
    if not match or match.group("type").lower() not in KNOWN_TYPES:
        return {
            "type": "other",
            "scope": "",
            "subject": subject,
            "breaking": body_breaking,
        }
    return {
        "type": match.group("type").lower(),
        "scope": match.group("scope") or "",
        "subject": match.group("subject").strip(),
        "breaking": bool(match.group("breaking")) or body_breaking,
    }


def build_groups(commits):
    parsed = []
    for commit in commits:
        parsed.append({**commit, **classify(commit)})

    def entry(commit):
        return {
            "scope": commit["scope"],
            "subject": commit["subject"],
            "short": commit["short"],
            "author": commit["author"],
            "date": commit["date"],
            "type": commit["type"],
            "breaking": commit["breaking"],
        }

    groups = []
    breaking = [entry(c) for c in parsed if c["breaking"]]
    if breaking:
        groups.append((BREAKING_SECTION, breaking))
    for key, title in TYPE_SECTIONS:
        entries = [entry(c) for c in parsed if c["type"] == key]
        if entries:
            groups.append((title, entries))
    others = [entry(c) for c in parsed if c["type"] == "other"]
    if others:
        groups.append((OTHER_SECTION, others))
    return groups


def render_markdown(groups, version=None, date_str=None, commit_count=0, rev_range=""):
    title = version or "Unreleased"
    lines = [f"## {title}" + (f" ({date_str})" if date_str else "")]
    if rev_range:
        lines.append("")
        lines.append(f"_Range: `{rev_range}` · {commit_count} commit(s)_")
    for section, entries in groups:
        lines.append("")
        lines.append(f"### {section}")
        lines.append("")
        for item in entries:
            prefix = f"**{item['scope']}**: " if item["scope"] else ""
            lines.append(f"- {prefix}{item['subject']} (`{item['short']}`) — {item['author']}")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="changelog.py",
        description="Generate grouped Markdown release notes from git history.",
    )
    parser.add_argument("--repo", default=".", help="path to the git repository (default: .)")
    parser.add_argument("--from", dest="from_ref", help="start ref (exclusive); default: last tag, or full history")
    parser.add_argument("--to", dest="to_ref", default="HEAD", help="end ref (inclusive); default: HEAD")
    parser.add_argument("--version", help="version title, e.g. v1.2.0 (default: Unreleased)")
    parser.add_argument("--date", help="release date text (default: today)")
    parser.add_argument("--json", action="store_true", help="output JSON instead of Markdown")
    args = parser.parse_args(argv)

    try:
        if args.from_ref:
            rev_range = f"{args.from_ref}..{args.to_ref}"
        else:
            tag = last_tag(args.repo)
            rev_range = f"{tag}..{args.to_ref}" if tag else args.to_ref
        commits = collect_commits(args.repo, rev_range)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not commits:
        print(f"No commits found in range '{rev_range}'.", file=sys.stderr)
        return 0

    groups = build_groups(commits)
    if args.json:
        payload = {
            "version": args.version or "Unreleased",
            "date": args.date or _dt.date.today().isoformat(),
            "range": rev_range,
            "commit_count": len(commits),
            "groups": [
                {"section": section, "items": entries} for section, entries in groups
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        date_str = args.date or _dt.date.today().isoformat()
        print(
            render_markdown(
                groups,
                version=args.version,
                date_str=date_str,
                commit_count=len(commits),
                rev_range=rev_range,
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
