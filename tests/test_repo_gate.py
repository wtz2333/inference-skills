# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML>=6,<7", "tomli>=2; python_version < '3.11'", "pre-commit>=4,<5"]
# ///

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

GATE = Path(__file__).resolve().parents[1] / "skills/engineering/inference-mode/scripts/repo_gate.py"


class GateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "example repo"
        self.repo.mkdir()
        self.env = dict(os.environ, PRE_COMMIT_HOME=str(Path(temp.name) / "hooks"))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test Author")
        self.git("config", "user.email", "author@example.invalid")
        self.git("config", "core.quotePath", "true")
        self.write("README.md", "Test project\n")
        self.commit("base")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "commit.gpgSign=false", "-c", f"core.hooksPath={os.devnull}", *args],
            cwd=self.repo,
            text=True,
            env=self.env,
        ).strip()

    def write(self, name, content):
        file = self.repo / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8", newline="\n")

    def commit(self, name):
        self.git("add", "-A")
        self.git("commit", "-q", "-s", "-m", name)
        self.git("tag", name)

    def gate(self, *args, code=0, action="check"):
        proc = subprocess.run(
            [sys.executable, "-B", str(GATE), action, "--repo", str(self.repo), "--format", "json", *args],
            check=False,
            capture_output=True,
            text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return json.loads(proc.stdout) if proc.stdout else proc.stderr

    def test_discovery_reads_metadata_without_enforcing_profile(self):
        self.write("AGENTS.override.md", "Local instructions\n")
        self.write("agent.md", "Additional rules\n")
        self.write("edge/Cargo.toml", "[workspace]\n")
        self.write("tools/check_feature_bank.py", "raise RuntimeError\n")
        self.write("edge/AGENTS.md", "Nested policy\n")
        self.write(
            ".agents/skills/example/SKILL.md",
            "---\nname: example # local\ndescription: >-\n  check\n  inputs\n---\n# Example\n",
        )
        result = self.gate(action="discover")
        self.assertEqual(result["profile"], "omni-windows")
        self.assertTrue({"AGENTS.override.md", "agent.md", "edge/AGENTS.md"} <= set(result["entrypoints"]))
        self.assertEqual(result["skills"][0]["name"], "example")
        self.assertEqual(result["skills"][0]["description"], "check inputs")
        self.assertNotIn(str(self.repo), json.dumps(result))
        self.assertNotIn("hard_constraints", result)
        self.assertEqual(self.gate("--head", "base", action="discover")["profile"], "generic")

    def test_candidate_requires_trusted_execution(self):
        self.write("tools/check_model.py", "raise SystemExit(1)\n")
        result = self.gate("--base", "base", code=2)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIn("SKIPPED", {c["status"] for c in result["results"]})
        result = self.gate("--base", "base", "--run", code=1)
        self.assertEqual(result["status"], "FAIL")

    def test_explicit_head_uses_its_files_and_its_own_checker(self):
        self.write(
            "tools/check_model.py",
            "from pathlib import Path\nassert Path('model.txt').read_text() == 'ok'\n",
        )
        self.write("model.txt", "bad")
        self.commit("first")
        self.write("model.txt", "ok")
        self.commit("second")
        self.write("tools/check_model.py", "raise SystemExit(0)\n")
        (self.repo / "model.txt").unlink()
        failed = self.gate("--base", "base", "--head", "first", "--run", code=1)
        self.assertIn("model.txt", failed["files"])
        self.assertEqual(failed["results"][-1]["check"], "tools/check_model.py")
        self.assertIn("AssertionError", failed["results"][-1]["detail"])
        self.assertEqual(self.gate("--base", "base", "--head", "second", "--run")["status"], "PASS")
        self.assertFalse((self.repo / "model.txt").exists())

    def test_ordered_branches_have_independent_results(self):
        self.write("tools/check_policy.py", "raise SystemExit('first fails')\n")
        self.commit("first")
        self.write("tools/check_policy.py", "raise SystemExit(0)\n")
        self.commit("second")
        result = self.gate("--base", "base", "--branches", "first", "second", "--dco", "--run", code=1)
        first, second = result["branches"]
        self.assertEqual(first["results"][-1]["status"], "FAIL")
        self.assertEqual(second["results"][-1]["status"], "PASS")
        self.assertEqual(first["head"], second["base"])
        for branch in result["branches"]:
            self.assertIn("dco", {c["check"] for c in branch["results"]})

    def test_invalid_refs_fail_before_execution(self):
        for args in (
            ("--branches", "missing"),
            ("--head", "missing"),
            ("--base", "missing"),
            ("--base", "base", "--branches", "main", "missing"),
        ):
            with self.subTest(args=args):
                self.assertIn("ERROR", self.gate(*args, code=1))

    def test_paths_and_uncommitted_inputs(self):
        name = "模型 file.rs"
        self.write(name, "broken")
        self.git("add", name)
        self.write(
            "tools/check_headers.py",
            f"from pathlib import Path\nassert Path({name!r}).read_bytes() == b'fixed'\n",
        )
        result = self.gate("--run", code=1)
        self.assertEqual(set(result["files"]), {name, "tools/check_headers.py"})
        self.write(name, "fixed")
        self.assertEqual(self.gate("--run")["status"], "PASS")
        self.assertEqual(self.git("show", f":{name}"), "broken")

    def test_formatter_changes_do_not_escape(self):
        self.write(
            "tools/check_autoformat.py",
            "from pathlib import Path\nPath('README.md').write_text('changed')\n",
        )
        self.commit("format")
        for args in ((), ("--head", "format")):
            result = self.gate("--run", *args, code=1)
            self.assertEqual(result["results"][-1]["check"], "snapshot")
            self.assertEqual((self.repo / "README.md").read_text(), "Test project\n")

    def test_native_pre_commit_respects_custom_name_and_filters(self):
        hook = {
            "id": "check-buildkite",
            "name": "pipeline",
            "entry": f'"{sys.executable}" check_pipeline.py',
            "language": "system",
            "files": r"^\.buildkite/.*\.ya?ml$",
        }
        self.write(
            ".pre-commit-config.yaml", yaml.safe_dump({"repos": [{"repo": "local", "hooks": [hook]}]})
        )
        self.write("check_pipeline.py", "raise SystemExit('expected pipeline failure')\n")
        self.commit("hooks")
        self.assertEqual(self.gate("--head", "hooks", action="discover")["hooks"], ["check-buildkite"])
        self.assertEqual(self.gate("--base", "base", "--head", "hooks", "--run")["status"], "PASS")
        self.write(".buildkite/test.yml", "steps: []\n")
        self.commit("bad")
        result = self.gate("--base", "hooks", "--head", "bad", "--run", code=1)
        self.assertIn("expected pipeline failure", result["results"][-1]["detail"])

    def test_external_link_is_rejected_before_launch(self):
        (self.repo / "link").symlink_to(self.repo / "README.md")
        self.write("tools/check_data.py", "raise SystemExit('must not run')\n")
        self.commit("link-change")
        for args in ((), ("--head", "link-change")):
            self.assertIn("Link leaves the temporary copy", self.gate("--run", *args, code=1))

    def test_untracked_whitespace_is_checked(self):
        self.write("untracked.md", "trailing space \n")
        result = self.gate(code=1)
        self.assertIn("untracked-diff", {c["check"] for c in result["results"]})

    def test_deletion_still_runs_always_run_hooks(self):
        hook = {
            "id": "site-policy",
            "name": "example",
            "entry": f'"{sys.executable}" policy.py',
            "language": "system",
            "always_run": True,
            "pass_filenames": False,
        }
        self.write(
            ".pre-commit-config.yaml", yaml.safe_dump({"repos": [{"repo": "local", "hooks": [hook]}]})
        )
        self.write("policy.py", "raise SystemExit('policy ran')\n")
        self.commit("policy")
        (self.repo / "README.md").unlink()
        self.commit("deletion")
        result = self.gate("--base", "policy", "--head", "deletion", "--run", code=1)
        self.assertEqual(result["deleted"], ["README.md"])
        self.assertIn("policy ran", result["results"][-1]["detail"])

    def test_pre_commit_skip_is_not_a_full_pass(self):
        hook = {
            "id": "site-policy",
            "name": "policy",
            "entry": f'"{sys.executable}" policy.py',
            "language": "system",
            "pass_filenames": False,
        }
        self.write(
            ".pre-commit-config.yaml", yaml.safe_dump({"repos": [{"repo": "local", "hooks": [hook]}]})
        )
        self.write("policy.py", "raise SystemExit('unexpected execution')\n")
        self.env["SKIP"] = "site-policy"
        result = self.gate("--base", "base", "--run", code=2)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIn("SKIPPED", {r["status"] for r in result["results"]})

    def test_non_python_hooks_do_not_hide_ruff(self):
        self.write(
            ".pre-commit-config.yaml",
            yaml.safe_dump({"repos": [{"repo": "local", "hooks": [{"id": "yaml"}]}]}),
        )
        self.write("pyproject.toml", "[tool.ruff]\nline-length = 88\n")
        checks = self.gate(action="discover")["gates"]
        self.assertTrue({"pre-commit", "ruff-check", "ruff-format"} <= set(checks))

    def test_targeted_checks_are_not_labeled_full_coverage(self):
        self.write("tools/check_a.py", "raise SystemExit(0)\n")
        self.write("tools/check_b.py", "raise SystemExit(1)\n")
        self.assertEqual(self.gate("--run", "--only", "tools/check_a.py")["status"], "PARTIAL")
        self.assertIn("Unknown check", self.gate("--only", "missing", code=1))


if __name__ == "__main__":
    unittest.main()
