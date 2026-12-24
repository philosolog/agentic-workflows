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
        self.assertEqual([p.name for p in skills],
                         sorted(self.STAGES))
        for skill in skills:
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            meta = frontmatter(text)
            self.assertEqual(meta["name"], skill.name)
            self.assertTrue(meta["description"])
            self.assertEqual(meta["disable-model-invocation"], "true", "workflows are opt-in")
            refs = re.findall(r"\$\{CLAUDE_SKILL_DIR\}/([^`\"\s]+)", text)
            self.assertTrue(refs)
            for ref in refs:
                self.assertTrue((skill / ref).resolve().exists(), f"{skill.name}: {ref} missing")
            self.assertLess(len(text.splitlines()), 40, "entry points stay thin")

    STAGES = {
        "paper": ["1. Locate", "2. Position", "3. Establish evidence", "4. Draft", "5. Audit"],
        "scientific-writing": ["1. Scope", "2. Revise", "3. Proofread"],
        "commit-writing": ["1. Identify", "2. Group", "3. Draft"],
        "tmux": ["1. Bind", "2. Observe", "3. Act", "4. Verify"],
        "uv": ["1. Classify", "2. Prepare", "3. Run", "4. Review"],
        "scientific-poster": ["1. Brief", "2. Evidence", "3. Compose", "4. Review", "5. Checkpoint"],
        "scientific-presentation": ["1. Brief", "2. Evidence", "3. Compose", "4. Review", "5. Checkpoint"],
        "exam-grader": ["1. Set up", "2. Attempt", "3. Transcribe", "4. Grade", "5. Review",
                        "6. Schedule", "7. Checkpoint"],
        "numerical-experiment": ["1. Intake", "2. Plan", "3. Smoke test", "4. Run and resume",
                                 "5. Review", "6. Checkpoint"],
        "repository-checkpoint": ["1. Scope", "2. Inspect", "3. Verify",
                                  "4. Publish (only if authorized)", "5. Report"],
        "research-writeup": ["1. Scope", "2. Claims", "3. Outline", "4. Draft", "5. Review",
                             "6. Checkpoint"],
    }

    # The checkpoint workflow's stages are short prose, not the Inputs/Output/Advance form.
    SHORT_FORM = {"repository-checkpoint"}

    def test_workflow_stages_state_inputs_outputs_and_checks(self):
        workflows = sorted(p.stem for p in (ROOT / "workflows").glob("*.md"))
        self.assertEqual(workflows, sorted(self.STAGES))
        for name, expected in self.STAGES.items():
            text = (ROOT / "workflows" / f"{name}.md").read_text(encoding="utf-8")
            stages = re.split(r"^## ", text, flags=re.M)[1:]
            self.assertTrue(stages, name)
            if expected is not None:
                self.assertEqual([s.split("\n")[0] for s in stages], expected)
            if name in self.SHORT_FORM:
                continue
            for stage in stages:
                head = stage.split("\n")[0]
                for label in ("**Inputs.**", "**Output.**", "**Advance when**"):
                    self.assertIn(label, stage, f"{name}: {head} lacks {label}")

    def test_every_skill_has_a_workflow(self):
        for skill in (p for p in SKILLS.iterdir() if p.is_dir()):
            self.assertTrue((ROOT / "workflows" / f"{skill.name}.md").exists(), skill.name)

    def test_relative_links_resolve(self):
        for md in list(ROOT.glob("*.md")) + list(ROOT.glob("*/*.md")):
            for target in re.findall(r"\]\(([^)#:]+)\)", md.read_text(encoding="utf-8")):
                self.assertTrue((md.parent / target).exists(), f"{md.name}: broken link {target}")

    def test_mcp_servers(self):
        servers = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        uci = servers["uci-soc"]
        self.assertEqual(uci["command"], "uvx")
        source = uci["args"][uci["args"].index("--from") + 1]
        self.assertTrue(source.startswith("git+https://github.com/philosolog/uci-soc-mcp@"), source)
        self.assertRegex(source, r"@[0-9a-f]{40}$", "pin a commit: a branch can change under you")
        self.assertEqual(uci["args"][-1], "uci-soc-mcp")

    def test_plugin_manifest(self):
        manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "agentic-workflows")
        self.assertTrue((ROOT / manifest["skills"]).is_dir())


if __name__ == "__main__":
    unittest.main()
