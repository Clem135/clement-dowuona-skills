#!/usr/bin/env python3
"""One skill-enforcement hook shared by Claude Code, Factory Droid and Codex.

Usage (wired in each tool's hook settings):  enforce.py --platform claude|factory|codex
Reads one hook event as JSON on stdin and, when a rule is broken, prints the
tool's deny/block JSON. It checks things a script can see for certain:

  1. A source edit needs a work skill loaded in this session.
  2. A diagnosis is not permission to fix (diagnosing-bugs locks product code
     to tagged instrumentation until the user has replied).
  3. git commit/push/merge/... need git-workflow loaded.
  4. git push / PR creation need code-review after the latest source edits.
  5. A turn that changed product code cannot end silently without a review.

At session start it also hands the session the project's own rules file and
project skills, when the tool does not load them by itself.

It never judges intent and asks for no paperwork. When it cannot tell what a
command touches (a variable, an unknown folder) it lets the call through. Any
internal error also lets the call through and is written to errors.log.

Other commands:  enforce.py --report     summary of the usage log
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICY_PATH = Path(os.environ.get("AGENT_SKILLS_POLICY") or HERE / "skill-policy.json")
SKILLS_DIR = Path(os.environ.get("AGENT_SKILLS_DIR") or HERE.parent / "skills")
STATE_DIR = Path(
    os.environ.get("AGENT_SKILLS_STATE")
    or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "agent-skills"
)

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "Create", "ApplyPatch", "apply_patch"}
SHELL_TOOLS = {"Bash", "Execute", "shell", "exec_command", "local_shell"}
SKILL_TOOLS = {"Skill"}

NEW_STATE = {
    "turn": 0,
    "loaded": {},            # skill name -> turn it was last loaded in
    "mode": "review",        # "scratch" / "no-review" for the rest of a turn that loaded such a skill
    "review_turn": -1,       # turn code-review was last loaded in
    "last_src_edit_turn": -1,
    "diag_turn": -1,         # turn a diagnosis is awaiting the user's review in
    "diag_released_turn": -1,
    "skip_turn": -1,
    "fix_now_turn": -1,
    "stop_blocked_turn": -1,
    "scratch_files": [],     # repro scripts, harnesses and prototypes this session created
    "first_edit_logged": False,
}


def fresh_state(**over) -> dict:
    return dict(NEW_STATE, loaded={}, scratch_files=[], **over)


# ---------------------------------------------------------------- storage

def load_policy() -> dict:
    return json.loads(POLICY_PATH.read_text())


def log(platform: str, session: str, kind: str, **extra) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "platform": platform, "session": session, "kind": kind}
    row.update(extra)
    with open(STATE_DIR / "skill-use.jsonl", "a") as fh:
        fh.write(json.dumps(row) + "\n")


class Session:
    """Per-session state, held under a file lock for the life of one hook call."""

    def __init__(self, platform: str, session_id: str):
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", session_id or "unknown")[:120]
        folder = STATE_DIR / "sessions"
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / f"{platform}-{safe}.json"
        self.lock = open(str(self.path) + ".lock", "w")
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        self.data = fresh_state()
        try:
            self.data.update(json.loads(self.path.read_text()))
        except (OSError, ValueError):
            pass

    def save(self) -> None:
        tmp = str(self.path) + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(self.data, fh)
        os.replace(tmp, self.path)
        fcntl.flock(self.lock, fcntl.LOCK_UN)
        self.lock.close()


# ---------------------------------------------------------------- skills

def known_skill(name: str) -> bool:
    if not name or len(name) > 80 or "/" in name:
        return False
    try:
        return (SKILLS_DIR / name / "SKILL.md").is_file()
    except OSError:
        return False


USER_ONLY = re.compile(r"^disable-model-invocation:\s*true\s*$", re.M)   # header line of a skill only the user may start


def model_invocable(name: str) -> bool:
    """False for skills only the user may start (disable-model-invocation: true)."""
    try:
        head = (SKILLS_DIR / name / "SKILL.md").read_text().split("---", 2)[1]
    except (OSError, IndexError):
        return False
    return not USER_ONLY.search(head)


def clean_skill_name(raw) -> str:
    name = str(raw or "").strip().lstrip("/$").lower()
    return name.rsplit(":", 1)[-1]          # "plugin:skill" -> "skill"


def skill_from_input(tool_input) -> str:
    if isinstance(tool_input, str):
        return clean_skill_name(tool_input)
    if isinstance(tool_input, dict):
        for key in ("skill", "name", "skill_name", "skillName", "command"):
            if tool_input.get(key):
                return clean_skill_name(tool_input[key])
    return ""


def mark_loaded(ctx, name: str, how: str) -> None:
    st, pol = ctx.st, ctx.pol
    st["loaded"][name] = st["turn"]
    mode = pol["edit_skills"].get(name)
    if mode in ("review", "scratch", "no-review"):
        st["mode"] = mode
    if name == pol["review_gate"]["skill"]:
        st["review_turn"] = st["turn"]
    diag = pol["diagnosis"]
    if name == diag["skill"] and diag.get("review") == "strict" and not ctx.ev.get("agent_id"):
        # Re-reading the skill in the turn the user replied in does not lock again.
        if st["diag_released_turn"] != st["turn"] and st["fix_now_turn"] != st["turn"]:
            st["diag_turn"] = st["turn"]
    log(ctx.platform, ctx.session_id, "skill", skill=name, how=how, turn=st["turn"])


# ---------------------------------------------------------------- paths

class Change:
    def __init__(self, path: str, kind: str, added: str = "", removed: str = ""):
        self.path, self.kind, self.added, self.removed = path, kind, added, removed


def absolute(path: str, cwd: str) -> str:
    return os.path.normpath(os.path.join(cwd or os.getcwd(), os.path.expanduser(path)))


def git_root(path: str) -> str:
    folder = os.path.dirname(path)
    for _ in range(40):
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            break
        folder = parent
    return ""


def classify(full: str, cwd: str, pol: dict) -> str:
    """'product', 'test', or 'ignore' (docs, config, styling, generated, scratch, outside any project)."""
    base = os.path.basename(full)
    if os.path.splitext(base.lower())[1] not in pol["source_extensions"]:
        return "ignore"
    low = full.lower()
    tmp = os.environ.get("TMPDIR", "").lower()
    if any(low.startswith(d) for d in pol["scratch_dirs"]) or (tmp and low.startswith(tmp)):
        return "ignore"
    root = git_root(full)
    if not root:
        root = os.path.normpath(cwd) if cwd else ""
        if not root or not (full + os.sep).startswith(root + os.sep):
            return "ignore"
    rel = os.path.relpath(full, root)
    folders = [p.lower() for p in rel.split(os.sep)[:-1]]
    if any(p in pol["ignored_dirs"] for p in folders):
        return "ignore"
    for i, part in enumerate(folders):          # "build/" is generated; "src/commands/build/" is code
        if part in pol["generated_dirs"] and not set(folders[:i]) & set(pol["code_roots"]):
            return "ignore"
    if any(re.search(p, base) for p in pol["ignored_name_patterns"]):
        return "ignore"
    slashed = "/" + rel.replace(os.sep, "/")
    if any(re.search(p, slashed) for p in pol["test_path_patterns"]):
        return "test"
    return "product"


def line_diff(old: str, new: str):
    old_lines, new_lines = old.splitlines(), new.splitlines()
    added = [l for l in new_lines if l not in old_lines]
    removed = [l for l in old_lines if l not in new_lines]
    return "\n".join(added), "\n".join(removed)


def parse_patch(text: str):
    changes, current = [], None
    star_format = "*** Begin Patch" in text
    for line in text.splitlines():
        head = re.match(r"\*\*\* (Add|Update|Delete) File:\s+(.+?)\s*$", line)
        if head:
            kind = {"Add": "create", "Update": "update", "Delete": "delete"}[head.group(1)]
            current = Change(head.group(2), kind)
            changes.append(current)
            continue
        moved = re.match(r"\*\*\* Move to:\s+(.+?)\s*$", line)
        if moved:
            current = Change(moved.group(1), "update")
            changes.append(current)
            continue
        unified = re.match(r"\+\+\+ (?:b/)?(\S+)", line)
        if unified and not star_format:
            if unified.group(1) != "/dev/null":
                current = Change(unified.group(1), "update")
                changes.append(current)
            continue
        if current is None:
            continue
        if line.startswith("+"):
            current.added += line[1:] + "\n"
        elif line.startswith("-") and not line.startswith("---"):
            current.removed += line[1:] + "\n"
    return changes


def as_text(value) -> str:
    if isinstance(value, list):
        return "\n".join(str(v) for v in value)
    return value if isinstance(value, str) else ""


def changes_from_edit(tool_name: str, tool_input, cwd: str):
    if not isinstance(tool_input, dict):
        return parse_patch(as_text(tool_input))
    for key in ("input", "patch", "diff", "command"):
        text = as_text(tool_input.get(key))
        if "*** Begin Patch" in text or (key != "command" and text.startswith(("--- ", "diff --git"))):
            return parse_patch(text)
    path = tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return []
    if isinstance(tool_input.get("edits"), list):
        edits = [e for e in tool_input["edits"] if isinstance(e, dict)]
        old = "\n".join(str(e.get("old_string") or e.get("old_str") or "") for e in edits)
        new = "\n".join(str(e.get("new_string") or e.get("new_str") or "") for e in edits)
        return [Change(path, "update", *line_diff(old, new))]
    old = tool_input.get("old_string", tool_input.get("old_str"))
    new = tool_input.get("new_string", tool_input.get("new_str", tool_input.get("new_source")))
    if old is not None or tool_name == "NotebookEdit":
        return [Change(path, "update", *line_diff(str(old or ""), str(new or "")))]
    exists = os.path.exists(absolute(path, cwd))
    return [Change(path, "overwrite" if exists else "create", str(tool_input.get("content") or ""))]


# ---------------------------------------------------------------- shell

HEREDOC = re.compile(r"(?<!<)<<-?\s*(['\"]?)([A-Za-z_]\w*)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
ENV_ASSIGN = re.compile(r"^[A-Za-z_]\w*=")
PREFIX_WORDS = {"sudo", "command", "env", "time", "nohup", "exec", "builtin",
                "if", "then", "else", "elif", "do", "while", "until", "!", "{"}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
GH_OPTS_WITH_VALUE = {"-R", "--repo", "--hostname"}
IN_PROGRESS = {"--abort", "--continue", "--skip", "--quit"}
TAG_READ_ONLY = {"-l", "--list", "-v", "--verify", "--contains", "--points-at", "-n"}
REDIRECTS = {">", ">>", ">|", "&>", "&>>"}
READERS = {"cat", "sed", "head", "tail", "less", "more", "bat", "nl", "awk"}


def shell_text(tool_input) -> str:
    cmd = tool_input
    if isinstance(tool_input, dict):
        cmd = tool_input.get("command") or tool_input.get("cmd")
    if isinstance(cmd, list):
        if len(cmd) >= 3 and cmd[1] in ("-c", "-lc", "-ic"):
            return str(cmd[2])
        return " ".join(shlex.quote(str(c)) for c in cmd)
    return cmd if isinstance(cmd, str) else ""


def flatten(text: str) -> str:
    """Drop comments and turn unquoted newlines into ';', keeping quoted text intact."""
    out, quote, i, n = [], "", 0, len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\" and quote == '"' and i + 1 < n:
                out.append(text[i:i + 2])
                i += 2
                continue
            if ch == quote:
                quote = ""
            out.append(" " if ch == "\n" else ch)
        elif ch == "\\" and i + 1 < n:
            out.append(" " if text[i + 1] == "\n" else text[i:i + 2])
            i += 2
            continue
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        elif ch == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif ch == "\n":
            out.append(" ; ")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def simple_commands(cmd: str):
    """Split a shell line into simple commands (token lists), heredoc bodies and comments removed."""
    text = flatten(HEREDOC.sub(lambda m: m.group(3), cmd))
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        tokens = text.split()
    commands, current = [], []
    for tok in tokens:
        if tok and set(tok) <= set(";&|()"):
            if current:
                commands.append(current)
            current = []
        else:
            current.append(tok)
    if current:
        commands.append(current)
    nested = []
    for tokens in commands:
        body = strip_prefix(tokens)
        if len(body) >= 3 and os.path.basename(body[0]) in ("bash", "sh", "zsh") and body[1] in ("-c", "-lc", "-ic"):
            nested += simple_commands(body[2])
    return commands + nested


def strip_prefix(tokens):
    i = 0
    while i < len(tokens) and (ENV_ASSIGN.match(tokens[i]) or tokens[i] in PREFIX_WORDS):
        i += 1
    return tokens[i:]


def git_subcommand(rest):
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in GIT_OPTS_WITH_VALUE else 1
    return (rest[i], rest[i + 1:]) if i < len(rest) else ("", [])


def gated_command(tokens) -> str:
    """'git push', 'gh pr create', ... or '' when the command is not one we gate."""
    tokens = strip_prefix(tokens)
    if not tokens:
        return ""
    head, rest = os.path.basename(tokens[0]), tokens[1:]
    if head == "git":
        sub, args = git_subcommand(rest)
        if not sub or IN_PROGRESS & set(args):
            return ""
        if sub == "tag" and (TAG_READ_ONLY & set(args) or not [a for a in args if not a.startswith("-")]):
            return ""
        return "git " + sub
    if head in ("gh", "glab"):
        words, i = [], 0
        while i < len(rest) and len(words) < 2:
            if rest[i] in GH_OPTS_WITH_VALUE:
                i += 2
                continue
            if not rest[i].startswith("-"):
                words.append(rest[i])
            i += 1
        return " ".join([head] + words)
    return ""


def shell_write_targets(tokens):
    """Files a simple command writes: redirects, tee, in-place sed/perl, cp/mv destinations."""
    targets = [tokens[i + 1] for i, t in enumerate(tokens[:-1]) if t in REDIRECTS]
    body = strip_prefix(tokens)
    if not body:
        return targets
    head, rest = os.path.basename(body[0]), body[1:]
    args = [t for t in rest if t and not t.startswith("-")]
    if head == "git":
        sub, sub_args = git_subcommand(rest)
        args = [t for t in sub_args if not t.startswith("-")] if sub == "mv" else []
        head = "mv" if sub == "mv" else ""
    if head == "tee":
        targets += args
    elif head in ("cp", "mv") and len(args) >= 2:
        targets.append(args[-1])
    elif head in ("sed", "gsed", "perl"):
        options = [t for t in rest if t.startswith("-") and not t.startswith(("-M", "-m", "-I"))]
        if not any(o.startswith("--in-place") or re.match(r"-[A-Za-z0-9]*i", o) for o in options):
            return targets
        files, script_given, skip = [], False, False
        for tok in rest:
            if skip:
                skip = False
            elif tok in ("-e", "-f", "--expression", "--file"):
                script_given, skip = True, True
            elif tok and not tok.startswith("-"):
                files.append(tok)
        targets += files if script_given else files[1:]     # without -e the first argument is the script
    return targets


def resolvable(word: str) -> bool:
    return bool(word) and not re.search(r"[$`*?]", word) and not word.startswith("-")


# ---------------------------------------------------------------- rules

class Ctx:
    def __init__(self, platform, event, pol, session):
        self.platform, self.ev, self.pol = platform, event, pol
        self.session_id = str(event.get("session_id") or "unknown")
        self.cwd = str(event.get("cwd") or "")
        self.st = session.data


def skipping(ctx) -> bool:
    return ctx.st["skip_turn"] == ctx.st["turn"]


def work_skill_loaded(ctx) -> bool:
    """Review-type and neutral skills hold for the session; the others only for the turn that loaded them."""
    st = ctx.st
    for name, mode in ctx.pol["edit_skills"].items():
        if name in st["loaded"] and (mode in ("review", "neutral") or st["loaded"][name] == st["turn"]):
            return True
    return False


def unreviewed(ctx) -> bool:
    return ctx.st["last_src_edit_turn"] > ctx.st["review_turn"]


def is_instrumentation(change: Change, tag: str) -> bool:
    """An edit that only adds, changes or removes lines carrying the debug tag."""
    if change.kind != "update":
        return False
    lines = [l for l in (change.added + "\n" + change.removed).splitlines() if re.search(r"\w", l)]
    return bool(lines) and all(tag in l for l in lines)


MSG_NEED_SKILL = (
    "Blocked by skill policy: no work skill is loaded for this source edit ({path}). "
    "Load the skill that fits the task, then retry. Behaviour change or new feature: tdd. "
    "Bug, failing test, crash or slowdown: diagnosing-bugs (diagnose and report first). "
    "Behaviour-preserving restructure: refactor. Cleanup of a finished change: simplify. "
    "Throwaway experiment: prototype. Docs, config and styling edits are not gated."
)
MSG_DIAG_LOCK = (
    "Blocked by skill policy: diagnosing-bugs was loaded this turn, and a diagnosis is not permission to fix "
    "({path}). Until the user has reviewed the diagnosis, existing product code may only receive instrumentation "
    "in which every added or removed line carries {tag}...]; tests, repro scripts and new harness files are free. "
    "Report the diagnosis and stop. The fix starts after the user replies."
)
MSG_DIAG_ONLY = (
    "Blocked by skill policy: diagnosing-bugs covers investigation only ({path}). To change product code, "
    "load tdd (the reviewed diagnosis's repro is its first red), or refactor or simplify if that is the work."
)
MSG_GIT = (
    "Blocked by skill policy: load the {skill} skill before `{command}`. Loading it does not authorize "
    "the action by itself; the user's request does."
)
MSG_REVIEW = (
    "Blocked by skill policy: source files changed since the last code review. Run simplify, then code-review, "
    "before `{command}`."
)
MSG_STOP = (
    "Skill policy: product code changed this turn and no review has run. If the change is finished and its "
    "tests pass, load simplify, then code-review, and report the result. If it is not finished, or you are "
    "waiting on the user, end your reply by saying what is left. This reminder will not repeat this turn."
)
MSG_SESSION = (
    "Skill policy is active in this session. You choose the skill from the situation; the user never has to name "
    "one. The global rules file maps every situation to a skill: follow it before acting (for example grill-with-docs "
    "for an idea with open decisions, tdd for a behaviour change, diagnosing-bugs for anything broken, simplify then "
    "code-review when a change is finished, git-workflow before git commands). Source edits, git commands and "
    "pushes are checked against the skills loaded in this session."
)
MSG_PROJECT_RULES = "\n\nThis project's own instructions, from %s:\n\n%s"
MSG_RULES_CUT = "\n\n[Cut here for length. Read the rest of %s before working in this project.]"
MSG_PROJECT_SKILLS = (
    "\n\nProject skills. They belong to this project only and are not in your skill list. "
    "When one fits the task, read its SKILL.md and follow it:\n"
)
ABOUT_MAX = 240              # characters of a project skill's description shown in that list


def check_changes(ctx, changes):
    """Return a deny reason, or None after recording the edit."""
    st, pol = ctx.st, ctx.pol
    tag = pol["diagnosis"]["tag"]
    governed = []
    for change in changes:
        full = absolute(change.path, ctx.cwd)
        kind = classify(full, ctx.cwd, pol)
        if kind != "ignore":
            governed.append((change, kind, full))
    if not governed:
        return None
    scratch = set(st["scratch_files"])
    diag_loaded = pol["diagnosis"]["skill"] in st["loaded"]
    locked = st["diag_turn"] == st["turn"] and st["fix_now_turn"] != st["turn"]
    has_work_skill = work_skill_loaded(ctx)

    def free_under_diagnosis(change, kind, full):
        return kind == "test" or change.kind == "create" or full in scratch or is_instrumentation(change, tag)

    if not skipping(ctx):
        for change, kind, full in governed:
            if locked and not free_under_diagnosis(change, kind, full):
                return MSG_DIAG_LOCK.format(path=change.path, tag=tag)
            if not locked and not has_work_skill:
                if not diag_loaded:
                    return MSG_NEED_SKILL.format(path=change.path)
                if not free_under_diagnosis(change, kind, full):
                    return MSG_DIAG_ONLY.format(path=change.path)
    # Files born as repro scripts, harnesses or prototypes stay scratch for the rest of the session.
    if locked or st["mode"] == "scratch" or (diag_loaded and not has_work_skill):
        scratch |= {full for change, _, full in governed if change.kind == "create"}
        st["scratch_files"] = sorted(scratch)[-300:]
    counted = [
        full for change, kind, full in governed
        if kind == "product" and full not in scratch and not (diag_loaded and is_instrumentation(change, tag))
    ]
    if counted and st["mode"] != "no-review" and not locked and not skipping(ctx):
        st["last_src_edit_turn"] = st["turn"]
    if not st["first_edit_logged"]:
        st["first_edit_logged"] = True
        log(ctx.platform, ctx.session_id, "first-edit", skipped=skipping(ctx), turn=st["turn"])
    return None


def pre_edit(ctx):
    return check_changes(ctx, changes_from_edit(ctx.ev.get("tool_name", ""), ctx.ev.get("tool_input"), ctx.cwd))


def pre_shell(ctx):
    st, pol = ctx.st, ctx.pol
    tool_input = ctx.ev.get("tool_input")
    cmd = shell_text(tool_input)
    if not cmd:
        return None
    if "*** Begin Patch" in cmd:
        return check_changes(ctx, parse_patch(cmd))
    here = ctx.cwd
    if isinstance(tool_input, dict) and isinstance(tool_input.get("workdir") or tool_input.get("cwd"), str):
        here = absolute(tool_input.get("workdir") or tool_input.get("cwd"), ctx.cwd)
    commands = simple_commands(cmd)
    writes = []
    for tokens in commands:
        body = strip_prefix(tokens)
        if body and body[0] == "cd":            # later paths in this line are relative to the new folder
            dest = body[1] if len(body) > 1 else ""
            here = absolute(dest, here) if here and resolvable(dest) else ""
            continue
        if not here:                            # we no longer know where we are: let it through
            continue
        if ctx.platform == "codex" and body and os.path.basename(body[0]) in READERS:
            for word in body[1:]:               # Codex loads a skill by reading its SKILL.md
                found = re.search(r"/skills/([^/]+)/SKILL\.md$", absolute(word, here)) if resolvable(word) else None
                name = found.group(1).lower() if found else ""
                if known_skill(name) and model_invocable(name):
                    mark_loaded(ctx, name, "read")
        for target in shell_write_targets(tokens):
            if resolvable(target):
                full = absolute(target, here)
                writes.append(Change(full, "overwrite" if os.path.exists(full) else "create"))
    reason = check_changes(ctx, writes)
    if reason or skipping(ctx):
        return reason
    for tokens in commands:
        command = gated_command(tokens)
        if command in pol["git_gate"]["commands"] and pol["git_gate"]["skill"] not in st["loaded"]:
            return MSG_GIT.format(skill=pol["git_gate"]["skill"], command=command)
        if command in pol["review_gate"]["commands"] and unreviewed(ctx):
            return MSG_REVIEW.format(command=command)
    return None


def pre_skill(ctx):
    name = skill_from_input(ctx.ev.get("tool_input"))
    if known_skill(name) and model_invocable(name):
        mark_loaded(ctx, name, "tool")
    return None


NEGATED = re.compile(r"(\bnot|n't|\bnever|\bdont|\bno)(\s+\w+){0,3}\s*$")


def said(text: str, phrases) -> bool:
    """True when the user wrote one of the phrases and did not negate it ("don't skip skills")."""
    for phrase in phrases:
        for found in re.finditer(re.escape(phrase), text):
            if not NEGATED.search(text[max(0, found.start() - 40):found.start()]):
                return True
    return False


def release_diagnosis(st) -> None:
    st["diag_turn"] = -1
    st["diag_released_turn"] = st["turn"]


def on_prompt(ctx):
    st, pol = ctx.st, ctx.pol
    had_pending_diagnosis = st["diag_turn"] == st["turn"]
    st["turn"] += 1
    st["mode"] = "review"
    if had_pending_diagnosis:
        release_diagnosis(st)
    prompt = str(ctx.ev.get("prompt") or "")
    low = prompt.lower()
    if said(low, pol["skip_phrases"]):
        st["skip_turn"] = st["turn"]
        log(ctx.platform, ctx.session_id, "skip", turn=st["turn"])
    if said(low, pol["diagnosis"]["fix_now_phrases"]):
        st["fix_now_turn"] = st["turn"]
    typed = re.match(r"\s*/([A-Za-z0-9:._-]+)", prompt)
    names = [typed.group(1)] if typed else []
    if ctx.platform == "codex":
        names += re.findall(r"(?<![\w$])\$([A-Za-z][A-Za-z0-9-]*)", prompt)
    for raw in names:
        name = clean_skill_name(raw)
        if known_skill(name):
            mark_loaded(ctx, name, "typed")


def on_user_reply_tool(ctx):
    """The user answered a question or approved a plan mid-turn: that is their review of a diagnosis."""
    if ctx.ev.get("tool_name") in ctx.pol["user_reply_tools"] and ctx.st["diag_turn"] == ctx.st["turn"]:
        release_diagnosis(ctx.st)


def entry_named(folder: str, relative: str) -> str:
    """Path of folder/relative, matching each part whatever its capitalisation. Empty when absent."""
    path = folder
    for part in relative.split("/"):
        try:
            names = os.listdir(path)
        except OSError:
            return ""
        match = next((n for n in sorted(names) if n.lower() == part.lower()), "")
        if not match:
            return ""
        path = os.path.join(path, match)
    return path


def read_text(path: str) -> str:
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def project_rules(ctx, root: str, room: int) -> str:
    """The project's shared rules file, for a tool that does not load it by itself."""
    project = ctx.pol["project"]
    if any(entry_named(root, own) for own in project["own_rules_files"].get(ctx.platform, [])):
        return ""
    path = entry_named(root, project["rules_file"])
    text = read_text(path).strip() if path else ""
    if not text:
        return ""
    if len(text) > room:
        text = text[:room].rsplit("\n", 1)[0] + MSG_RULES_CUT % path
    return MSG_PROJECT_RULES % (path, text)


def header_value(head: str, key: str) -> str:
    """One value from a SKILL.md header: plain, quoted, or a folded block."""
    lines = head.splitlines()
    for at, line in enumerate(lines):
        found = re.match(r"%s:\s*(.*)$" % re.escape(key), line)
        if not found:
            continue
        value = found.group(1).strip()
        if value[:1] in (">", "|"):
            block = []
            for below in lines[at + 1:]:
                if below.strip() and not below[:1].isspace():
                    break
                block.append(below)
            value = " ".join(block)
        elif len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].replace('\\"', '"')
        return " ".join(value.split())
    return ""


def unlisted_project_skills(ctx, root: str):
    """(folder, list line) for each project skill kept in another tool's folder, which this tool does not list."""
    dirs = ctx.pol["project"]["skill_dirs"]
    own = dirs.get(ctx.platform, [])

    def skills_in(folder):
        try:
            return sorted(os.listdir(os.path.join(root, folder)))
        except OSError:
            return []

    seen = {name for folder in own for name in skills_in(folder)}
    for folder in sorted({d for group in dirs.values() for d in group} - set(own)):
        for name in skills_in(folder):
            if name in seen:
                continue
            path = os.path.join(root, folder, name, "SKILL.md")
            parts = read_text(path).split("---", 2)
            if len(parts) < 3 or USER_ONLY.search(parts[1]):
                continue
            seen.add(name)
            about = header_value(parts[1], "description")
            if len(about) > ABOUT_MAX:
                about = about[:ABOUT_MAX].rstrip() + "..."
            yield folder, "- %s: %s (%s)" % (name, about, path)


def project_skills(ctx, root: str) -> str:
    """The list of those skills, kept to half the room the project's context may take."""
    lines, room, left_out = [], ctx.pol["project"]["max_chars"] // 2, {}
    for folder, line in unlisted_project_skills(ctx, root):
        if left_out or len(line) > room:
            left_out[folder] = left_out.get(folder, 0) + 1
            continue
        room -= len(line) + 1
        lines.append(line)
    if not lines:
        return ""
    if left_out:
        folders = ", ".join(os.path.join(root, folder) for folder in sorted(left_out))
        lines.append("- and %d more under %s" % (sum(left_out.values()), folders))
    return MSG_PROJECT_SKILLS + "\n".join(lines)


def project_context(ctx) -> str:
    """What a session is told about the project it opened in: its rules file and its own skills."""
    if not ctx.cwd:
        return ""
    root = git_root(os.path.join(ctx.cwd, "file")) or ctx.cwd      # git_root takes a path inside the folder
    skills = project_skills(ctx, root)
    room = max(1000, ctx.pol["project"]["max_chars"] - len(skills))
    return project_rules(ctx, root, room) + skills


def forget_loaded(ctx):
    if ctx.pol["reload_after_compact"].get(ctx.platform):
        ctx.st["loaded"] = {}


def on_session_start(ctx):
    cutoff = time.time() - 30 * 86400
    for old in (STATE_DIR / "sessions").glob("*.json*"):
        try:
            if old.stat().st_mtime < cutoff:
                old.unlink()
        except OSError:
            pass
    source = str(ctx.ev.get("source") or "")
    if source == "clear":
        turn = ctx.st["turn"]
        ctx.st.clear()
        ctx.st.update(fresh_state(turn=turn))
    elif source == "compact":
        forget_loaded(ctx)
    context = MSG_SESSION + project_context(ctx)
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}


def on_stop(ctx):
    st = ctx.st
    if ctx.pol.get("stop_review") != "each-turn" or ctx.ev.get("stop_hook_active") or skipping(ctx):
        return None
    if st["stop_blocked_turn"] == st["turn"]:
        return None
    if st["last_src_edit_turn"] == st["turn"] and st["review_turn"] != st["turn"]:
        st["stop_blocked_turn"] = st["turn"]
        log(ctx.platform, ctx.session_id, "stop-reminder", turn=st["turn"])
        return {"decision": "block", "reason": MSG_STOP}
    return None


def deny(ctx, reason: str) -> dict:
    log(ctx.platform, ctx.session_id, "deny", tool=ctx.ev.get("tool_name"), reason=reason[:90], turn=ctx.st["turn"])
    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    if ctx.platform == "factory":           # Droid also reads the older top-level form
        out.update({"decision": "block", "reason": reason})
    return out


def handle(platform: str, event: dict):
    pol = load_policy()
    name = event.get("hook_event_name") or ""
    session = Session(platform, str(event.get("session_id") or "unknown"))
    ctx = Ctx(platform, event, pol, session)
    out = None
    try:
        if name == "PreToolUse":
            tool = event.get("tool_name") or ""
            reason = None
            if tool in SKILL_TOOLS:
                reason = pre_skill(ctx)
            elif tool in EDIT_TOOLS:
                reason = pre_edit(ctx)
            elif tool in SHELL_TOOLS:
                reason = pre_shell(ctx)
            out = deny(ctx, reason) if reason else None
        elif name == "PostToolUse":
            on_user_reply_tool(ctx)
        elif name == "UserPromptSubmit":
            on_prompt(ctx)
        elif name == "SessionStart":
            out = on_session_start(ctx)
        elif name == "PreCompact":
            forget_loaded(ctx)
        elif name == "Stop":
            out = on_stop(ctx)
    finally:
        session.save()
    return out


# ---------------------------------------------------------------- report

def report() -> None:
    path = STATE_DIR / "skill-use.jsonl"
    if not path.exists():
        print("No usage recorded yet.")
        return
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    for platform in sorted({r["platform"] for r in rows}):
        mine = [r for r in rows if r["platform"] == platform]
        editing = {r["session"] for r in mine if r["kind"] == "first-edit"}
        skipped = {r["session"] for r in mine if r["kind"] == "first-edit" and r.get("skipped")}
        denied = {r["session"] for r in mine if r["kind"] == "deny"}
        loads: dict = {}
        for r in mine:
            if r["kind"] == "skill":
                loads[r["skill"]] = loads.get(r["skill"], 0) + 1
        print(f"{platform}: {len({r['session'] for r in mine})} sessions, {len(editing)} edited source")
        print(f"  first source edit made with a work skill loaded: {len(editing - skipped)} of {len(editing)}")
        print(f"  sessions with at least one denial: {len(denied)}; denials: {sum(r['kind'] == 'deny' for r in mine)}")
        print(f"  end-of-turn review reminders: {sum(r['kind'] == 'stop-reminder' for r in mine)}")
        print("  skill loads: " + ", ".join(f"{k} {v}" for k, v in sorted(loads.items(), key=lambda kv: -kv[1])))


def main() -> None:
    args = sys.argv[1:]
    if "--report" in args:
        report()
        return
    platform = "unknown"
    try:
        if "--platform" in args:
            platform = args[args.index("--platform") + 1]
        event = json.load(sys.stdin)
        out = handle(platform, event)
        if out:
            print(json.dumps(out))
    except Exception as exc:  # fail open: a broken hook must never block work
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            with open(STATE_DIR / "errors.log", "a") as fh:
                fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {platform} {type(exc).__name__}: {exc}\n")
        except OSError:
            pass
    sys.exit(0)


if __name__ == "__main__":
    main()
