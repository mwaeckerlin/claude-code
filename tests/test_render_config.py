import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RENDER = ROOT / "files" / "render-config.py"
SETTINGS_TEMPLATE = ROOT / "files" / "settings.json.j2"
MCP_TEMPLATE = ROOT / "files" / "mcp.json.j2"
CLAUDE_TEMPLATE = ROOT / "files" / "CLAUDE.md.j2"


class RenderConfigTests(unittest.TestCase):
    def render(self, template: Path, **extra_env) -> str:
        output = Path(tempfile.mkdtemp()) / template.name.replace(".j2", "")
        env = os.environ.copy()
        env.update(extra_env)
        subprocess.run(
            [os.sys.executable, str(RENDER), str(template), str(output)],
            check=True,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )
        return output.read_text()

    def test_settings_render_default_security_profile(self):
        rendered = json.loads(self.render(SETTINGS_TEMPLATE))
        self.assertEqual(rendered["defaultMode"], "acceptEdits")
        self.assertIn("Bash(git push *)", rendered["permissions"]["deny"])
        self.assertIn("mcp__github__*", rendered["permissions"]["allow"])
        self.assertTrue(rendered["sandbox"]["enabled"])

    def test_settings_override_replaces_full_document(self):
        rendered = json.loads(
            self.render(
                SETTINGS_TEMPLATE,
                CLAUDE_SETTINGS_JSON='{"defaultMode":"plan","permissions":{"allow":["Read"],"deny":[]}}',
            )
        )
        self.assertEqual(rendered["defaultMode"], "plan")
        self.assertEqual(rendered["permissions"]["allow"], ["Read"])

    def test_settings_multiline_allow_rules_support_secret_style_newlines(self):
        rendered = json.loads(
            self.render(
                SETTINGS_TEMPLATE,
                CLAUDE_ALLOW_RULES="Bash(ls *)\\nBash(cat /tmp/example)",
            )
        )
        self.assertIn("Bash(ls *)", rendered["permissions"]["allow"])
        self.assertIn("Bash(cat /tmp/example)", rendered["permissions"]["allow"])

    def test_mcp_render_uses_configured_url(self):
        rendered = json.loads(self.render(MCP_TEMPLATE, MCP_GITHUB_URL="http://example.invalid:4000"))
        self.assertEqual(rendered["mcpServers"]["github"]["url"], "http://example.invalid:4000")

    def test_claude_md_renders_runtime_paths(self):
        rendered = self.render(
            CLAUDE_TEMPLATE,
            CLAUDE_SANDBOX_HOST="sandbox-host",
            CLAUDE_SANDBOX_USER="runner",
            WORKSPACE_HOME="/worktrees/project",
        )
        self.assertIn("runner@sandbox-host", rendered)
        self.assertIn("/worktrees/project", rendered)

    def test_claude_md_appends_extra_system_prompt(self):
        rendered = self.render(
            CLAUDE_TEMPLATE,
            CLAUDE_APPEND_SYSTEM_PROMPT="Follow deployment policy.\\nNever read secrets.",
        )
        self.assertIn("Follow deployment policy.", rendered)
        self.assertIn("Never read secrets.", rendered)


if __name__ == "__main__":
    unittest.main()
