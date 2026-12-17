import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
CHANGELOG = SKILLS_DIR / "git-changelog" / "scripts" / "changelog.py"
PROFILE = SKILLS_DIR / "csv-profile" / "scripts" / "profile_csv.py"
SCHEMA_GEN = SKILLS_DIR / "json-schema-gen" / "scripts" / "jsonschema_gen.py"

ENV = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")


def run_script(script, *args, cwd=None, check=True):
    proc = subprocess.run(
        [sys.executable, str(script), *[str(a) for a in args]],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=ENV,
        timeout=60,
    )
    if check and proc.returncode != 0:
        raise AssertionError(f"script failed ({proc.returncode}): {proc.stderr}")
    return proc


class SkillPackagingTests(unittest.TestCase):
    def test_every_skill_has_valid_frontmatter_and_script(self):
        skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
        self.assertEqual(
            [p.name for p in skill_dirs],
            ["csv-profile", "git-changelog", "json-schema-gen"],
        )
        for skill_dir in skill_dirs:
            with self.subTest(skill=skill_dir.name):
                skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
                self.assertTrue(skill_md.startswith("---\n"))
                frontmatter = skill_md.split("---", 2)[1]
                self.assertIn(f"name: {skill_dir.name}", frontmatter)
                self.assertIn("description:", frontmatter)
                self.assertTrue(list((skill_dir / "scripts").glob("*.py")))


class GitChangelogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self._git("init", "-q")
        self._git("config", "user.name", "Test User")
        self._git("config", "user.email", "test@example.com")
        self._git("config", "commit.gpgsign", "false")
        self.counter = 0

    def _git(self, *args):
        proc = subprocess.run(
            ["git", *args],
            cwd=self.repo,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr}")
        return proc.stdout.strip()

    def commit(self, message):
        self.counter += 1
        path = self.repo / f"file{self.counter}.txt"
        path.write_text(message, encoding="utf-8")
        self._git("add", path.name)
        self._git("commit", "-q", "-m", message)
        return self._git("rev-parse", "--short", "HEAD")

    def test_full_history_grouping(self):
        self.commit("feat(ui): add login button")
        self.commit("fix: correct typo in docs")
        self.commit("random update without type")
        self.commit("feat(api)!: drop legacy endpoint")
        self.commit("chore: bump version")
        out = run_script(CHANGELOG, "--repo", self.repo, "--version", "v1.0.0").stdout
        self.assertIn("## v1.0.0 (", out)
        self.assertIn("### Breaking Changes", out)
        self.assertIn("**api**: drop legacy endpoint", out)
        self.assertIn("### Features", out)
        self.assertIn("**ui**: add login button", out)
        self.assertIn("### Bug Fixes", out)
        self.assertIn("correct typo in docs", out)
        self.assertIn("### Other Changes", out)
        self.assertIn("random update without type", out)
        self.assertIn("### Chores", out)
        self.assertIn("bump version", out)
        self.assertLess(out.index("### Breaking Changes"), out.index("### Features"))

    def test_since_last_tag(self):
        self.commit("feat(ui): add login button")
        self.commit("fix: correct typo in docs")
        self._git("tag", "v1.0.0")
        self.commit("fix(cli): handle empty input")
        self.commit("docs: update readme")
        out = run_script(CHANGELOG, "--repo", self.repo).stdout
        self.assertIn("`v1.0.0..HEAD`", out)
        self.assertIn("**cli**: handle empty input", out)
        self.assertIn("update readme", out)
        self.assertNotIn("add login button", out)
        self.assertNotIn("### Features", out)

    def test_explicit_range(self):
        first = self.commit("feat(ui): add login button")
        self.commit("fix: correct typo in docs")
        third = self.commit("random update without type")
        self.commit("chore: bump version")
        out = run_script(CHANGELOG, "--repo", self.repo, "--from", first, "--to", third).stdout
        self.assertIn("correct typo in docs", out)
        self.assertIn("random update without type", out)
        self.assertNotIn("add login button", out)
        self.assertNotIn("bump version", out)

    def test_json_output(self):
        self.commit("feat(core): add parser")
        self.commit("fix: null check")
        proc = run_script(CHANGELOG, "--repo", self.repo, "--json")
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["commit_count"], 2)
        self.assertEqual(payload["version"], "Unreleased")
        sections = {group["section"]: group["items"] for group in payload["groups"]}
        self.assertEqual(sections["Features"][0]["scope"], "core")
        self.assertEqual(sections["Features"][0]["subject"], "add parser")
        self.assertEqual(sections["Bug Fixes"][0]["subject"], "null check")

    def test_empty_range(self):
        self.commit("feat: only commit")
        self._git("tag", "v1.0.0")
        proc = run_script(CHANGELOG, "--repo", self.repo)
        self.assertIn("No commits found", proc.stderr)


class CsvProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.csv_path = Path(self.tmp.name) / "people.csv"
        self.csv_path.write_text(
            "id,score,city,joined,note\n"
            "1,90.5,Beijing,2026-01-01,ok\n"
            "2,,Shanghai,2026-01-02,\n"
            "3,75,Beijing,2026-01-03,good\n"
            "3,75,Beijing,2026-01-03,good\n",
            encoding="utf-8",
        )

    def test_markdown_output(self):
        out = run_script(PROFILE, self.csv_path).stdout
        self.assertIn("- Rows: 4", out)
        self.assertIn("- Columns: 5", out)
        self.assertIn("- Duplicate rows: 1", out)
        self.assertIn("| 1 | id | integer | 4 | 0.0% | 3 | 1 | 3 | 2.25 |", out)
        self.assertIn("| 2 | score | number | 3 | 25.0% | 2 | 75 | 90.5 | 80.1667 |", out)
        self.assertIn("| 3 | city | string | 4 | 0.0% | 2 |", out)
        self.assertIn("| 4 | joined | date | 4 | 0.0% | 3 | 2026-01-01 00:00:00 | 2026-01-03 00:00:00 |", out)
        self.assertIn("'Beijing': 3 (75.0%)", out)

    def test_json_output(self):
        payload = json.loads(run_script(PROFILE, self.csv_path, "--json").stdout)
        self.assertEqual(payload["rows"], 4)
        self.assertEqual(payload["duplicate_rows"], 1)
        columns = {col["name"]: col for col in payload["columns"]}
        self.assertEqual(columns["id"]["type"], "integer")
        self.assertEqual(columns["score"]["nulls"], 1)
        self.assertEqual(columns["score"]["mean"], 80.1667)
        self.assertEqual(columns["score"]["unique"], 2)
        self.assertEqual(columns["joined"]["type"], "date")
        self.assertEqual(columns["city"]["top_values"][0], {"value": "Beijing", "count": 3})

    def test_top_option(self):
        payload = json.loads(run_script(PROFILE, self.csv_path, "--json", "--top", "1").stdout)
        for col in payload["columns"]:
            self.assertLessEqual(len(col["top_values"]), 1)

    def test_gbk_file(self):
        path = Path(self.tmp.name) / "gbk.csv"
        path.write_bytes("名称,数值\n苹果,1\n香蕉,2\n".encode("gb18030"))
        payload = json.loads(run_script(PROFILE, path, "--json").stdout)
        self.assertEqual(payload["columns"][0]["name"], "名称")
        self.assertEqual(payload["columns"][1]["type"], "integer")

    def test_missing_file(self):
        proc = run_script(PROFILE, Path(self.tmp.name) / "nope.csv", check=False)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("error:", proc.stderr)


class JsonSchemaGenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sample = Path(self.tmp.name) / "user.json"
        self.sample.write_text(
            json.dumps(
                {
                    "id": 1,
                    "name": "Alice",
                    "email": "alice@example.com",
                    "active": True,
                    "score": 9.5,
                    "created_at": "2026-01-01T08:00:00Z",
                    "homepage": "https://example.com",
                    "tags": ["a", "b"],
                    "address": {"city": "Beijing", "zip": "100000"},
                    "items": [
                        {"sku": "A1", "qty": 2, "price": 1.5},
                        {"sku": "B2", "qty": 1, "price": 2.0},
                    ],
                }
            ),
            encoding="utf-8",
        )

    def test_inferred_schema(self):
        schema = json.loads(run_script(SCHEMA_GEN, self.sample).stdout)
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["title"], "user schema")
        self.assertEqual(schema["type"], "object")
        props = schema["properties"]
        self.assertEqual(props["id"], {"type": "integer"})
        self.assertEqual(props["name"], {"type": "string"})
        self.assertEqual(props["email"], {"type": "string", "format": "email"})
        self.assertEqual(props["active"], {"type": "boolean"})
        self.assertEqual(props["score"], {"type": "number"})
        self.assertEqual(props["created_at"], {"type": "string", "format": "date-time"})
        self.assertEqual(props["homepage"], {"type": "string", "format": "uri"})
        self.assertEqual(props["tags"], {"type": "array", "items": {"type": "string"}})
        self.assertEqual(
            props["address"],
            {
                "type": "object",
                "properties": {"city": {"type": "string"}, "zip": {"type": "string"}},
                "required": ["city", "zip"],
            },
        )
        items = props["items"]
        self.assertEqual(items["type"], "array")
        self.assertEqual(items["items"]["type"], "object")
        self.assertEqual(items["items"]["properties"]["qty"], {"type": "integer"})
        self.assertEqual(items["items"]["properties"]["price"], {"type": "number"})
        self.assertEqual(items["items"]["required"], ["sku", "qty", "price"])
        self.assertEqual(schema["required"], sorted(schema["required"], key=schema["required"].index))
        self.assertIn("tags", schema["required"])

    def test_title_draft_and_strict(self):
        out = Path(self.tmp.name) / "schema.json"
        proc = run_script(
            SCHEMA_GEN, self.sample, "-o", out, "--title", "User", "--draft", "draft-07", "--strict"
        )
        self.assertIn("wrote", proc.stderr)
        schema = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "http://json-schema.org/draft-07/schema#")
        self.assertEqual(schema["title"], "User")
        self.assertIs(schema["additionalProperties"], False)
        self.assertIs(schema["properties"]["address"]["additionalProperties"], False)

    def test_merging_and_mixed_types(self):
        sample = Path(self.tmp.name) / "merge.json"
        sample.write_text(
            json.dumps(
                {
                    "records": [{"a": 1}, {"a": 2, "b": "x"}],
                    "mixed": [1, "two"],
                    "nullable": "hello",
                    "numbers": [1, 2.5],
                }
            ),
            encoding="utf-8",
        )
        schema = json.loads(run_script(SCHEMA_GEN, sample).stdout)
        props = schema["properties"]
        record_items = props["records"]["items"]
        self.assertEqual(record_items["required"], ["a"])
        self.assertEqual(record_items["properties"]["b"], {"type": "string"})
        self.assertEqual(
            props["mixed"], {"type": "array", "items": {"type": ["integer", "string"]}}
        )
        self.assertEqual(props["numbers"], {"type": "array", "items": {"type": "number"}})

    def test_nullable_root_array_and_formats(self):
        sample = Path(self.tmp.name) / "misc.json"
        sample.write_text(
            json.dumps(
                [
                    {
                        "nickname": None,
                        "uid": "123e4567-e89b-12d3-a456-426614174000",
                        "day": "2026-12-17",
                        "ip": "192.168.1.10",
                    }
                ]
            ),
            encoding="utf-8",
        )
        schema = json.loads(run_script(SCHEMA_GEN, sample).stdout)
        self.assertEqual(schema["type"], "array")
        props = schema["items"]["properties"]
        self.assertEqual(props["nickname"], {"type": "null"})
        self.assertEqual(props["uid"], {"type": "string", "format": "uuid"})
        self.assertEqual(props["day"], {"type": "string", "format": "date"})
        self.assertEqual(props["ip"], {"type": "string", "format": "ipv4"})

    def test_invalid_json(self):
        bad = Path(self.tmp.name) / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        proc = run_script(SCHEMA_GEN, bad, check=False)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("invalid JSON", proc.stderr)


if __name__ == "__main__":
    unittest.main()
