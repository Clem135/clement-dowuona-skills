"""Checks on the skill set itself: every skill is one an agent can start, and the rules file routes to it."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))


def frontmatter(skill: Path) -> str:
    return (skill / "SKILL.md").read_text().split("---", 2)[1]


class SkillSet(unittest.TestCase):
    def test_no_skill_needs_the_user_to_start_it(self):
        for skill in SKILLS:
            self.assertNotIn("disable-model-invocation: true", frontmatter(skill), skill.name)
            card = skill / "agents" / "openai.yaml"
            if card.exists():
                self.assertNotIn("allow_implicit_invocation: false", card.read_text(), skill.name)

    def test_every_description_says_when_to_use_the_skill(self):
        for skill in SKILLS:
            found = re.search(r"^description:\s*(.+)$", frontmatter(skill), re.M)
            self.assertIsNotNone(found, skill.name)
            self.assertRegex(found.group(1), r"(?i)\buse\b", skill.name)

    def test_the_rules_file_routes_to_every_skill(self):
        rules = (ROOT / "RULES.md").read_text()
        for skill in SKILLS:
            self.assertIn(f"`{skill.name}`", rules, skill.name)

    def test_no_skill_names_an_agent_platform(self):
        for skill in SKILLS:
            text = (skill / "SKILL.md").read_text()
            self.assertIsNone(re.search(r"(?i)\b(factory|droid)\b", text), skill.name)


if __name__ == "__main__":
    unittest.main()
