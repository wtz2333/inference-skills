# /// script
# requires-python = ">=3.10"
# dependencies = ["markdown-it-py>=3,<5", "mdit-py-plugins>=0.4,<1", "PyYAML>=6,<7"]
# ///

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt
from mdit_py_plugins.front_matter import front_matter_plugin

ROOT = Path(__file__).resolve().parents[1]
MARKDOWN = MarkdownIt().enable("table").use(front_matter_plugin)


def check_document(path: Path, root: Path) -> set[Path]:
    tokens = MARKDOWN.parse(path.read_text(encoding="utf-8"))
    if path.name == "SKILL.md":
        if not tokens or tokens[0].type != "front_matter":
            raise ValueError(f"{path} requires YAML front matter")
        meta = yaml.safe_load(tokens[0].content)
        if not isinstance(meta, dict) or meta.get("name") != path.parent.name:
            raise ValueError(f"{path} must use its directory name")
        description = meta.get("description")
        if not isinstance(description, str) or not description.strip():
            raise ValueError(f"{path} needs a description")

    links = set()
    for token in tokens:
        for child in token.children or ():
            if child.type not in {"link_open", "image"}:
                continue
            url = urlsplit(child.attrGet("href") or child.attrGet("src") or "")
            if url.scheme or url.netloc or not url.path:
                continue
            target = (path.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(root) or not target.exists():
                raise ValueError(f"{path} has an invalid local link to {url.path}")
            links.add(target)
    return links


def check_skill(folder: Path) -> None:
    name = folder.name
    if len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError(f"Invalid skill name {name}")
    ui = folder / "agents" / "openai.yaml"
    if ui.exists():
        interface = yaml.safe_load(ui.read_text(encoding="utf-8"))["interface"]
        prompt = interface.get("default_prompt")
        if prompt is not None and not re.search(rf"\${re.escape(name)}(?![\w-])", prompt):
            raise ValueError(f"{ui} must mention ${name} in its default prompt")

    pending = {folder / "SKILL.md"}
    visited = set()
    while pending:
        path = pending.pop()
        visited.add(path)
        for link in check_document(path, folder):
            if link.suffix == ".md" and link not in visited:
                pending.add(link)
    unused = set((folder / "references").rglob("*.md")) - visited
    if unused:
        raise ValueError(f"Unlinked references in {name} are {sorted(unused)}")


def main() -> None:
    entries = check_document(ROOT / "README.md", ROOT)
    folders = sorted(p for p in (ROOT / "skills").glob("*/*") if p.is_dir())
    if not folders:
        raise ValueError("No skill directories found")
    seen = set()
    for folder in folders:
        if folder.name in seen:
            raise ValueError(f"Duplicate skill name {folder.name}")
        if folder / "SKILL.md" not in entries:
            raise ValueError(f"README.md needs a link to {folder.name}/SKILL.md")
        check_skill(folder)
        seen.add(folder.name)
        print(f"OK  {folder.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
