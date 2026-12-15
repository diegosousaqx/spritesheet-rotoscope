"""Zero-dependency installer for SpriteMachine (Antigravity plugin + multi-client open skills).

Examples:
  python install.py --client antigravity            # Antigravity plugin (~/.gemini/config/plugins/sprite-machine/)
  python install.py --client claude                 # Claude Code skills (~/.claude/skills/)
  python install.py --client cursor                 # Cursor skills (~/.cursor/skills/)
  python install.py --client codex                  # Codex skills (~/.codex/skills/)
  python install.py --client all                    # Antigravity plugin + all skill clients above
  python install.py --project /path/to/godot-game   # Project-local skills (<project>/.agents/skills/)
  python install.py --dest /any/custom/skills/dir   # Any custom skills folder
  python install.py --plugin-dest /any/plugins/dir  # Any custom Antigravity plugins folder
"""
import argparse
import json
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
PLUGIN_MANIFEST = ROOT_DIR / "plugin.json"
ASSETS_DIR = ROOT_DIR / "assets"
SKILLS_SOURCE_DIR = ROOT_DIR / ".agents" / "skills"
LEGACY_SKILL_PATH = Path.home() / ".gemini" / "config" / "skills" / "spritesheet-rotoscope"

PLUGIN_NAME = json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))["name"]
ANTIGRAVITY_PLUGINS_DIR = Path.home() / ".gemini" / "config" / "plugins"
SKILL_TARGETS = {
    "claude": Path.home() / ".claude" / "skills",
    "cursor": Path.home() / ".cursor" / "skills",
    "codex": Path.home() / ".codex" / "skills",
}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def discover_skills() -> list[Path]:
    skills = sorted(p for p in SKILLS_SOURCE_DIR.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
    assert skills, f"No skills found under {SKILLS_SOURCE_DIR}"
    return skills


def copy_dir(src: Path, dest: Path, force: bool) -> None:
    if dest.resolve() == src.resolve():
        raise SystemExit(f"Target is already the source directory: {dest}")
    if dest.exists():
        if not force:
            raise SystemExit(f"Already exists: {dest} (pass --force to overwrite)")
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest, ignore=IGNORE)


def install_skills(parent_dir: Path, skills: list[Path], force: bool) -> list[Path]:
    installed = []
    for skill in skills:
        dest = parent_dir / skill.name
        copy_dir(skill, dest, force)
        assert (dest / "SKILL.md").is_file(), f"Install verification failed: missing {dest / 'SKILL.md'}"
        installed.append(dest)
    return installed


def install_plugin(plugins_dir: Path, skills: list[Path], force: bool, legacy_path: Path = LEGACY_SKILL_PATH) -> Path:
    dest = plugins_dir if plugins_dir.name == PLUGIN_NAME else plugins_dir / PLUGIN_NAME
    if dest.exists():
        if not force:
            raise SystemExit(f"Already exists: {dest} (pass --force to overwrite)")
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PLUGIN_MANIFEST, dest / "plugin.json")
    if ASSETS_DIR.is_dir():
        shutil.copytree(ASSETS_DIR, dest / "assets", ignore=IGNORE)
    install_skills(dest / "skills", skills, force=True)

    assert (dest / "plugin.json").is_file(), f"Install verification failed: missing {dest / 'plugin.json'}"
    assert all((dest / "skills" / s.name / "SKILL.md").is_file() for s in skills), "Plugin skills verification failed"
    if legacy_path.exists():
        print(f"WARNING: Legacy standalone skill detected at {legacy_path}.")
        print("         Remove it to avoid duplicate/conflicting skill versions alongside SpriteMachine.")
    return dest


def main() -> None:
    p = argparse.ArgumentParser(description="Install SpriteMachine plugin (Antigravity) or standalone skills.")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--client", choices=["antigravity", *SKILL_TARGETS.keys(), "all"], help="Global client target")
    group.add_argument("--project", type=Path, help="Project root (installs skills into <project>/.agents/skills/)")
    group.add_argument("--dest", type=Path, help="Custom skills directory")
    group.add_argument("--plugin-dest", type=Path, help="Custom Antigravity plugins directory")
    p.add_argument("--force", action="store_true", help="Overwrite existing installation")
    args = p.parse_args()

    skills = discover_skills()
    if args.client == "antigravity":
        dest = install_plugin(ANTIGRAVITY_PLUGINS_DIR, skills, args.force)
        print(f"Installed plugin {PLUGIN_NAME} ({len(skills)} skill(s)) -> {dest}")
    elif args.client == "all":
        dest = install_plugin(ANTIGRAVITY_PLUGINS_DIR, skills, args.force)
        print(f"Installed plugin {PLUGIN_NAME} ({len(skills)} skill(s)) -> {dest}")
        for target in SKILL_TARGETS.values():
            for s in install_skills(target, skills, args.force):
                print(f"Installed skill {s.name} -> {s}")
    elif args.client:
        for s in install_skills(SKILL_TARGETS[args.client], skills, args.force):
            print(f"Installed skill {s.name} -> {s}")
    elif args.project:
        for s in install_skills(args.project / ".agents" / "skills", skills, args.force):
            print(f"Installed skill {s.name} -> {s}")
    elif args.plugin_dest:
        dest = install_plugin(args.plugin_dest, skills, args.force)
        print(f"Installed plugin {PLUGIN_NAME} ({len(skills)} skill(s)) -> {dest}")
    else:
        for s in install_skills(args.dest, skills, args.force):
            print(f"Installed skill {s.name} -> {s}")


if __name__ == "__main__":
    main()
