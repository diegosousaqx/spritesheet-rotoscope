"""Zero-dependency installer for the spritesheet-rotoscope skill across clients and directories.

Examples:
  python install.py --client antigravity            # Global Antigravity (~/.gemini/config/skills/)
  python install.py --client claude                 # Global Claude Code (~/.claude/skills/)
  python install.py --client cursor                 # Global Cursor (~/.cursor/skills/)
  python install.py --client codex                  # Global Codex (~/.codex/skills/)
  python install.py --client all                    # All global clients above
  python install.py --project /path/to/godot-game   # Project-local (.agents/skills/)
  python install.py --dest /any/custom/skills/dir   # Any custom folder
"""
import argparse
import shutil
from pathlib import Path

SKILL_NAME = "spritesheet-rotoscope"
SOURCE_DIR = Path(__file__).resolve().parent / ".agents" / "skills" / SKILL_NAME

GLOBAL_TARGETS = {
    "antigravity": Path.home() / ".gemini" / "config" / "skills",
    "claude": Path.home() / ".claude" / "skills",
    "cursor": Path.home() / ".cursor" / "skills",
    "codex": Path.home() / ".codex" / "skills",
}


def install_to(parent_dir: Path, force: bool) -> Path:
    dest = parent_dir if parent_dir.name == SKILL_NAME else parent_dir / SKILL_NAME
    if dest.resolve() == SOURCE_DIR.resolve():
        raise SystemExit(f"Target is already the source directory: {dest}")
    if dest.exists():
        if not force:
            raise SystemExit(f"Already exists: {dest} (pass --force to overwrite)")
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE_DIR, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    assert (dest / "SKILL.md").is_file(), f"Install verification failed: missing {dest / 'SKILL.md'}"
    return dest


def main() -> None:
    p = argparse.ArgumentParser(description="Install the spritesheet-rotoscope skill to any client or path.")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--client", choices=[*GLOBAL_TARGETS.keys(), "all"], help="Global client target")
    group.add_argument("--project", type=Path, help="Project root (installs into <project>/.agents/skills/)")
    group.add_argument("--dest", type=Path, help="Any custom skills directory")
    p.add_argument("--force", action="store_true", help="Overwrite existing installation")
    args = p.parse_args()

    assert (SOURCE_DIR / "SKILL.md").is_file(), f"Skill source not found at {SOURCE_DIR}"

    targets = []
    if args.client == "all":
        targets = list(GLOBAL_TARGETS.values())
    elif args.client:
        targets = [GLOBAL_TARGETS[args.client]]
    elif args.project:
        targets = [args.project / ".agents" / "skills"]
    else:
        targets = [args.dest]

    for t in targets:
        installed = install_to(t, args.force)
        print(f"Installed {SKILL_NAME} -> {installed}")


if __name__ == "__main__":
    main()
