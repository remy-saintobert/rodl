"""The working rules, skills and subagents of the repository are written once and read by Claude Code and by Codex
(a practice of the repository, no requirement ID): `AGENTS.md` holds the rules, `CLAUDE.md` imports it; skills live
in `.agents/skills`, which `.claude/skills` points at; each subagent of `.agents/agents` has a thin wrapper for each
tool that reads it."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENTS = ROOT / ".agents"


def front(text):
    """The keys of the YAML front matter of a Markdown file, and its body."""
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    assert match, "no front matter"
    keys = dict(line.split(": ", 1) for line in match.group(1).splitlines() if ": " in line)
    return keys, match.group(2)


def test_the_rules_are_agents_md_and_claude_md_imports_them():
    assert (ROOT / "AGENTS.md").is_file()
    lines = [line for line in (ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert "@AGENTS.md" in lines and len(lines) <= 10


def test_skills_are_seen_by_both_tools():
    skills = sorted(p.parent.name for p in (AGENTS / "skills").glob("*/SKILL.md"))
    assert skills
    for name in skills:
        keys, _ = front((AGENTS / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
        assert keys.get("name") == name and keys.get("description")
        assert (ROOT / ".claude/skills" / name / "SKILL.md").samefile(AGENTS / "skills" / name / "SKILL.md")


def test_each_subagent_has_a_wrapper_for_each_tool():
    names = sorted(p.stem for p in (AGENTS / "agents").glob("*.md"))
    assert names == ["code-reviewer", "spec-reviewer"]
    for name in names:
        source = f".agents/agents/{name}.md"
        keys, body = front((ROOT / ".claude/agents" / f"{name}.md").read_text(encoding="utf-8"))
        assert keys.get("name") == name and keys.get("description") and source in body
        codex = (ROOT / ".codex/agents" / f"{name}.toml").read_text(encoding="utf-8")
        assert f'name = "{name}"' in codex and "description = " in codex
        assert re.search(r"developer_instructions = .*" + re.escape(source), codex, re.S)
    assert sorted(p.stem for p in (ROOT / ".claude/agents").glob("*.md")) == names
    assert sorted(p.stem for p in (ROOT / ".codex/agents").glob("*.toml")) == names


def test_no_rule_names_one_tool_alone():
    """The shared files speak of the agent, the skill and the subagent, not of one tool's file or command."""
    for path in [ROOT / "AGENTS.md", *AGENTS.rglob("*.md"), ROOT / "docs/okf/conventions.md"]:
        text = path.read_text(encoding="utf-8")
        assert "CLAUDE.md" not in text, path
        assert not re.search(r"(^|[\s`(])/tdd-review", text), path  # the command of one tool
