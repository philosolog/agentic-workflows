"""Check that the Claude Code entry points stay thin and point at files that exist."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"


def frontmatter(text: str) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert match, "SKILL.md must start with YAML frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


class EntryPointTest(unittest.TestCase):
    def test_skills_reference_existing_playbook_files(self):
        skills = sorted(p for p in SKILLS.iterdir() if p.is_dir())
        self.assertEqual([p.name for p in skills], ["numerical-experiment", "repository-checkpoint"])
        for skill in skills:
            text = (skill / "SKILL.md").read_text()
            meta = frontmatter(text)
            self.assertEqual(meta["name"], skill.name)
            self.assertTrue(meta["description"])
            self.assertEqual(meta["disable-model-invocation"], "true", "workflows are opt-in")
            refs = re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([^`\"\s]+)", text)
            self.assertTrue(refs)
            for ref in refs:
                self.assertTrue((skill / ref).resolve().exists(), f"{skill.name}: {ref} missing")
            self.assertLess(len(text.splitlines()), 40, "entry points stay thin")

    def test_workflow_stages_state_inputs_outputs_and_checks(self):
        text = (ROOT / "workflows" / "numerical-experiment.md").read_text()
        stages = re.split(r"^## ", text, flags=re.M)[1:]
        self.assertEqual([s.split("\n")[0] for s in stages],
                         ["1. Intake", "2. Plan", "3. Smoke test", "4. Run and resume",
                          "5. Review", "6. Checkpoint"])
        for stage in stages:
            for label in ("**Inputs.**", "**Output.**", "**Advance when**"):
                self.assertIn(label, stage)

    def test_relative_links_resolve(self):
        for md in list(ROOT.glob("*.md")) + list(ROOT.glob("*/*.md")):
            for target in re.findall(r"\]\(([^)#:]+)\)", md.read_text()):
                self.assertTrue((md.parent / target).exists(), f"{md.name}: broken link {target}")

    def test_plugin_manifest(self):
        manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(manifest["name"], "agentic-workflows")
        self.assertTrue((ROOT / manifest["skills"]).is_dir())


if __name__ == "__main__":
    unittest.main()
