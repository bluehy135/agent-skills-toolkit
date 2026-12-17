---
name: git-changelog
description: Generate grouped Markdown release notes (changelog) from git history using Conventional Commits. Use when the user asks for a changelog, release notes, a version summary, or what changed between two git refs or since the last tag.
---

# Git Changelog

Turn `git log` into readable, grouped release notes. Commits are classified by
[Conventional Commits](https://www.conventionalcommits.org/) type
(`feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `build`, `ci`, `style`, `chore`, `revert`),
breaking changes are surfaced first, and anything else lands under **Other Changes**.

## When to use

- The user asks to "write a changelog" / "generate release notes" / "summarize what changed since vX".
- Preparing a release: pass `--version v1.2.0` to get a ready-to-paste section.
- Reviewing changes between two refs or branches.

## Requirements

- Python 3.9+ (standard library only, no `pip install` needed).
- A git repository; the `git` executable must be on `PATH`.

## Usage

Run from the repository root (or pass `--repo PATH`):

```bash
# Commits since the last tag (or full history if there are no tags)
python scripts/changelog.py

# Release section for a specific version
python scripts/changelog.py --version v1.2.0

# Explicit range
python scripts/changelog.py --from v1.0.0 --to v1.1.0

# Machine-readable output for further processing
python scripts/changelog.py --json
```

### Options

| Option | Description |
| --- | --- |
| `--repo PATH` | Repository path (default: `.`) |
| `--from REF` | Start ref, exclusive (default: last tag, or full history) |
| `--to REF` | End ref, inclusive (default: `HEAD`) |
| `--version TEXT` | Title of the changelog section, e.g. `v1.2.0` (default: `Unreleased`) |
| `--date TEXT` | Release date text (default: today, `YYYY-MM-DD`) |
| `--json` | Output JSON instead of Markdown |

## Example output

```markdown
## v1.2.0 (2026-12-17)

_Range: `v1.1.0..HEAD` · 4 commit(s)_

### Breaking Changes

- **api**: drop legacy endpoint (`a1b2c3d`) — Alice

### Features

- **ui**: add login button (`e4f5a6b`) — Bob
- **api**: drop legacy endpoint (`a1b2c3d`) — Alice

### Bug Fixes

- correct typo in docs (`9c8d7e6`) — Bob
```

## Workflow tips for the agent

1. Run the script first; do not hand-write commit lists from memory.
2. If the output looks sparse, check whether the last tag is recent; fall back to
   `--from <first-commit>` or list tags with `git tag --sort=-creatordate` and ask the user which baseline to use.
3. Pass the user's requested version (e.g. `v2.0.0`) via `--version` and keep the
   Markdown section intact when answering.
4. Commits that do not follow Conventional Commits are still included under
   **Other Changes** — never drop them silently.
