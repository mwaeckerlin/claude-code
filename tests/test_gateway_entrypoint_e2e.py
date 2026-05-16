import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = ROOT / "files" / "gateway-entrypoint.sh"


class GatewayEntrypointE2ETests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self.home = self.tmpdir / "data"
        self.workspace = self.tmpdir / "workspace"
        self.bin_dir = self.tmpdir / "bin"
        self.bin_dir.mkdir()
        (self.bin_dir / "claude").write_text("#!/bin/sh\necho claude mock\n")
        os.chmod(self.bin_dir / "claude", 0o755)

    def tearDown(self):
        shutil.rmtree(self.tmpdir)

    def test_entrypoint_renders_all_runtime_files(self):
        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{self.bin_dir}:{env['PATH']}",
                "CLAUDE_HOME": str(self.home),
                "WORKSPACE_HOME": str(self.workspace),
                "RENDER_CONFIG_BIN": str(ROOT / "files" / "render-config.py"),
                "SETTINGS_TEMPLATE_PATH": str(ROOT / "files" / "settings.json.j2"),
                "MCP_TEMPLATE_PATH": str(ROOT / "files" / "mcp.json.j2"),
                "CLAUDE_TEMPLATE_PATH": str(ROOT / "files" / "CLAUDE.md.j2"),
                "CLAUDE_SECURE_WRAPPER_PATH": str(self.tmpdir / "claude-secure"),
                "ANTHROPIC_API_KEY": "test-key",
                "CLAUDE_SANDBOX_SSH_PRIVATE_KEY": "-----BEGIN TEST-----\\nabc\\n-----END TEST-----\\n",
                "MCP_GITHUB_URL": "http://mcp-github:4000",
                "DOCKER_HOST": "tcp://claude-code-dind:2375",
                "OVERWRITE_CONFIG": "true",
            }
        )
        subprocess.run(
            ["sh", str(ENTRYPOINT), "sh", "-c", f"test -x {self.tmpdir / 'claude-secure'}"],
            check=True,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )

        settings = json.loads((self.home / ".claude" / "settings.json").read_text())
        mcp = json.loads((self.home / ".mcp.json").read_text())
        prompt = (self.home / "CLAUDE.md").read_text()
        self.assertEqual(settings["env"]["DOCKER_HOST"], "tcp://claude-code-dind:2375")
        self.assertEqual(mcp["mcpServers"]["github"]["url"], "http://mcp-github:4000")
        self.assertIn("claude-code-sandbox", prompt)
        self.assertTrue((self.home / ".ssh" / "claude-code-sandbox").exists())


if __name__ == "__main__":
    unittest.main()
