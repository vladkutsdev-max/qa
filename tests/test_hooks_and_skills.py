"""Unit tests for QA Guard hooks, skill linting, new-skill scaffolding, evals, and doctor checks."""

from __future__ import annotations

import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(REPO_ROOT / "hooks"))

from qa_guard import process_hook_event
from qa_toolbox import run_doctor, validate_skills_dir
from qa_toolbox.evals_runner import run_skill_evals


class TestHooksAndSkills(unittest.TestCase):
    def test_qa_guard_blocks_force_push_variants_regardless_of_flag_order(self) -> None:
        blocked_cmds = [
            "git push --force origin main",
            "git push origin main --force",
            "git push origin main -f",
            "git push origin HEAD:main --force-with-lease",
            "git push origin +main",
            "git push origin +refs/heads/master",
        ]
        for cmd in blocked_cmds:
            res = process_hook_event(
                {
                    "hookEventName": "PreToolUse",
                    "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
                }
            )
            self.assertEqual(res["decision"], "deny", f"Expected deny for: {cmd}")

        allowed = process_hook_event(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force-with-lease origin feat/test"}},
            }
        )
        self.assertEqual(allowed["decision"], "allow")

    def test_qa_guard_blocks_bulk_git_add_when_sensitive_files_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-b", "main", tmp], check=True, capture_output=True)

            # Bare git push -f while on main must be blocked
            bare_force = process_hook_event(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": tmp,
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "git push -f"}},
                }
            )
            self.assertEqual(bare_force["decision"], "deny")

            # git add . allowed when only .env.example and sanitized HAR exist
            (Path(tmp) / ".env.example").write_text("KEY=placeholder\n", encoding="utf-8")
            (Path(tmp) / "trace.sanitized.har").write_text("{}\n", encoding="utf-8")
            ok_add = process_hook_event(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": tmp,
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "git add ."}},
                }
            )
            self.assertEqual(ok_add["decision"], "allow")

            # git add . MUST block when .env or raw .har exists
            (Path(tmp) / ".env").write_text("SECRET=123\n", encoding="utf-8")
            bad_add_dot = process_hook_event(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": tmp,
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "git add ."}},
                }
            )
            self.assertEqual(bad_add_dot["decision"], "deny")

            bad_add_all = process_hook_event(
                {
                    "hookEventName": "PreToolUse",
                    "cwd": tmp,
                    "toolCall": {"name": "run_command", "args": {"CommandLine": "git add -A"}},
                }
            )
            self.assertEqual(bad_add_all["decision"], "deny")

    def test_qa_guard_blocks_raw_har_writes_and_stop_antipatterns(self) -> None:
        deny_har = process_hook_event(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git add prod.har"}},
            }
        )
        self.assertEqual(deny_har["decision"], "deny")

        deny_key = process_hook_event(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {
                    "name": "write_to_file",
                    "args": {
                        "TargetFile": "/tmp/foo.ts",
                        "CodeContent": "const k = '-----BEGIN RSA PRIVATE KEY-----';",
                    },
                },
            }
        )
        self.assertEqual(deny_key["decision"], "deny")

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", tmp], check=True, capture_output=True)
            tests_dir = Path(tmp) / "tests"
            tests_dir.mkdir()
            (tests_dir / "bad.spec.ts").write_text("await page.waitForTimeout(1000);\n", encoding="utf-8")

            stop_block = process_hook_event({"hookEventName": "Stop", "cwd": tmp, "continuationActive": False})
            self.assertEqual(stop_block["decision"], "continue")

            stop_once = process_hook_event({"hookEventName": "Stop", "cwd": tmp, "continuationActive": True})
            self.assertEqual(stop_once, {})

    def test_repo_skills_evals_and_validator(self) -> None:
        report = validate_skills_dir(REPO_ROOT / "skills")
        self.assertTrue(report["valid"], f"Skill validation errors: {report['errors']}")
        self.assertEqual(report["skills_checked"], 7)

        eval_report = run_skill_evals(REPO_ROOT)
        self.assertTrue(eval_report["ok"], f"Eval failures: {eval_report}")

        doc_report = run_doctor(REPO_ROOT, target_dir=REPO_ROOT)
        self.assertTrue(doc_report["ok"], f"Doctor failed: {doc_report}")

    def test_skills_validator_catches_spec_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "Bad_Skill"
            bad.mkdir()
            (bad / "SKILL.md").write_text(
                "---\nname: bad--name\ndescription: ''\n---\nSee [missing](references/missing.md)\n",
                encoding="utf-8",
            )
            report = validate_skills_dir(tmp)
            self.assertFalse(report["valid"])
            joined = "\n".join(report["errors"])
            self.assertIn("invalid 'name'", joined)
            self.assertIn("must match directory name", joined)
            self.assertIn("missing required non-empty 'description'", joined)
            self.assertIn("broken relative link", joined)

    def test_new_skill_scaffolding_validates_cleanly(self) -> None:
        ns = runpy.run_path(str(REPO_ROOT / "tools" / "new-skill"))
        scaffold_skill = ns["scaffold_skill"]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            shutil.copytree(REPO_ROOT / "skills", tmp_root / "skills")
            shutil.copytree(REPO_ROOT / "evals", tmp_root / "evals")

            created = scaffold_skill(tmp_root, "mobile-appium")
            self.assertTrue(Path(created["skill_md"]).is_file())
            self.assertTrue(Path(created["eval_file"]).is_file())

            lint_res = validate_skills_dir(tmp_root / "skills")
            self.assertTrue(lint_res["valid"], f"Scaffolded skill lint errors: {lint_res['errors']}")

            eval_res = run_skill_evals(tmp_root)
            self.assertTrue(eval_res["ok"], f"Scaffolded skill eval failure: {eval_res}")


if __name__ == "__main__":
    unittest.main()
