import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ENTRYPOINT_CANDIDATES = [
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "LANGUAGE.md",
    "README.md",
    "docs/design/index.md",
    "docs/contributing/ci/lessons.md",
    "doc/architecture.md",
    "doc/configuration.md",
    "doc/feature-bank/index.md",
    "docs/design/implementation-boundaries.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
]

SKILL_ROOTS = [
    ".agents/skills",
    ".agent/skills",
    ".claude/skills",
]

ADAPTER_RELPATHS = {
    "vllm-omni": "references/repos/vllm-omni.md",
    "omni-windows": "references/repos/omni-windows.md",
}

PROFILE_HARD_CONSTRAINTS = {
    "vllm-omni": [
        "Worktree root: D:\\worktree\\vllm-omni\\<task> (Windows) or /data/wtz2333/worktree/vllm-omni/<task> (Linux).",
        "Human Contributor Intent Gate required in PR template (4 questions).",
        "AI-assisted changes require independent review-pr score >= 80/100 and zero blockers before submission.",
        "All commits require Signed-off-by (DCO); PR title must use an allowed prefix; max 5 open PRs without write access.",
        "SPDX header required: Copyright contributors to the vLLM-Omni project.",
        "Run full applicable tools/pre_commit/*.py checks and non-NPU isolation tests; never substitute hardware chips.",
        "Verify GitHub CI green and sync all linked PR descriptions/SHAs after every push.",
    ],
    "omni-windows": [
        "Local Windows checkout is Git sync only; perform development, builds, tests, and benchmarks on Dell over SSH.",
        "Do NOT create new checkouts, worktrees, or Cargo target roots.",
        "Do NOT run, enable, trigger, or rerun GitHub CI.",
        "Do NOT create RAM disks, tmpfs volumes, SSD weight caches, or persisted JIT caches.",
        "SPDX header required: Copyright contributors to the vLLM project, followed by from __future__ import annotations; LF line endings.",
        "Keep descriptor.json, catalog.json, deploy/windows/edge-support.json, and Feature Bank entries in sync.",
    ],
    "generic": [
        "Obey the target repository's AGENTS.md, CONTRIBUTING.md, and explicit hard bans over generic defaults.",
    ],
}

VLLM_OMNI_SPDX_STYLES = {
    ".py": ("#", True),
    ".pyi": ("#", False),
    ".sh": ("#", True),
    ".rs": ("//", False),
    ".proto": ("//", False),
}

VLLM_OMNI_SPDX_EXCLUDES = (
    "vllm_omni/diffusion/models/sam3d_body/sam_licensed/",
)

LF_CHECK_SUFFIXES = {".py", ".pyi", ".rs", ".md", ".json", ".toml", ".yaml", ".yml"}

PRE_COMMIT_SCRIPTS = [
    ("check_source_provenance.py", lambda p: p.startswith("vllm_omni/") and p.endswith(".py")),
    ("check_forbidden_imports.py", lambda p: p.endswith(".py")),
    ("check_forbidden_api.py", lambda p: p.endswith(".py")),
    ("check_code_style.py", lambda p: p.endswith(".py")),
    ("check_marks.py", lambda p: p.startswith("tests/") and p.endswith(".py")),
    ("check_test.py", lambda p: p.startswith("tests/") and p.endswith(".py")),
    (
        "check_removed_config.py",
        lambda p: bool(
            re.match(r"^((docs|examples|recipes)/.*\.(md|sh|bash)|vllm_omni/deploy/.*\.ya?ml)$", p)
        ),
    ),
    ("check_yaml.py", lambda p: p.endswith((".yaml", ".yml")) and "chart-helm/templates/" not in p),
    (
        "check_tts_adapter.py",
        lambda p: p in {
            "vllm_omni/entrypoints/openai/serving_speech.py",
            "tools/pre_commit/check_tts_adapter.py",
        },
    ),
]

RUFF_BUGBEAR_PREFIXES = (
    "tools/pre_commit/",
    ".buildkite/common/scripts/",
    "vllm_omni/platforms/",
)


def run_cmd(
    args: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def detect_profile(repo: Path) -> str:
    if (repo / "vllm_omni").is_dir() and (repo / "tools" / "pre_commit").is_dir():
        return "vllm-omni"
    if (repo / "edge" / "Cargo.toml").is_file() and (repo / "tools" / "check_feature_bank.py").is_file():
        return "omni-windows"
    return "generic"


def parse_frontmatter(text: str) -> tuple[str, str]:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return "", ""
    end = normalized.find("\n---", 4)
    if end == -1:
        return "", ""
    block = normalized[4:end]
    lines = block.splitlines()
    name = ""
    description = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            i += 1
            continue
        key, val = match.group(1), match.group(2).strip()
        if val in {">", ">-", "|", "|-"}:
            parts: list[str] = []
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if nxt.startswith((" ", "\t")):
                    parts.append(nxt.strip())
                    i += 1
                elif not nxt.strip():
                    parts.append("")
                    i += 1
                else:
                    break
            joined = " ".join(p for p in parts if p).strip()
            if key == "name":
                name = joined
            elif key == "description":
                description = joined
            continue
        unquoted = val.strip("\"'")
        if key == "name":
            name = unquoted
        elif key == "description":
            description = unquoted
        i += 1
    return name, description


def classify_skill_phase(name: str, description: str) -> str:
    lower_name = name.lower()
    if lower_name.startswith(("add-", "production-add-")):
        return "design/domain"
    haystack = f"{name} {description}".lower()
    if any(k in haystack for k in ("precheck", "review-pr", "simplif", "code review", "pr review", "deslop")):
        return "review/precheck"
    if any(k in haystack for k in ("pytest", "-test", "accuracy-test", "perf-test", "verify", "acceptance", "benchmark")):
        return "test/verify"
    if any(k in haystack for k in ("feature-bank", "quantization", "upgrade", "recipe", "perf-opt", "perf-ceiling", "architecture")):
        return "design/domain"
    return "other"


def discover_skills(repo: Path) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for rel_root in SKILL_ROOTS:
        root = repo / rel_root
        if not root.is_dir():
            continue
        for skill_md in sorted(root.glob("*/SKILL.md")):
            text = skill_md.read_text(encoding="utf-8", errors="replace")
            name, desc = parse_frontmatter(text)
            skill_name = name or skill_md.parent.name
            if skill_name in seen:
                continue
            seen.add(skill_name)
            rel_path = skill_md.relative_to(repo).as_posix()
            phase = classify_skill_phase(skill_name, desc)
            found.append(
                {
                    "name": skill_name,
                    "phase": phase,
                    "path": rel_path,
                    "description": desc,
                }
            )
    return found


def detect_gates(repo: Path, profile: str) -> list[str]:
    gates: list[str] = []
    if profile == "vllm-omni":
        gates.append("git diff --check")
        gates.append("DCO Signed-off-by trailer check on new commits")
        gates.append("Read-only SPDX header check (Copyright contributors to the vLLM-Omni project)")
        if (repo / "tools" / "pre_commit").is_dir():
            scripts = [s for s, _ in PRE_COMMIT_SCRIPTS if (repo / "tools" / "pre_commit" / s).is_file()]
            gates.append("tools/pre_commit scripts: " + ", ".join(scripts))
        gates.append("ruff check / ruff check --select B006,B023 / ruff format --check")
        gates.append("Non-NPU isolation pytest (TORCH_DEVICE_BACKEND_AUTOLOAD=0)")
    elif profile == "omni-windows":
        gates.append("git diff --check")
        gates.append("LF line-ending check on changed source/config/doc files")
        if (repo / "tests" / "structure").is_dir():
            gates.append("python -B -m unittest discover -s tests/structure")
        if (repo / "tools" / "check_feature_bank.py").is_file():
            gates.append("python -B tools/check_feature_bank.py")
        if (repo / "edge" / "Cargo.toml").is_file():
            gates.append("cd edge && cargo fmt --all -- --check && cargo clippy --workspace --all-targets -- -D warnings && cargo test --workspace")
    else:
        gates.append("git diff --check")
        if (repo / ".pre-commit-config.yaml").is_file():
            gates.append(".pre-commit-config.yaml detected")
        if (repo / "pyproject.toml").is_file():
            gates.append("ruff check / ruff format --check (if installed)")
        if (repo / "Cargo.toml").is_file() or (repo / "edge" / "Cargo.toml").is_file():
            gates.append("cargo check / cargo test (if installed)")
        for script in sorted(repo.glob("tools/check_*.py")):
            gates.append(f"python {script.relative_to(repo).as_posix()}")
    return gates


def build_discovery(repo: Path) -> dict[str, object]:
    profile = detect_profile(repo)
    entrypoints = [p for p in ENTRYPOINT_CANDIDATES if (repo / p).is_file()]
    skills = discover_skills(repo)
    gates = detect_gates(repo, profile)
    adapter = ADAPTER_RELPATHS.get(profile, "")
    constraints = PROFILE_HARD_CONSTRAINTS.get(profile, PROFILE_HARD_CONSTRAINTS["generic"])
    return {
        "repo": str(repo),
        "profile": profile,
        "adapter": adapter,
        "entrypoints": entrypoints,
        "hard_constraints": constraints,
        "gates": gates,
        "skills": skills,
    }


def render_discovery_markdown(info: dict[str, object]) -> str:
    lines: list[str] = []
    lines.append(f"# Repo Discovery: `{info['repo']}`")
    lines.append("")
    lines.append(f"- **Profile**: `{info['profile']}`")
    if info["adapter"]:
        lines.append(f"- **Adapter**: `{info['adapter']}`")
    lines.append("")
    lines.append("## Entrypoint Docs")
    entrypoints = info["entrypoints"]
    if entrypoints:
        for item in entrypoints:
            lines.append(f"- `{item}`")
    else:
        lines.append("- (none detected)")
    lines.append("")
    lines.append("## Hard Constraints")
    for item in info["hard_constraints"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## Detected Gates")
    for item in info["gates"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## Discovered Repo Skills")
    skills = info["skills"]
    if skills:
        lines.append("| Phase | Skill | Path |")
        lines.append("| --- | --- | --- |")
        for s in skills:
            lines.append(f"| `{s['phase']}` | `{s['name']}` | `{s['path']}` |")
    else:
        lines.append("- (none detected)")
    return "\n".join(lines)


def git_changed_files(repo: Path, base: str | None, head: str) -> list[str]:
    files: set[str] = set()
    if base:
        proc = run_cmd(["git", "diff", "--name-only", f"{base}...{head}"], repo)
        if proc.returncode == 0:
            files.update(line.strip() for line in proc.stdout.splitlines() if line.strip())
    if not base or head == "HEAD":
        for cmd in (
            ["git", "diff", "--name-only"],
            ["git", "diff", "--cached", "--name-only"],
            ["git", "ls-files", "--others", "--exclude-standard"],
        ):
            proc = run_cmd(cmd, repo)
            if proc.returncode == 0:
                files.update(line.strip() for line in proc.stdout.splitlines() if line.strip())
    if not base and not files:
        proc = run_cmd(["git", "diff", "--name-only", "HEAD~1..HEAD"], repo)
        if proc.returncode == 0:
            files.update(line.strip() for line in proc.stdout.splitlines() if line.strip())
    return sorted(f.replace("\\", "/") for f in files if (repo / f).is_file())


def add_result(results: list[dict[str, str]], name: str, status: str, detail: str) -> None:
    results.append({"check": name, "status": status, "detail": detail.strip()})


def check_dco_range(repo: Path, base: str, head: str) -> tuple[str, str]:
    proc = run_cmd(["git", "log", "--format=%H%x00%B%x1e", f"{base}..{head}"], repo)
    if proc.returncode != 0:
        return "FAIL", proc.stderr or proc.stdout or "git log failed"
    missing: list[str] = []
    count = 0
    for rec in proc.stdout.split("\x1e"):
        rec = rec.strip()
        if not rec:
            continue
        sha, _, body = rec.partition("\x00")
        count += 1
        if not re.search(r"^Signed-off-by:\s+.+<.+>$", body, re.MULTILINE):
            missing.append(sha[:9])
    if missing:
        return "FAIL", f"Missing Signed-off-by on: {', '.join(missing)}"
    return "PASS", f"{count} commit(s) checked"


def check_diff_ws(repo: Path, base: str | None, head: str) -> tuple[str, str]:
    errors: list[str] = []
    if base:
        proc = run_cmd(["git", "diff", "--check", f"{base}...{head}"], repo)
        if proc.returncode != 0:
            errors.append((proc.stdout + proc.stderr).strip())
    if not base or head == "HEAD":
        for cmd in (["git", "diff", "--check"], ["git", "diff", "--cached", "--check"]):
            proc = run_cmd(cmd, repo)
            if proc.returncode != 0:
                errors.append((proc.stdout + proc.stderr).strip())
    if errors:
        return "FAIL", "\n".join(e for e in errors if e)[:600]
    return "PASS", "clean"


def check_spdx_readonly(repo: Path, files: list[str]) -> tuple[str, str]:
    bad: list[str] = []
    checked = 0
    for rel in files:
        if any(rel.startswith(prefix) for prefix in VLLM_OMNI_SPDX_EXCLUDES):
            continue
        suffix = Path(rel).suffix
        style = VLLM_OMNI_SPDX_STYLES.get(suffix)
        if style is None:
            continue
        path = repo / rel
        if not path.is_file():
            continue
        content = path.read_text(encoding="utf-8-sig", errors="replace")
        if not content.strip():
            continue
        checked += 1
        prefix = style[0]
        license_line = f"{prefix} SPDX-License-Identifier: Apache-2.0"
        copyright_line = f"{prefix} SPDX-FileCopyrightText: Copyright contributors to the vLLM-Omni project"
        lines = [line.strip() for line in content.splitlines()]
        if license_line not in lines or copyright_line not in lines:
            bad.append(rel)
    if bad:
        return "FAIL", "Missing or stale vLLM-Omni SPDX header: " + ", ".join(bad)
    return "PASS", f"{checked} file(s) checked"


def check_lf_endings(repo: Path, files: list[str]) -> tuple[str, str]:
    bad: list[str] = []
    checked = 0
    for rel in files:
        if Path(rel).suffix not in LF_CHECK_SUFFIXES:
            continue
        path = repo / rel
        if not path.is_file():
            continue
        checked += 1
        if b"\r\n" in path.read_bytes():
            bad.append(rel)
    if bad:
        return "FAIL", "CRLF found in: " + ", ".join(bad)
    return "PASS", f"{checked} file(s) checked"


def extract_missing_module(output: str) -> str | None:
    match = re.search(r"ModuleNotFoundError:\s+No module named ['\"]([^'\"]+)['\"]", output)
    return match.group(1) if match else None


def run_vllm_omni_checks(
    repo: Path,
    files: list[str],
    base: str | None,
    head: str,
    no_dco: bool,
    pytest_args: str | None,
    results: list[dict[str, str]],
) -> None:
    if base and not no_dco:
        status, detail = check_dco_range(repo, base, head)
        add_result(results, "dco", status, detail)

    status, detail = check_spdx_readonly(repo, files)
    add_result(results, "spdx-readonly", status, detail)

    pc_dir = repo / "tools" / "pre_commit"
    for script_name, matcher in PRE_COMMIT_SCRIPTS:
        script_path = pc_dir / script_name
        if not script_path.is_file():
            continue
        targets = [f for f in files if matcher(f)]
        if not targets:
            continue
        cmd = [sys.executable, str(script_path)]
        if script_name != "check_tts_adapter.py":
            cmd.extend(targets)
        proc = run_cmd(cmd, repo)
        if proc.returncode == 0:
            add_result(results, script_name, "PASS", f"{len(targets)} file(s)")
        else:
            combined = (proc.stdout + "\n" + proc.stderr).strip()
            missing_mod = extract_missing_module(combined)
            if missing_mod:
                add_result(results, script_name, "MISSING_TOOL", f"Missing Python module: {missing_mod}")
            else:
                add_result(results, script_name, "FAIL", combined[:600] or f"exit {proc.returncode}")

    py_files = [f for f in files if f.endswith((".py", ".pyi"))]
    if py_files:
        ruff_bin = shutil.which("ruff")
        if not ruff_bin:
            add_result(results, "ruff", "MISSING_TOOL", "ruff not found on PATH")
        else:
            proc = run_cmd([ruff_bin, "check", *py_files], repo)
            add_result(
                results,
                "ruff-check",
                "PASS" if proc.returncode == 0 else "FAIL",
                f"{len(py_files)} file(s)" if proc.returncode == 0 else (proc.stdout + proc.stderr)[:600],
            )
            bugbear_files = [f for f in py_files if f.startswith(RUFF_BUGBEAR_PREFIXES)]
            if bugbear_files:
                proc = run_cmd([ruff_bin, "check", "--select", "B006,B023", *bugbear_files], repo)
                add_result(
                    results,
                    "ruff-bugbear",
                    "PASS" if proc.returncode == 0 else "FAIL",
                    f"{len(bugbear_files)} file(s)" if proc.returncode == 0 else (proc.stdout + proc.stderr)[:600],
                )
            proc = run_cmd([ruff_bin, "format", "--check", *py_files], repo)
            add_result(
                results,
                "ruff-format",
                "PASS" if proc.returncode == 0 else "FAIL",
                f"{len(py_files)} file(s)" if proc.returncode == 0 else (proc.stdout + proc.stderr)[:600],
            )

    if pytest_args:
        env = dict(os.environ)
        env["TORCH_DEVICE_BACKEND_AUTOLOAD"] = "0"
        cmd = [sys.executable, "-m", "pytest", *shlex.split(pytest_args)]
        proc = run_cmd(cmd, repo, env=env)
        if proc.returncode == 0:
            add_result(results, "pytest-non-npu", "PASS", pytest_args)
        else:
            combined = (proc.stdout + "\n" + proc.stderr).strip()
            missing_mod = extract_missing_module(combined)
            if missing_mod == "pytest":
                add_result(results, "pytest-non-npu", "MISSING_TOOL", "pytest not installed in current Python")
            else:
                add_result(results, "pytest-non-npu", "FAIL", combined[-600:] or f"exit {proc.returncode}")


def run_omni_windows_checks(
    repo: Path,
    files: list[str],
    skip_cargo: bool,
    results: list[dict[str, str]],
) -> None:
    status, detail = check_lf_endings(repo, files)
    add_result(results, "lf-line-endings", status, detail)

    if (repo / "tests" / "structure").is_dir():
        proc = run_cmd([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests/structure"], repo)
        add_result(
            results,
            "tests-structure",
            "PASS" if proc.returncode == 0 else "FAIL",
            "ok" if proc.returncode == 0 else (proc.stdout + proc.stderr)[-600:],
        )

    fb_script = repo / "tools" / "check_feature_bank.py"
    if fb_script.is_file():
        proc = run_cmd([sys.executable, "-B", str(fb_script)], repo)
        add_result(
            results,
            "check-feature-bank",
            "PASS" if proc.returncode == 0 else "FAIL",
            "ok" if proc.returncode == 0 else (proc.stdout + proc.stderr)[-600:],
        )

    if not skip_cargo and (repo / "edge" / "Cargo.toml").is_file():
        cargo_bin = shutil.which("cargo")
        if not cargo_bin:
            add_result(results, "cargo-workspace", "MISSING_TOOL", "cargo not found on PATH")
        else:
            edge_dir = repo / "edge"
            for label, args in (
                ("cargo-fmt", [cargo_bin, "fmt", "--all", "--", "--check"]),
                ("cargo-clippy", [cargo_bin, "clippy", "--workspace", "--all-targets", "--", "-D", "warnings"]),
                ("cargo-test", [cargo_bin, "test", "--workspace"]),
            ):
                proc = run_cmd(args, edge_dir)
                add_result(
                    results,
                    label,
                    "PASS" if proc.returncode == 0 else "FAIL",
                    "ok" if proc.returncode == 0 else (proc.stdout + proc.stderr)[-600:],
                )


def run_generic_checks(
    repo: Path,
    files: list[str],
    skip_cargo: bool,
    results: list[dict[str, str]],
) -> None:
    py_files = [f for f in files if f.endswith((".py", ".pyi"))]
    if py_files and (repo / "pyproject.toml").is_file():
        ruff_bin = shutil.which("ruff")
        if not ruff_bin:
            add_result(results, "ruff", "MISSING_TOOL", "ruff not found on PATH")
        else:
            for label, cmd in (
                ("ruff-check", [ruff_bin, "check", *py_files]),
                ("ruff-format", [ruff_bin, "format", "--check", *py_files]),
            ):
                proc = run_cmd(cmd, repo)
                add_result(
                    results,
                    label,
                    "PASS" if proc.returncode == 0 else "FAIL",
                    f"{len(py_files)} file(s)" if proc.returncode == 0 else (proc.stdout + proc.stderr)[:600],
                )
    if not skip_cargo and (repo / "Cargo.toml").is_file():
        cargo_bin = shutil.which("cargo")
        if not cargo_bin:
            add_result(results, "cargo-check", "MISSING_TOOL", "cargo not found on PATH")
        else:
            proc = run_cmd([cargo_bin, "check"], repo)
            add_result(
                results,
                "cargo-check",
                "PASS" if proc.returncode == 0 else "FAIL",
                "ok" if proc.returncode == 0 else (proc.stdout + proc.stderr)[-600:],
            )


def run_branch_series_checks(
    repo: Path,
    branches: list[str],
    base: str | None,
    profile: str,
    no_dco: bool,
    results: list[dict[str, str]],
) -> None:
    prev = base
    for branch in branches:
        if prev:
            proc = run_cmd(["git", "diff", "--check", f"{prev}...{branch}"], repo)
            add_result(
                results,
                f"branch-diff:{branch}",
                "PASS" if proc.returncode == 0 else "FAIL",
                f"vs {prev}" if proc.returncode == 0 else (proc.stdout + proc.stderr)[:600],
            )
            if profile == "vllm-omni" and not no_dco:
                status, detail = check_dco_range(repo, prev, branch)
                add_result(results, f"branch-dco:{branch}", status, f"{detail} (vs {prev})")
        prev = branch


def render_check_text(profile: str, results: list[dict[str, str]]) -> str:
    lines = [f"Profile: {profile}", "", "| Check | Status | Detail |", "| --- | --- | --- |"]
    for item in results:
        detail = item["detail"].replace("\n", " ").replace("|", "\\|")
        lines.append(f"| `{item['check']}` | {item['status']} | {detail} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Discover inference repo rules/skills and run read-only gates.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_discover = subparsers.add_parser("discover", help="Inspect repository profile, constraints, skills, and gates.")
    p_discover.add_argument("--repo", default=".", help="Repository root path.")
    p_discover.add_argument("--format", choices=["markdown", "json"], default="markdown")

    p_check = subparsers.add_parser("check", help="Run read-only mechanical gates for the repository.")
    p_check.add_argument("--repo", default=".", help="Repository root path.")
    p_check.add_argument("--profile", choices=["auto", "vllm-omni", "omni-windows", "generic"], default="auto")
    p_check.add_argument("--base", default=None, help="Base git ref for commit/diff checks.")
    p_check.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD).")
    p_check.add_argument("--branches", nargs="+", default=None, help="Verify a series of branches in order.")
    p_check.add_argument("--pytest-args", default=None, help="Optional pytest arguments for vllm-omni non-NPU run.")
    p_check.add_argument("--skip-cargo", action="store_true", help="Skip cargo checks.")
    p_check.add_argument("--no-dco", action="store_true", help="Skip DCO Signed-off-by check.")
    p_check.add_argument("--allow-missing-tools", action="store_true", help="Exit 0 when only tools are missing.")
    p_check.add_argument("--format", choices=["text", "json"], default="text")

    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"ERROR: repository path does not exist: {repo}", file=sys.stderr)
        return 1

    if args.command == "discover":
        info = build_discovery(repo)
        if args.format == "json":
            print(json.dumps(info, indent=2, ensure_ascii=False))
        else:
            print(render_discovery_markdown(info))
        return 0

    profile = detect_profile(repo) if args.profile == "auto" else args.profile
    files = git_changed_files(repo, args.base, args.head)
    results: list[dict[str, str]] = []

    status, detail = check_diff_ws(repo, args.base, args.head)
    add_result(results, "git-diff-check", status, detail)

    if args.branches:
        run_branch_series_checks(repo, args.branches, args.base, profile, args.no_dco, results)

    if profile == "vllm-omni":
        run_vllm_omni_checks(repo, files, args.base, args.head, args.no_dco, args.pytest_args, results)
    elif profile == "omni-windows":
        run_omni_windows_checks(repo, files, args.skip_cargo, results)
    else:
        run_generic_checks(repo, files, args.skip_cargo, results)

    if args.format == "json":
        print(json.dumps({"repo": str(repo), "profile": profile, "files": files, "results": results}, indent=2, ensure_ascii=False))
    else:
        print(render_check_text(profile, results))

    has_fail = any(r["status"] == "FAIL" for r in results)
    has_missing = any(r["status"] == "MISSING_TOOL" for r in results)
    if has_fail:
        return 1
    if has_missing and not args.allow_missing_tools:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
