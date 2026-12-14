#!/usr/bin/env python3
"""Install this skill set into Claude Code, Factory Droid and Codex.

  install.py                       show what would change (nothing is touched)
  install.py --apply               make the changes, keeping a backup of everything replaced
  install.py --apply --platforms claude,codex
  install.py --restore <backup>    undo an install from its backup folder

Per platform it (1) links every skill folder into the tool's personal skills folder,
(2) installs RULES.md as the tool's global instruction file, and (3) wires
policy/enforce.py into the tool's hook settings. Anything already there is moved
into ~/.agent-skills-backup/<timestamp>/ first, with a manifest that --restore replays.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
HOOK_MARK = "policy/enforce.py"

# Skills this set replaces or drops; an existing copy is moved to the backup.
RETIRED = ["debug", "code-structure", "before-and-after", "frontend-worker", "fullstack-worker", "infra-worker"]
# The old Factory skill-router scripts this hook replaces. format-and-report.py (a formatter) is left wired.
OLD_FACTORY_HOOKS = [
    "session-start.py", "preflight-mutation.py", "preflight-command.py", "preflight-skill.py",
    "track-and-remind.py", "plan-route.py", "observe-result.py", "require-review-on-stop.py",
    "subagent-stop.py", "suggest-skills.py",
]

PLATFORMS = {
    "claude": {
        "skills": ".claude/skills",
        "rules": ".claude/CLAUDE.md",
        "rules_mode": "import",
        "hooks_file": ".claude/settings.json",
        "events": {
            "SessionStart": None, "UserPromptSubmit": None, "Stop": None,
            "PreToolUse": "Edit|Write|MultiEdit|NotebookEdit|Bash|Skill",
            "PostToolUse": "AskUserQuestion|ExitPlanMode",
        },
        "timeout": 10,
    },
    "factory": {
        "skills": ".factory/skills",
        "rules": ".factory/AGENTS.md",
        "rules_mode": "link",
        "hooks_file": ".factory/settings.json",
        "events": {
            "SessionStart": None, "UserPromptSubmit": None, "PreCompact": None, "Stop": None,
            "PreToolUse": "^(Create|Edit|MultiEdit|ApplyPatch|Execute|Skill)$",
            "PostToolUse": "^(AskUser|ExitSpecMode)$",
        },
        "timeout": None,
    },
    "codex": {
        "skills": ".agents/skills",
        "rules": ".codex/AGENTS.md",
        "rules_mode": "link",
        "hooks_file": ".codex/hooks.json",
        "events": {
            "SessionStart": None, "UserPromptSubmit": None, "PreCompact": None, "Stop": None,
            "PreToolUse": "Bash|apply_patch",
        },
        "timeout": 10,
    },
}


class Installer:
    def __init__(self, home: Path, apply: bool, copy: bool):
        self.home, self.apply, self.copy = home, apply, copy
        self.backup = home / ".agent-skills-backup" / time.strftime("%Y%m%d-%H%M%S")
        self.manifest: list = []
        self.python = "/usr/bin/python3" if Path("/usr/bin/python3").exists() else (shutil.which("python3") or "python3")

    def say(self, text: str) -> None:
        print(("  " if self.apply else "  would: ") + text)

    def record(self, **entry) -> None:
        self.manifest.append(entry)
        if self.apply:
            self.backup.mkdir(parents=True, exist_ok=True)
            (self.backup / "manifest.json").write_text(json.dumps(self.manifest, indent=1))

    def set_aside(self, target: Path, label: str) -> None:
        """Move an existing file, folder or link into the backup."""
        if not (target.exists() or target.is_symlink()):
            return
        kept = self.backup / label / target.name
        self.say(f"move {target} -> backup/{label}/{target.name}")
        if self.apply:
            kept.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(kept))
        self.record(op="moved", path=str(target), backup=str(kept))

    def make_parent(self, target: Path) -> None:
        missing = [p for p in [target.parent, *target.parent.parents] if not p.exists()]
        for folder in reversed(missing):
            self.record(op="created-dir", path=str(folder))
        if self.apply:
            target.parent.mkdir(parents=True, exist_ok=True)

    def place(self, source: Path, target: Path, label: str) -> None:
        if target.is_symlink() and target.resolve() == source.resolve():
            return
        self.set_aside(target, label)
        self.say(f"{'copy' if self.copy else 'link'} {target} -> {source}")
        self.make_parent(target)
        if self.apply:
            if self.copy and source.is_dir():
                shutil.copytree(source, target)
            elif self.copy:
                shutil.copy2(source, target)
            else:
                target.symlink_to(source, target_is_directory=source.is_dir())
        self.record(op="created", path=str(target))

    def skills(self, name: str, spec: dict) -> None:
        folder = self.home / spec["skills"]
        for skill in sorted(p for p in (REPO / "skills").iterdir() if (p / "SKILL.md").is_file()):
            self.place(skill, folder / skill.name, f"{name}/skills")
        for old in RETIRED:
            self.set_aside(folder / old, f"{name}/skills")

    def rules(self, name: str, spec: dict) -> None:
        target = self.home / spec["rules"]
        source = REPO / "RULES.md"
        if spec["rules_mode"] == "link":
            self.place(source, target, f"{name}/rules")
            return
        line = f"@{source}"
        existing = target.read_text() if target.exists() else ""
        if line in existing:
            return
        self.say(f"add the line '{line}' to {target}")
        self.edit_file(target, f"{name}/rules", line + "\n" + ("\n" + existing if existing else ""))

    def edit_file(self, target: Path, label: str, new_text: str) -> None:
        if target.exists():
            kept = self.backup / label / target.name
            if self.apply:
                kept.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, kept)
            self.record(op="edited", path=str(target), backup=str(kept))
        else:
            self.make_parent(target)
            self.record(op="created", path=str(target))
        if self.apply:
            target.write_text(new_text)

    def hooks(self, name: str, spec: dict) -> None:
        target = self.home / spec["hooks_file"]
        try:
            settings = json.loads(target.read_text()) if target.exists() else {}
        except ValueError:
            print(f"  ! {target} is not plain JSON; leaving it alone. Add the hooks by hand (see README).")
            return
        before = json.dumps(settings, sort_keys=True)
        hooks = settings.setdefault("hooks", {})
        command = f'{self.python} "{REPO / "policy" / "enforce.py"}" --platform {name}'
        dropped = set()

        def keep(hook: dict) -> bool:
            text = hook.get("command", "")
            if HOOK_MARK in text:
                return False
            old = next((s for s in OLD_FACTORY_HOOKS if name == "factory" and f".factory/hooks/{s}" in text), None)
            if old:
                dropped.add(old)
            return not old

        for event in list(hooks):
            entries = []
            for entry in hooks[event]:
                entry["hooks"] = [h for h in entry.get("hooks", []) if keep(h)]
                if entry["hooks"]:
                    entries.append(entry)
            hooks[event] = entries
            if not entries:
                del hooks[event]
        for event, matcher in spec["events"].items():
            hook = {"type": "command", "command": command}
            if spec["timeout"]:
                hook["timeout"] = spec["timeout"]
            entry = {"matcher": matcher, "hooks": [hook]} if matcher else {"hooks": [hook]}
            hooks.setdefault(event, []).append(entry)
        if json.dumps(settings, sort_keys=True) == before:
            return
        if dropped:
            self.say(f"unwire {len(dropped)} old skill-router hooks in {target} (scripts stay on disk)")
        self.say(f"wire {', '.join(spec['events'])} hooks in {target}")
        self.edit_file(target, f"{name}/hooks", json.dumps(settings, indent=2) + "\n")

    def run(self, names) -> None:
        if any(ch.isspace() for ch in str(REPO)):
            sys.exit(f"This folder's path contains a space ({REPO}). Move it somewhere like ~/agent-skills first.")
        for name in names:
            spec = PLATFORMS[name]
            print(f"\n{name}")
            self.skills(name, spec)
            self.rules(name, spec)
            self.hooks(name, spec)
        if not self.manifest:
            print("\nNothing to do: already installed.")
        elif self.apply:
            print(f"\nDone. Backup and manifest: {self.backup}")
            if "codex" in names:
                print("Codex runs new hooks only after you trust them: open Codex and run /hooks (app: Settings > Hooks).")
        else:
            print("\nDry run only. Re-run with --apply to make these changes.")


def restore(backup: Path) -> None:
    manifest = json.loads((backup / "manifest.json").read_text())
    for entry in reversed(manifest):
        path = Path(entry["path"])
        if entry["op"] == "created":
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
        elif entry["op"] == "created-dir":
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        elif entry["op"] == "moved":
            shutil.move(entry["backup"], str(path))
        elif entry["op"] == "edited":
            shutil.copy2(entry["backup"], path)
        print(f"  restored {path}")
    print("Restore complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--copy", action="store_true", help="copy skills instead of linking them")
    parser.add_argument("--platforms", default="claude,factory,codex")
    parser.add_argument("--home", default=str(Path.home()), help=argparse.SUPPRESS)
    parser.add_argument("--restore", metavar="BACKUP")
    args = parser.parse_args()
    if args.restore:
        restore(Path(args.restore))
        return
    names = [n.strip() for n in args.platforms.split(",") if n.strip()]
    unknown = [n for n in names if n not in PLATFORMS]
    if unknown:
        sys.exit(f"Unknown platform: {', '.join(unknown)}")
    Installer(Path(args.home), args.apply, args.copy).run(names)


if __name__ == "__main__":
    main()
