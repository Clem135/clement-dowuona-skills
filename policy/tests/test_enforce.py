"""Tests for policy/enforce.py, driven the way each tool drives it: one JSON event on stdin.

Run:  python3 -m unittest discover -s policy/tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

POLICY_DIR = Path(__file__).resolve().parents[1]
ENFORCE = POLICY_DIR / "enforce.py"
REAL_SKILLS = Path(os.environ.get("AGENT_SKILLS_DIR") or POLICY_DIR.parent / "skills")


class Harness(unittest.TestCase):
    platform = "claude"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="enforce-test-")).resolve()
        self.repo = self.tmp / "repo"
        (self.repo / ".git").mkdir(parents=True)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "cart.ts").write_text("export const total = 1;\n")
        policy = json.loads((POLICY_DIR / "skill-policy.json").read_text())
        policy["scratch_dirs"] = []          # the test repo itself lives in a temp folder
        policy["edit_skills"]["owner-only"] = "review"
        (self.tmp / "policy.json").write_text(json.dumps(policy))
        skills = self.tmp / "skills"         # the real skills, plus one only the user may start
        skills.mkdir()
        for folder in REAL_SKILLS.iterdir():
            if (folder / "SKILL.md").is_file():
                (skills / folder.name).symlink_to(folder)
        (skills / "owner-only").mkdir()
        (skills / "owner-only" / "SKILL.md").write_text(
            "---\nname: owner-only\ndescription: x\ndisable-model-invocation: true\n---\n")
        self.env = dict(os.environ, AGENT_SKILLS_STATE=str(self.tmp / "state"),
                        AGENT_SKILLS_POLICY=str(self.tmp / "policy.json"), AGENT_SKILLS_DIR=str(skills))
        self.env.pop("TMPDIR", None)
        self.session = "s1"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def send(self, event, **fields):
        payload = {"session_id": self.session, "cwd": str(self.repo), "hook_event_name": event}
        payload.update(fields)
        run = subprocess.run([sys.executable, str(ENFORCE), "--platform", self.platform],
                             input=json.dumps(payload), capture_output=True, text=True, env=self.env)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, "")
        return json.loads(run.stdout) if run.stdout.strip() else None

    def tool(self, name, tool_input):
        return self.send("PreToolUse", tool_name=name, tool_input=tool_input)

    def prompt(self, text="do the thing"):
        return self.send("UserPromptSubmit", prompt=text)

    def skill(self, name):
        return self.tool("Skill", {"skill": name})

    def edit(self, path="src/cart.ts", old="export const total = 1;", new="export const total = 2;"):
        return self.tool("Edit", {"file_path": path, "old_string": old, "new_string": new})

    def shell(self, command):
        return self.tool("Bash", {"command": command})

    def write(self, path, content="x"):
        return self.tool("Write", {"file_path": path, "content": content})

    def make(self, path, content="x\n"):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def stop(self, **fields):
        return self.send("Stop", **fields)

    def assertDenied(self, out, containing=""):
        self.assertIsNotNone(out, "expected a denial, the call was allowed")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn(containing, out["hookSpecificOutput"]["permissionDecisionReason"])

    def errors(self):
        log = self.tmp / "state" / "errors.log"
        return log.read_text() if log.exists() else ""


class EditGate(Harness):
    def test_source_edit_without_a_skill_is_denied(self):
        self.prompt()
        out = self.edit()
        self.assertDenied(out, "no work skill is loaded")
        self.assertNotIn("decision", out)            # Claude gets only the hookSpecificOutput form

    def test_docs_config_and_styling_are_not_gated(self):
        self.prompt()
        for path in ("README.md", "package.json", "src/app.css", "tsconfig.json", "vite.config.ts"):
            self.assertIsNone(self.tool("Write", {"file_path": path, "content": "x"}), path)

    def test_generated_and_dependency_folders_are_not_gated(self):
        self.prompt()
        for path in ("dist/app.js", "node_modules/x/index.js"):
            self.assertIsNone(self.tool("Write", {"file_path": path, "content": "x"}), path)

    def test_loading_tdd_allows_the_edit(self):
        self.prompt()
        self.assertIsNone(self.skill("tdd"))
        self.assertIsNone(self.edit())
        self.assertIsNone(self.tool("Write", {"file_path": "src/cart.test.ts", "content": "test"}))

    def test_plugin_namespaced_skill_counts(self):
        self.prompt()
        self.skill("mattpocock-skills:tdd")
        self.assertIsNone(self.edit())

    def test_unrelated_skill_does_not_unlock_edits(self):
        self.prompt()
        self.skill("research")
        self.skill("some-plugin:not-ours")
        self.assertDenied(self.edit())

    def test_a_skill_marked_user_only_counts_only_when_the_user_types_it(self):
        self.prompt()
        self.skill("owner-only")                      # the model cannot start this one itself
        self.assertDenied(self.edit())
        self.prompt("/owner-only the checkout ticket")
        self.assertIsNone(self.edit())

    def test_the_agent_can_start_the_build_skills_itself(self):
        for name in ("implement", "implement-spec"):
            self.session = "build-" + name
            self.prompt("build ticket 12")
            self.skill(name)
            self.assertIsNone(self.edit(), name)

    def test_a_styling_change_goes_through_evidence_and_still_gets_reviewed(self):
        self.prompt("make the hero heading bigger")
        self.skill("evidence-driven-testing")
        self.assertIsNone(self.edit())
        self.assertEqual(self.stop()["decision"], "block")
        self.prompt("now add a discount rule")       # the evidence skill does not cover later logic work
        self.assertDenied(self.edit(), "no work skill")

    def test_planning_skills_do_not_unlock_edits(self):
        self.prompt("I want subscriptions in the app")
        for name in ("grill-with-docs", "to-spec", "to-tickets", "wayfinder", "triage", "retro"):
            self.skill(name)
        self.assertDenied(self.edit())

    def test_file_outside_any_project_is_not_gated(self):
        outside = self.tmp / "elsewhere" / "scratch.py"
        outside.parent.mkdir()
        self.prompt()
        self.assertIsNone(self.tool("Write", {"file_path": str(outside), "content": "print(1)"}))

    def test_file_in_another_git_repo_is_gated(self):
        other = self.tmp / "other"
        (other / ".git").mkdir(parents=True)
        self.prompt()
        self.assertDenied(self.tool("Write", {"file_path": str(other / "main.go"), "content": "package main"}))

    def test_skip_phrase_from_the_user_lifts_the_gates_for_that_turn(self):
        self.prompt("tiny tweak, skip skills")
        self.assertIsNone(self.edit())
        self.assertIsNone(self.shell("git commit -m tweak"))
        self.assertIsNone(self.stop())
        self.prompt("and another change")
        self.assertDenied(self.edit())

    def test_prototype_covers_only_the_turn_it_was_loaded_in(self):
        self.prompt()
        self.skill("prototype")
        self.assertIsNone(self.write("src/cart-prototype.ts"))
        self.assertIsNone(self.stop())                # throwaway code gets no review reminder
        self.prompt("keep going")
        self.assertDenied(self.edit())

    def test_prototype_does_not_excuse_edits_to_existing_product_code(self):
        self.prompt()
        self.skill("prototype")
        self.assertIsNone(self.edit())
        self.assertEqual(self.stop()["decision"], "block")

    def test_shell_writes_to_source_are_gated_too(self):
        self.prompt()
        self.assertDenied(self.shell("echo 'x' > src/cart.ts"))
        self.assertDenied(self.shell("sed -i '' 's/1/2/' src/cart.ts"))
        self.assertDenied(self.shell("echo x | tee src/new.ts"))
        self.assertDenied(self.shell("cat > src/new.py <<'EOF'\nprint(1)\nEOF"))
        self.assertIsNone(self.shell("npm test > out.log 2>&1"))
        self.assertIsNone(self.shell("sed -n '1,5p' src/cart.ts"))
        self.skill("tdd")
        self.assertIsNone(self.shell("echo 'x' > src/cart.ts"))


class DiagnosisIsNotPermissionToFix(Harness):
    def test_product_code_is_locked_to_tagged_instrumentation(self):
        self.prompt("checkout total is wrong")
        self.skill("diagnosing-bugs")
        self.assertDenied(self.edit(), "not permission to fix")
        self.assertIsNone(self.edit(new="export const total = 1;\nconsole.log('[DEBUG-a4f2]', total);"))
        self.assertIsNone(self.tool("Write", {"file_path": "src/cart.repro.test.ts", "content": "test"}))
        self.assertIsNone(self.tool("Write", {"file_path": "scripts/repro.sh", "content": "#!/bin/sh"}))
        self.assertIsNone(self.stop())                # a diagnosis turn ends with the report, not a review

    def test_loading_tdd_in_the_same_turn_does_not_unlock_the_fix(self):
        self.prompt("checkout total is wrong")
        self.skill("diagnosing-bugs")
        self.skill("tdd")
        self.assertDenied(self.edit(), "not permission to fix")

    def test_fix_proceeds_through_tdd_after_the_user_replies(self):
        self.prompt("checkout total is wrong")
        self.skill("diagnosing-bugs")
        self.prompt("diagnosis looks right, go ahead")
        self.assertDenied(self.edit(), "investigation only")
        self.skill("diagnosing-bugs")                 # re-reading the skill must not re-lock
        self.skill("tdd")
        self.assertIsNone(self.edit())

    def test_removing_instrumentation_is_allowed(self):
        self.prompt("it crashes")
        self.skill("diagnosing-bugs")
        self.assertIsNone(self.edit(old="console.log('[DEBUG-a4f2]', total);\nconst a = 1;", new="const a = 1;"))

    def test_user_can_ask_for_the_fix_without_a_review(self):
        self.prompt("diagnose this and fix without review")
        self.skill("diagnosing-bugs")
        self.skill("tdd")
        self.assertIsNone(self.edit())

    def test_a_second_bug_later_in_the_session_locks_again(self):
        self.prompt("bug one")
        self.skill("diagnosing-bugs")
        self.prompt("ok fix it")
        self.skill("tdd")
        self.assertIsNone(self.edit())
        self.prompt("now there is another bug")
        self.skill("diagnosing-bugs")
        self.assertDenied(self.edit(), "not permission to fix")


class GitAndReviewGates(Harness):
    def test_git_commands_need_git_workflow(self):
        self.prompt()
        for command in ("git commit -m x", "git -C . push origin HEAD", "FOO=1 git merge main", "git rebase main",
                        "git tag v1.0.0", "gh pr create --fill", "cd repo && git push", "bash -lc 'git push'"):
            self.assertDenied(self.shell(command), "git-workflow")
        self.skill("git-workflow")
        self.assertIsNone(self.shell("git commit -m x"))

    def test_read_only_and_in_progress_git_commands_pass(self):
        self.prompt()
        for command in ("git status", "git log --oneline", "git merge-base HEAD main", "git diff", "git tag -l",
                        "git rebase --continue", "git merge --abort", "gh pr view 12", "git stash",
                        "echo 'remember to git push later'",
                        "cat > notes.md <<'EOF'\nthen run git push\nEOF"):
            self.assertIsNone(self.shell(command), command)

    def test_words_inside_a_commit_message_do_not_trigger_the_push_gate(self):
        self.prompt()
        self.skill("tdd")
        self.edit()
        self.skill("git-workflow")
        self.assertIsNone(self.shell("git commit -m 'fix total; git push comes later'"))

    def test_push_needs_code_review_after_source_edits(self):
        self.prompt()
        self.skill("tdd")
        self.edit()
        self.skill("git-workflow")
        self.assertIsNone(self.shell("git commit -m x"))
        self.assertDenied(self.shell("git push"), "code-review")
        self.assertDenied(self.shell("gh pr create --fill"), "code-review")
        self.skill("code-review")
        self.assertIsNone(self.edit())                # a repair in the review's own turn
        self.assertIsNone(self.shell("git push"))
        self.prompt("one more change")
        self.edit()
        self.assertDenied(self.shell("git push"), "code-review")

    def test_push_with_no_source_edits_needs_no_review(self):
        self.prompt()
        self.skill("git-workflow")
        self.tool("Write", {"file_path": "README.md", "content": "docs"})
        self.assertIsNone(self.shell("git push"))


class StopReminder(Harness):
    def test_reminds_once_per_turn_after_product_edits(self):
        self.prompt()
        self.skill("tdd")
        self.edit()
        out = self.stop()
        self.assertEqual(out["decision"], "block")
        self.assertIn("simplify", out["reason"])
        self.assertIsNone(self.stop())
        self.assertIsNone(self.stop(stop_hook_active=True))

    def test_never_blocks_when_the_tool_says_a_stop_hook_is_already_active(self):
        self.prompt()
        self.skill("tdd")
        self.edit()
        self.assertIsNone(self.stop(stop_hook_active=True))

    def test_silent_after_review_or_without_product_edits(self):
        self.prompt()
        self.skill("tdd")
        self.tool("Write", {"file_path": "src/cart.test.ts", "content": "test"})
        self.assertIsNone(self.stop())                # test-only turn (waiting on a red, or on the user)
        self.edit()
        self.skill("simplify")
        self.skill("code-review")
        self.assertIsNone(self.stop())
        self.prompt("thanks")
        self.assertIsNone(self.stop())                # nothing edited this turn


class SessionEvents(Harness):
    def test_session_start_adds_context(self):
        out = self.send("SessionStart", source="startup")
        self.assertIn("Skill policy is active", out["hookSpecificOutput"]["additionalContext"])

    def test_claude_keeps_loaded_skills_across_compaction(self):
        self.prompt()
        self.skill("tdd")
        self.send("SessionStart", source="compact")
        self.assertIsNone(self.edit())

    def test_clear_starts_over(self):
        self.prompt()
        self.skill("tdd")
        self.send("SessionStart", source="clear")
        self.assertDenied(self.edit())

    def test_sessions_do_not_share_state(self):
        self.prompt()
        self.skill("tdd")
        self.session = "s2"
        self.prompt()
        self.assertDenied(self.edit())

    def test_bad_input_and_unknown_events_fail_open(self):
        run = subprocess.run([sys.executable, str(ENFORCE), "--platform", "claude"],
                             input="not json", capture_output=True, text=True, env=self.env)
        self.assertEqual((run.returncode, run.stdout), (0, ""))
        self.assertIn("JSONDecodeError", self.errors())
        self.assertIsNone(self.send("Notification"))
        self.assertIsNone(self.tool("Read", {"file_path": "src/cart.ts"}))
        self.assertIsNone(self.tool("Edit", {}))

    def test_report_summarises_the_log(self):
        self.prompt()
        self.edit()
        self.skill("tdd")
        self.edit()
        run = subprocess.run([sys.executable, str(ENFORCE), "--report"], capture_output=True, text=True, env=self.env)
        self.assertIn("claude: 1 sessions, 1 edited source", run.stdout)
        self.assertIn("denials: 1", run.stdout)
        self.assertIn("tdd 1", run.stdout)


class Factory(Harness):
    platform = "factory"
    PATCH = "*** Begin Patch\n*** Update File: src/cart.ts\n@@\n-export const total = 1;\n+{added}\n*** End Patch"

    def shell(self, command):
        return self.tool("Execute", {"command": command, "summary": "run", "riskLevel": "low"})

    def test_create_and_edit_use_droid_field_names(self):
        self.prompt()
        out = self.tool("Create", {"file_path": "src/new.ts", "content": "export {}"})
        self.assertDenied(out)
        self.assertEqual(out["decision"], "block")    # Droid also reads the older top-level form
        self.assertDenied(self.tool("Edit", {"file_path": "src/cart.ts", "old_str": "1", "new_str": "2"}))
        self.skill("tdd")
        self.assertIsNone(self.tool("Create", {"file_path": "src/new.ts", "content": "export {}"}))

    def test_apply_patch_paths_are_read_from_the_patch(self):
        self.prompt()
        patch = {"input": self.PATCH.format(added="export const total = 2;")}
        self.assertDenied(self.tool("ApplyPatch", patch))
        docs = {"input": "*** Begin Patch\n*** Add File: docs/notes.md\n+hello\n*** End Patch"}
        self.assertIsNone(self.tool("ApplyPatch", docs))
        self.skill("tdd")
        self.assertIsNone(self.tool("ApplyPatch", patch))

    def test_diagnosis_lock_reads_patch_additions(self):
        self.prompt("it is broken")
        self.skill("diagnosing-bugs")
        self.assertDenied(self.tool("ApplyPatch", {"input": self.PATCH.format(added="export const total = 2;")}))
        tagged = ("*** Begin Patch\n*** Update File: src/cart.ts\n@@\n export const total = 1;\n"
                  "+console.log('[DEBUG-9c1e]', total);\n*** End Patch")
        self.assertIsNone(self.tool("ApplyPatch", {"input": tagged}))
        new_file = {"input": "*** Begin Patch\n*** Add File: scripts/repro.py\n+print(1)\n*** End Patch"}
        self.assertIsNone(self.tool("ApplyPatch", new_file))

    def test_execute_is_gated_like_a_shell(self):
        self.prompt()
        self.assertDenied(self.shell("git push"), "git-workflow")

    def test_compaction_forgets_loaded_skills(self):
        self.prompt()
        self.skill("tdd")
        self.send("PreCompact", trigger="auto")
        self.assertDenied(self.edit())


class Codex(Harness):
    platform = "codex"
    PATCH = "*** Begin Patch\n*** Update File: src/cart.ts\n@@\n-export const total = 1;\n+export const total = 2;\n*** End Patch"

    def patch(self):
        return self.tool("apply_patch", {"command": self.PATCH})

    def test_apply_patch_is_gated(self):
        self.prompt()
        out = self.patch()
        self.assertDenied(out)
        self.assertNotIn("decision", out)

    def test_reading_a_skill_file_counts_as_loading_it(self):
        self.prompt()
        self.shell("cat /Users/someone/.agents/skills/tdd/SKILL.md")
        self.assertIsNone(self.patch())

    def test_dollar_mention_counts_as_loading(self):
        self.prompt("use $tdd to add the discount rule")
        self.assertIsNone(self.patch())

    def test_reading_an_unknown_skill_file_does_not_count(self):
        self.prompt()
        self.shell("cat skills/not-a-real-skill/SKILL.md")
        self.assertDenied(self.patch())

    def test_argv_style_commands_and_patches_through_the_shell(self):
        self.prompt()
        self.assertDenied(self.tool("Bash", {"command": ["bash", "-lc", "git push origin HEAD"]}), "git-workflow")
        self.assertDenied(self.shell("apply_patch <<'EOF'\n" + self.PATCH + "\nEOF"))

    def test_stop_reminder_uses_the_block_form(self):
        self.prompt("use $tdd")
        self.patch()
        self.assertEqual(self.stop()["decision"], "block")


class WhatCountsAsSource(Harness):
    def test_config_files_in_any_spelling_are_not_gated(self):
        self.prompt()
        for path in ("next.config.ts", "eslint.config.ts", ".eslintrc.js", "jest.config.cjs",
                     "webpack.config.ts", "playwright.config.js", "vitest.config.js", "setup.py"):
            self.assertIsNone(self.write(path), path)

    def test_generated_folder_names_inside_source_are_still_code(self):
        self.prompt()
        self.assertDenied(self.write("src/commands/build/index.ts"))
        self.assertDenied(self.write("src/coverage/policy.mts"))
        self.assertIsNone(self.write("packages/ui/dist/index.js"))

    def test_folder_names_above_the_project_do_not_change_the_answer(self):
        for parent in ("build", "test", "vendor"):
            repo = self.tmp / parent / "proj"
            (repo / ".git").mkdir(parents=True)
            (repo / "main.py").write_text("x = 1\n")
            self.session = "above-" + parent
            self.prompt("it is broken")
            self.assertDenied(self.write(str(repo / "main.py")), "no work skill")
            self.skill("diagnosing-bugs")
            self.assertDenied(self.edit(str(repo / "main.py"), "x = 1", "x = 2"), "not permission to fix")

    def test_test_files_are_recognised_across_languages(self):
        paths = ("spec/models/cart_spec.rb", "shop/tests.py", "MyAppTests/CartTests.swift", "src/cart.cy.ts",
                 "src/CartTest.java", "tests/conftest.py", "src/cart-test.js")
        for path in paths:
            self.make(path)
        self.prompt("it is broken")
        self.skill("diagnosing-bugs")
        for path in paths:                            # under the lock only tests may be rewritten
            self.assertIsNone(self.write(path), path)
        self.make("src/contests/ranking.ts")          # "contests" is a domain word, not a test folder
        self.assertDenied(self.write("src/contests/ranking.ts"))

    def test_test_only_edits_do_not_ask_for_a_review(self):
        self.make("spec/cart_spec.rb")
        self.prompt()
        self.skill("tdd")
        self.write("spec/cart_spec.rb")
        self.assertIsNone(self.stop())


class ShellParsing(Harness):
    def test_scratch_writes_outside_the_project_are_not_gated(self):
        self.prompt()
        for command in ("cd /tmp && cat > probe.py <<'EOF'\nprint(1)\nEOF", "cd /tmp/spike && echo x > index.js",
                        'TMP=$(mktemp -d) && cat > "$TMP/check.ts" <<EOF\nx\nEOF', "cd \"$DIR\" && echo x > a.ts",
                        "sed -i '' 's/index.js/index.ts/' package.json", "sed -i -e 's/a.ts/b.ts/' README.md",
                        "cp src/cart.ts /tmp/cart-backup.ts"):
            self.assertIsNone(self.shell(command), command)

    def test_cd_into_the_project_is_followed(self):
        self.prompt()
        self.assertDenied(self.shell("cd src && echo x > cart.ts"))
        self.assertDenied(self.shell("cd /tmp && cd %s && echo x > src/cart.ts" % self.repo))

    def test_other_ways_of_writing_source_are_gated(self):
        self.prompt()
        for command in ("perl -pi -e 's/1/2/' src/cart.ts", "sed -i.bak -e 's/1/2/' src/cart.ts",
                        "cp /tmp/template.ts src/new.ts", "mv src/cart.ts src/basket.ts",
                        "git mv src/cart.ts src/basket.ts", "# regenerate\necho x > src/cart.ts"):
            self.assertDenied(self.shell(command), "no work skill")

    def test_comments_and_control_flow_do_not_hide_git_commands(self):
        self.prompt()
        for command in ("# commit\ngit add -A\ngit commit -m x\ngit push",
                        "git add -A  # stage\ngit commit -m x && git push",
                        "# don't forget to stage\ngit add -A\ngit commit -m x",
                        "git status # it's fine\ngit push",
                        "if ! git diff --quiet; then git commit -am wip; fi",
                        "for b in a b; do git push origin $b; done",
                        "gh -R owner/repo pr create --fill"):
            self.assertDenied(self.shell(command), "git-workflow")

    def test_quoted_text_is_never_mistaken_for_a_command(self):
        self.prompt()
        self.skill("git-workflow")
        self.skill("tdd")
        self.edit()                                   # unreviewed work: a real push would be denied
        for command in ("git commit -m \"$(cat <<'EOF'\nDon't push yet; git push comes later\n\n# not a comment\nEOF\n)\"",
                        "git commit -m 'multi\nline # message\ngit push'",
                        "echo \"it's fine # really\" && git status",
                        "git log --grep='git push' | head -3"):
            self.assertIsNone(self.shell(command), command)
        self.assertDenied(self.shell("git commit -m 'x' # then\ngit push"), "code-review")


class DiagnosisDetails(Harness):
    def test_repro_scripts_can_be_iterated_on(self):
        self.prompt("it is broken")
        self.skill("diagnosing-bugs")
        self.assertIsNone(self.write("scripts/repro.sh", "#!/bin/sh"))
        self.make("scripts/repro.sh")
        self.assertIsNone(self.write("scripts/repro.sh", "#!/bin/sh\nset -e"))
        self.assertIsNone(self.shell("cat > scripts/repro.sh <<'EOF'\n#!/bin/sh\nEOF"))
        self.assertIsNone(self.stop())
        self.prompt("try another angle")
        self.assertIsNone(self.write("scripts/repro.sh", "#!/bin/sh\nset -ex"))

    def test_an_answered_question_or_approved_plan_counts_as_the_review(self):
        for tool in ("AskUserQuestion", "ExitPlanMode"):
            self.session = "reply-" + tool
            self.prompt("it is broken")
            self.skill("diagnosing-bugs")
            self.skill("tdd")
            self.assertDenied(self.edit())
            self.send("PostToolUse", tool_name=tool, tool_input={}, tool_response={})
            self.assertIsNone(self.edit())

    def test_other_tool_results_do_not_release_the_lock(self):
        self.prompt("it is broken")
        self.skill("diagnosing-bugs")
        self.send("PostToolUse", tool_name="Bash", tool_input={"command": "ls"}, tool_response={})
        self.assertDenied(self.edit())

    def test_a_subagent_loading_the_skill_does_not_lock_the_main_agent(self):
        self.prompt()
        self.skill("tdd")
        self.send("PreToolUse", tool_name="Skill", tool_input={"skill": "diagnosing-bugs"}, agent_id="sub-1")
        self.assertIsNone(self.edit())

    def test_a_fix_hidden_beside_a_debug_line_is_not_instrumentation(self):
        self.prompt("it is broken")
        self.skill("diagnosing-bugs")
        mixed = "export const total = 2;\nconsole.log('[DEBUG-a4f2]', total);"
        self.assertDenied(self.edit(new=mixed), "not permission to fix")

    def test_replacing_a_debug_line_with_the_fix_still_gets_reviewed(self):
        self.prompt("it is broken")
        self.skill("diagnosing-bugs")
        self.prompt("go ahead")
        self.skill("tdd")
        self.skill("git-workflow")
        self.assertIsNone(self.edit(old="console.log('[DEBUG-a4f2]', total);", new="export const total = 2;"))
        self.assertDenied(self.shell("git push"), "code-review")
        self.assertEqual(self.stop()["decision"], "block")

    def test_merely_mentioning_a_skill_file_is_not_loading_it(self):
        self.prompt()
        self.skill("tdd")
        self.shell("git diff --stat skills/diagnosing-bugs/SKILL.md")
        self.assertIsNone(self.edit())                # no diagnosis lock appeared
        self.session = "s-mention"
        self.prompt()
        self.shell("cat skills/tdd/SKILL.md")
        self.assertDenied(self.edit())                # on Claude and Factory a skill loads through the Skill tool


class UserPhrases(Harness):
    def test_negated_phrases_do_not_lift_anything(self):
        self.prompt("Do not skip skills this time, and don't fix without review.")
        self.assertDenied(self.edit())
        self.skill("diagnosing-bugs")
        self.skill("tdd")
        self.assertDenied(self.edit(), "not permission to fix")

    def test_a_negation_in_an_earlier_clause_does_not_cancel_the_phrase(self):
        self.prompt("this is not a big change, skip skills")
        self.assertIsNone(self.edit())


class Robustness(Harness):
    def test_odd_inputs_never_block_or_crash(self):
        self.prompt()
        self.assertIsNone(self.skill("x" * 400))
        self.assertIsNone(self.tool("MultiEdit", {"file_path": "README.md", "edits": ["bad", 3]}))
        self.assertIsNone(self.tool("Bash", {"command": None}))
        self.assertIsNone(self.tool("Bash", {"command": "echo 'unbalanced"}))
        run = subprocess.run([sys.executable, str(ENFORCE), "--platform"], input="{}", capture_output=True,
                             text=True, env=self.env)
        self.assertEqual((run.returncode, run.stdout), (0, ""))

    def test_wizard_does_not_excuse_later_product_edits_in_the_same_turn(self):
        self.prompt()
        self.skill("tdd")
        self.skill("wizard")
        self.assertIsNone(self.write("scripts/setup-wizard.sh"))
        self.assertIsNone(self.stop())
        self.assertIsNone(self.edit())
        self.assertEqual(self.stop()["decision"], "block")


class CodexDetails(Harness):
    platform = "codex"
    PATCH = Codex.PATCH

    def patch(self):
        return self.tool("apply_patch", {"command": self.PATCH})

    def test_reading_after_cd_counts_and_user_only_skills_do_not(self):
        self.prompt()
        self.shell("wc -l /Users/someone/.agents/skills/tdd/SKILL.md")
        self.shell("cat /Users/someone/.agents/skills/owner-only/SKILL.md")
        self.assertDenied(self.patch())
        self.shell("cd /Users/someone/.agents/skills/tdd && sed -n '1,200p' SKILL.md")
        self.assertIsNone(self.patch())

    def test_cmd_and_workdir_fields_are_understood(self):
        self.prompt()
        self.assertDenied(self.tool("exec_command", {"cmd": "git push"}), "git-workflow")
        self.assertDenied(self.tool("exec_command", {"cmd": "echo x > cart.ts", "workdir": str(self.repo / "src")}))


class ProjectContext(Harness):
    """A project's own rules and skills reach every tool, whichever tool's folder they were written in."""

    def start(self, **fields):
        return self.send("SessionStart", source="startup", **fields)["hookSpecificOutput"]["additionalContext"]

    def test_claude_is_given_the_projects_agents_file(self):
        self.make("agents.md", "Use Node 18 for this project.\n")
        self.assertIn("Use Node 18 for this project.", self.start())

    def test_tools_that_read_the_agents_file_themselves_are_not_given_it_twice(self):
        self.make("AGENTS.md", "Use Node 18 for this project.\n")
        for platform in ("factory", "codex"):
            self.platform = platform
            self.assertNotIn("Node 18", self.start(), platform)

    def test_a_project_with_its_own_claude_file_is_left_alone(self):
        self.make("AGENTS.md", "Use Node 18 for this project.\n")
        for own in ("CLAUDE.md", ".claude/CLAUDE.md"):
            self.make(own, "See the agents file.\n")
            self.assertNotIn("Node 18", self.start(), own)
            (self.repo / own).unlink()

    def project_skill(self, folder, name, header="description: Check the app by hand."):
        self.make("%s/%s/SKILL.md" % (folder, name), "---\nname: %s\n%s\n---\n\nBody.\n" % (name, header))

    def test_claude_is_told_about_project_skills_kept_in_another_tools_folder(self):
        self.project_skill(".factory/skills", "qa",
                           "description: >\n  Run scoped manual QA for this app\n  using its desktop adapter.")
        context = self.start()
        self.assertIn("qa: Run scoped manual QA for this app using its desktop adapter.", context)
        self.assertIn(str(self.repo / ".factory/skills/qa/SKILL.md"), context)

    def test_each_tool_hears_only_about_skills_it_does_not_list_itself(self):
        self.project_skill(".factory/skills", "qa")
        self.project_skill(".claude/skills", "release")
        self.project_skill(".agents/skills", "seed-data")
        told = {}
        for platform in ("claude", "factory", "codex"):
            self.platform = platform
            context = self.start()
            told[platform] = [name for name in ("qa", "release", "seed-data") if "- %s:" % name in context]
        self.assertEqual(told, {"claude": ["qa", "seed-data"], "factory": [], "codex": ["qa", "release"]})

    def test_a_skill_is_named_once_and_not_at_all_when_the_tool_already_lists_it(self):
        self.project_skill(".factory/skills", "qa")
        self.project_skill(".agents/skills", "qa")
        self.assertEqual(self.start().count("- qa:"), 1)
        self.project_skill(".claude/skills", "qa")
        self.assertNotIn("- qa:", self.start())

    def test_a_project_skill_only_the_user_may_start_is_not_offered(self):
        self.project_skill(".factory/skills", "deploy", "description: Ship it.\ndisable-model-invocation: true")
        self.assertNotIn("deploy", self.start())

    def test_a_long_agents_file_is_cut_short_with_a_pointer_to_the_rest(self):
        self.make("AGENTS.md", "First rule.\n" + "filler line\n" * 5000 + "Last rule.\n")
        context = self.start()
        self.assertIn("First rule.", context)
        self.assertNotIn("Last rule.", context)
        self.assertLess(len(context), 10000)
        self.assertIn("Read the rest of %s" % (self.repo / "AGENTS.md"), context)

    def test_many_project_skills_and_a_long_agents_file_still_fit_the_size_limit(self):
        self.make("AGENTS.md", "First rule.\n" + "filler line\n" * 5000)
        for number in range(60):
            self.project_skill(".factory/skills", "skill-%02d" % number, "description: " + "word " * 200)
        context = self.start()
        self.assertLess(len(context), 10000)
        self.assertIn("First rule.", context)
        self.assertIn("- skill-00:", context)
        self.assertNotIn("- skill-59:", context)
        self.assertIn("more under %s" % (self.repo / ".factory/skills"), context)

    def test_a_session_started_in_a_subfolder_still_gets_the_projects_context(self):
        self.make("AGENTS.md", "Use Node 18 for this project.\n")
        self.project_skill(".factory/skills", "qa")
        context = self.start(cwd=str(self.repo / "src"))
        self.assertIn("Node 18", context)
        self.assertIn("- qa:", context)

    def test_a_project_with_nothing_of_its_own_adds_nothing(self):
        self.assertTrue(self.start().endswith("skills loaded in this session."))

    def test_stray_entries_in_a_skills_folder_are_ignored(self):
        self.make(".factory/skills/README.md", "notes\n")
        self.make(".factory/skills/broken/SKILL.md", "no header here\n")
        self.project_skill(".factory/skills", "bare", "license: MIT")
        context = self.start()
        self.assertNotIn("- README", context)
        self.assertNotIn("- broken:", context)
        self.assertIn("- bare:", context)
        self.assertEqual(self.errors(), "")


if __name__ == "__main__":
    unittest.main()
