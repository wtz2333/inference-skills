# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML>=6,<7", "tomli>=2; python_version < '3.11'"]
# ///

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

# Profiles only locate documentation. They never grant permission or select checks.
GUIDES = {
    "vllm-omni": ("vllm_omni/", "tools/pre_commit/"),
    "omni-windows": ("edge/Cargo.toml", "tools/check_feature_bank.py"),
}
RULES = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "agent.md", ".cursorrules"}
ENTRYPOINTS = {
    "CONTRIBUTING.md",
    "LANGUAGE.md",
    "README.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "docs/design/index.md",
    "docs/contributing/ci/lessons.md",
    "doc/architecture.md",
    "doc/configuration.md",
    "doc/feature-bank/index.md",
    "docs/design/implementation-boundaries.md",
    ".pre-commit-config.yaml",
    "pyproject.toml",
    "Cargo.toml",
}
SKILL_PATH = re.compile(
    r"(?:(?:\.agents?|\.claude|\.codex)/skills/[^/]+|skills/(?:[^/]+/)?[^/]+)/SKILL\.md$"
)
PRE_COMMIT = ".pre-commit-config.yaml"


def git(repo: Path, *args: str) -> bytes:
    cmd = ["git", "--no-optional-locks", *args]
    p = subprocess.run(cmd, cwd=repo, capture_output=True, check=False)
    if p.returncode:
        raise ValueError(p.stderr.decode(errors="replace").strip() or f"Git command failed: {args[0]}")
    return p.stdout


def resolve(repo: Path, ref: str) -> str:
    return git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()


def paths(repo: Path, *args: str) -> set[str]:
    return {os.fsdecode(name) for name in git(repo, *args).split(b"\0") if name}


def relative_files(repo: Path) -> set[str]:
    return paths(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard")


@dataclass
class Snapshot:
    repo: Path
    sha: str | None
    files: set[str]

    def read(self, path: str) -> str:
        if self.sha:
            return git(self.repo, "cat-file", "blob", f"{self.sha}:{path}").decode("utf-8-sig")
        if not (self.repo / path).resolve().is_relative_to(self.repo):
            raise ValueError(f"Configuration points outside the repository: {path}")
        return (self.repo / path).read_text(encoding="utf-8-sig")


def snapshot(repo: Path, sha: str | None = None) -> Snapshot:
    if sha:
        files = paths(repo, "ls-tree", "-r", "-z", "--name-only", sha)
    elif (repo / ".git").exists():
        files = {p for p in relative_files(repo) if (repo / p).is_file()}
    else:
        files = {
            p.relative_to(repo).as_posix()
            for p in repo.rglob("*")
            if p.is_file() and not {".git", ".scratch", ".venv", "node_modules"}.intersection(p.parts)
        }
    return Snapshot(repo, sha, files)


def detect_profile(files: set[str]) -> str:
    for profile, markers in GUIDES.items():
        if all(any(p.startswith(m) for p in files) if m.endswith("/") else m in files for m in markers):
            return profile
    return "generic"


def discover_skills(view: Snapshot) -> list[dict[str, str]]:
    skills = []
    for path in sorted(view.files):
        if not SKILL_PATH.fullmatch(path):
            continue
        # The metadata is the first YAML document. Leave the Markdown body unread by YAML.
        try:
            meta = next(yaml.safe_load_all(view.read(path)), None)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML in {path}: {exc}") from exc
        if not isinstance(meta, dict) or any(
            not isinstance(meta.get(k), str) or not meta[k].strip() for k in ("name", "description")
        ):
            raise ValueError(f"Missing skill name or description in {path}")
        skills.append({"name": meta["name"], "description": meta["description"], "path": path})
    return skills


def hook_ids(view: Snapshot) -> list[str]:
    if PRE_COMMIT not in view.files:
        return []
    config = yaml.safe_load(view.read(PRE_COMMIT))
    if not (isinstance(config, dict) and isinstance(config.get("repos"), list) and config["repos"]):
        raise ValueError(f"Invalid {PRE_COMMIT}: expected a repos list")
    try:
        ids = [hook["id"] for group in config["repos"] for hook in group["hooks"]]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid hooks in {PRE_COMMIT}") from exc
    if not ids or not all(isinstance(h, str) and h for h in ids):
        raise ValueError(f"No valid hook IDs in {PRE_COMMIT}")
    return ids


@dataclass
class Check:
    name: str
    source: str
    command: list[str]
    cwd: str = "."


def plan(view: Snapshot, hooks: list[str]) -> list[Check]:
    files = view.files
    commands = []
    if hooks:
        # Delegate file filters, exclusions, stages and dependencies to pre-commit.
        commands.append(Check("pre-commit", PRE_COMMIT, ["pre-commit", "run", "--files"]))
    config = next((p for p in ("ruff.toml", ".ruff.toml") if p in files), None)
    if (
        not config
        and "pyproject.toml" in files
        and "ruff" in tomllib.loads(view.read("pyproject.toml")).get("tool", {})
    ):
        config = "pyproject.toml"
    if config and not {"ruff", "ruff-check"}.intersection(hooks):
        commands.append(Check("ruff-check", config, ["ruff", "check", "--"]))
    if config and "ruff-format" not in hooks:
        commands.append(Check("ruff-format", config, ["ruff", "format", "--check", "--"]))

    for file in sorted(files):
        if re.fullmatch(r"tools/check_[^/]+\.py", file):
            # Let uv resolve a standalone script's declared dependencies.
            launcher = (
                ["uv", "run", "--no-project", "--script"]
                if "# /// script" in view.read(file).splitlines()
                else [sys.executable, "-B"]
            )
            commands.append(Check(file, file, [*launcher, file]))
        if file == "Cargo.toml" or (
            re.fullmatch(r"[^/]+/Cargo\.toml", file) and "workspace" in tomllib.loads(view.read(file))
        ):
            cwd = str(PurePosixPath(file).parent)
            for sub, flags in (
                ("fmt", ["--all", "--", "--check"]),
                ("clippy", ["--workspace", "--all-targets", "--", "-D", "warnings"]),
                ("test", ["--workspace"]),
            ):
                commands.append(Check(f"cargo-{sub}:{cwd}", file, ["cargo", sub, *flags], cwd))
    if any(p.startswith("tests/structure/test") and p.endswith(".py") for p in files):
        commands.append(
            Check(
                "tests-structure",
                "tests/structure",
                [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests/structure"],
            )
        )
    return commands


def discover(view: Snapshot) -> dict:
    profile = detect_profile(view.files)
    hooks = hook_ids(view)
    entries = sorted(
        p
        for p in view.files
        if p in ENTRYPOINTS
        or PurePosixPath(p).name in RULES
        or p.startswith((".cursor/rules/", ".github/workflows/"))
    )
    return {
        "profile": profile,
        "adapter": f"references/repos/{profile}.md" if profile in GUIDES else "",
        "entrypoints": entries,
        "skills": discover_skills(view),
        "hooks": hooks,
        "gates": ["git diff --check", *(c.name for c in plan(view, hooks))],
    }


def describe(info: dict) -> str:
    lines = [f"Profile: {info['profile']}", f"Optional guide: {info['adapter'] or 'none'}"]
    for title, key in (
        ("Sources to read", "entrypoints"),
        ("Configured hooks", "hooks"),
        ("Candidate checks", "gates"),
    ):
        lines.append(f"\n## {title}")
        lines.extend(f"- {name}" for name in info[key])
    lines.append("\n## Skills")
    lines.extend(f"- {s['name']} ({s['path']})" for s in info["skills"])
    return "\n".join(lines)


def result(name: str, status: str, detail: str) -> dict:
    return {"check": name, "status": status, "detail": detail}


def run_check(repo: Path, check: Check, env=None) -> dict:
    try:
        p = subprocess.run(
            check.command,
            cwd=repo / check.cwd,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except FileNotFoundError as exc:
        return result(check.name, "MISSING_TOOL", str(exc))
    if p.returncode:
        diagnostic = (p.stdout + "\n" + p.stderr).strip()
        status = (
            "MISSING_TOOL"
            if "ModuleNotFoundError:" in diagnostic or "No module named " in diagnostic
            else "FAIL"
        )
        return result(check.name, status, diagnostic[-1600:] or f"exit {p.returncode}")
    return result(check.name, "PASS", check.source)


def diff_checks(repo: Path, start: str, end: str, local: bool) -> list[dict]:
    ranges = [[start, end]]
    if local:
        ranges.extend([[], ["--cached"]])
    results = [
        run_check(
            repo,
            Check(
                "git-diff-check",
                " ".join(refs) or "worktree",
                ["git", "diff", "--no-ext-diff", "--no-textconv", "--check", *refs, "--"],
            ),
        )
        for refs in ranges
    ]
    if local:
        for name in sorted(paths(repo, "ls-files", "-z", "--others", "--exclude-standard")):
            # --no-index also returns 1 for a clean file that differs from the empty file.
            p = subprocess.run(
                ["git", "diff", "--no-index", "--check", "--", os.devnull, name],
                cwd=repo,
                capture_output=True,
                check=False,
            )
            if p.returncode not in (0, 1) or p.stdout or p.stderr:
                detail = (p.stdout + p.stderr).decode(errors="replace").strip()
                results.append(result("untracked-diff", "FAIL", detail or name))
    return results


def dco_check(repo: Path, start: str | None, end: str) -> dict:
    span = f"{start}..{end}" if start else end
    log = git(
        repo, "log", "--format=%H%x09%(trailers:key=Signed-off-by,valueonly,unfold,separator=%x20)", span
    )
    missing = [
        line[:10]
        for line in log.decode(errors="replace").splitlines()
        if not re.search(r"\t.+<[^<>]+>", line)
    ]
    if missing:
        return result("dco", "FAIL", "Missing Signed-off-by on " + ", ".join(missing))
    return result("dco", "PASS", span)


def local_changes(repo: Path) -> set[str]:
    return (
        paths(repo, "diff", "--no-renames", "--name-only", "-z", "HEAD", "--")
        | paths(repo, "diff", "--cached", "--no-renames", "--name-only", "-z", "--")
        | paths(repo, "ls-files", "-z", "--others", "--exclude-standard")
    )


@contextmanager
def isolated_copy(view: Snapshot, sha: str):
    # Only --run reaches here. Give formatters a disposable copy and an independent index.
    repo = view.repo
    with tempfile.TemporaryDirectory(prefix="inference-check-") as directory:
        dest = Path(directory) / "source"
        git(repo, "clone", "--quiet", "--no-checkout", "--shared", "--", str(repo), str(dest))
        git(dest, "update-ref", "--no-deref", "HEAD", sha)
        git(dest, "read-tree", sha)
        if view.sha is None:
            for name in view.files:
                src = repo / name
                target = dest / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target, follow_symlinks=False)
            git(dest, "add", "-A")
        else:
            git(dest, "checkout-index", "--all")
        for name in view.files:
            target = dest / name
            if target.is_symlink() and not target.resolve().is_relative_to(dest):
                raise ValueError(f"Link leaves the temporary copy: {name}")
        yield dest, git(dest, "write-tree").decode().strip()


def check_commands(args, view, sha, files, hooks, results):
    commands = plan(view, hooks)
    if args.pytest_args:
        commands.append(
            Check(
                "pytest-non-npu",
                "explicit --pytest-args",
                [sys.executable, "-B", "-m", "pytest", *shlex.split(args.pytest_args)],
            )
        )
    selected = []
    if args.only:
        unknown = set(args.only) - {c.name for c in commands}
        if unknown:
            raise ValueError(f"Unknown check(s) at {sha}: {sorted(unknown)}")
    for check in commands:
        if check.name == "pre-commit" or check.name.startswith("ruff-"):
            targets = [f for f in files if check.name == "pre-commit" or f.endswith((".py", ".pyi"))]
            if not targets and check.name != "pre-commit":
                results.append(result(check.name, "NOT_APPLICABLE", "No matching files"))
                continue
            check.command.extend("./" + f if f.startswith("-") else f for f in targets)
        if args.only and check.name not in args.only:
            results.append(result(check.name, "OUT_OF_SCOPE", "--only"))
        elif args.skip_cargo and check.name.startswith("cargo-"):
            results.append(result(check.name, "SKIPPED", "--skip-cargo"))
        elif not args.run:
            results.append(result(check.name, "SKIPPED", "Needs --run in a trusted environment"))
        else:
            selected.append(check)
    if not selected:
        return
    with isolated_copy(view, sha) as (dest, tree):
        for check in selected:
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            if check.name == "pytest-non-npu":
                env["TORCH_DEVICE_BACKEND_AUTOLOAD"] = "0"
            outcome = run_check(dest, check, env)
            # Respect opt-outs, including hook aliases, without claiming complete coverage.
            if check.name == "pre-commit" and env.get("SKIP", "").strip() and outcome["status"] == "PASS":
                outcome = result(check.name, "SKIPPED", "SKIP is set. Full hook coverage is unverified.")
            results.append(outcome)
            if git(dest, "diff", "--name-only", "-z", tree, "--"):
                results.append(result("snapshot", "FAIL", f"{check.name} changed files in the copy"))
                break


def check_one(repo: Path, args, base: str | None, ref: str, sha: str, local: bool) -> dict:
    dirty = local_changes(repo) if local else set()
    if base:
        start = git(repo, "merge-base", base, sha).decode().strip()
    elif dirty:
        start = sha
    else:
        parents = git(repo, "rev-list", "--parents", "-n", "1", sha).decode().split()
        start = parents[1] if len(parents) > 1 else None
    # Use Git's empty tree for a root commit, including SHA-256 repositories.
    tree = start or git(repo, "hash-object", "-t", "tree", os.devnull).decode().strip()
    changed = paths(repo, "diff", "--name-only", "--no-renames", "-z", tree, sha, "--") | dirty
    view = snapshot(repo, None if local else sha)
    files = sorted(changed & view.files)
    hooks = hook_ids(view)
    results = diff_checks(repo, tree, sha, local)
    if args.dco or any(h in ("signoff-commit", "dco") for h in hooks):
        if args.no_dco:
            results.append(result("dco", "SKIPPED", "--no-dco"))
        else:
            results.append(dco_check(repo, start, sha))
    check_commands(args, view, sha, files, hooks, results)
    return {
        "profile": detect_profile(view.files) if args.profile == "auto" else args.profile,
        "base": start,
        "ref": ref,
        "head": sha,
        "worktree": local,
        "files": files,
        "deleted": sorted(changed - view.files),
        "results": results,
    }


def check_series(repo: Path, args) -> list[dict]:
    if args.branches and not args.base:
        raise ValueError("--branches requires --base")
    refs = args.branches or [args.head or "HEAD"]
    start = resolve(repo, args.base) if args.base else None
    targets = [(ref, resolve(repo, ref)) for ref in refs]
    reports = []
    for ref, sha in targets:
        reports.append(check_one(repo, args, start, ref, sha, not args.branches and args.head is None))
        start = sha
    return reports


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Locate project guidance and check versioned changes.")
    sub = parser.add_subparsers(dest="command", required=True)
    discovery = sub.add_parser(
        "discover", help="List sources, skills and check candidates without executing them."
    )
    check = sub.add_parser("check", help="Check Git changes and report unexecuted project checks.")
    for item, default in ((discovery, "markdown"), (check, "text")):
        item.add_argument("--repo", type=Path, default=Path.cwd())
        item.add_argument("--format", choices=(default, "json"), default=default)
    discovery.add_argument("--head", help="Inspect a specific Git revision.")
    check.add_argument("--base")
    scope = check.add_mutually_exclusive_group()
    scope.add_argument("--head", help="Committed snapshot only. Omit to include local changes.")
    scope.add_argument("--branches", nargs="+", help="Ordered series starting at --base.")
    check.add_argument(
        "--profile",
        choices=["auto", *GUIDES, "generic"],
        default="auto",
        help="Override the advisory profile only.",
    )
    check.add_argument(
        "--run", action="store_true", help="Run candidate commands in a temporary copy of trusted code."
    )
    check.add_argument(
        "--only", action="append", help="Limit project checks to this discovered name. Repeatable."
    )
    check.add_argument("--pytest-args", help="Run pytest with device backend autoload disabled.")
    check.add_argument("--skip-cargo", action="store_true")
    signoff = check.add_mutually_exclusive_group()
    signoff.add_argument("--dco", action="store_true")
    signoff.add_argument("--no-dco", action="store_true")
    check.add_argument(
        "--allow-missing-tools",
        action="store_true",
        help="Only for exploratory runs. Missing tools still mean incomplete coverage.",
    )
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    try:
        if any(os.environ.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")):
            raise ValueError("Run outside Git hooks with no Git workspace overrides")
        if not repo.is_dir():
            raise ValueError("Repository directory does not exist")
        if args.command == "discover":
            info = discover(snapshot(repo, resolve(repo, args.head) if args.head else None))
            print(
                json.dumps(info, ensure_ascii=False, indent=2) if args.format == "json" else describe(info)
            )
            return 0
        if git(repo, "rev-parse", "--show-prefix").strip():
            raise ValueError("Specify the Git repository root")
        reports = check_series(repo, args)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    rows = [row for report in reports for row in report["results"]]
    statuses = {row["status"] for row in rows}
    incomplete = bool(statuses & {"MISSING_TOOL", "SKIPPED"})
    summary = "FAIL" if "FAIL" in statuses else "INCOMPLETE" if incomplete else "PASS"
    if summary == "PASS" and "OUT_OF_SCOPE" in statuses:
        summary = "PARTIAL"
    if args.format == "json":
        data = {"branches": reports, "results": rows} if args.branches else reports[0]
        print(json.dumps({**data, "status": summary}, ensure_ascii=False, indent=2))
    else:
        for report in reports:
            print(f"{report['ref']} {report['head']} ({report['profile']})")
            for row in report["results"]:
                print(f"  {row['status']} {row['check']} {row['detail']}")
        print(summary)
    if "FAIL" in statuses:
        return 1
    if "SKIPPED" in statuses or ("MISSING_TOOL" in statuses and not args.allow_missing_tools):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
