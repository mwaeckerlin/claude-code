#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

if len(sys.argv) != 3:
    print(f"Usage: {sys.argv[0]} <template_file> <output_file>", file=sys.stderr)
    sys.exit(1)

template_file = Path(sys.argv[1])
output_file = Path(sys.argv[2])

def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)

def _env_text(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.replace("\\n", "\n")

def _env_json(name: str, default):
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return json.loads(value)

def _split_lines(name: str):
    value = _env_text(name, "")
    return [line.strip() for line in value.splitlines() if line.strip()]

def build_settings():
    if _env("CLAUDE_SETTINGS_JSON"):
        return _env_json("CLAUDE_SETTINGS_JSON", {})
    workspace = _env("WORKSPACE_HOME", "/workspace")
    data_home = _env("CLAUDE_HOME", "/opt/data")
    allow_tools = [
        "Read",
        "Edit",
        "mcp__github__*",
        "Bash(git status *)",
        "Bash(git diff *)",
        "Bash(git log *)",
        "Bash(npm run *)",
        "Bash(python *)",
        "Bash(pytest *)",
        "Bash(docker *)",
        "Bash(docker compose *)",
    ]
    extra_allow = _split_lines("CLAUDE_ALLOW_RULES")
    deny_rules = [
        "Bash(git push *)",
        "Read(.env)",
        "Read(.env.*)",
        "Read(secrets/**)",
    ]
    extra_deny = _split_lines("CLAUDE_DENY_RULES")
    return {
        "$schema": "https://json.schemastore.org/claude-code-settings.json",
        "defaultMode": _env("CLAUDE_PERMISSION_MODE", "acceptEdits"),
        "env": {
            "DOCKER_HOST": _env("DOCKER_HOST", ""),
            "MCP_GITHUB_URL": _env("MCP_GITHUB_URL", ""),
        },
        "permissions": {
            "allow": allow_tools + extra_allow,
            "deny": deny_rules + extra_deny,
        },
        "sandbox": {
            "enabled": True,
            "allowUnsandboxedCommands": False,
            "filesystem": {
                "allowWrite": [workspace, data_home, "/tmp"],
                "allowRead": [workspace, data_home, "."],
            },
        },
    }

def build_mcp():
    if _env("CLAUDE_MCP_JSON"):
        return _env_json("CLAUDE_MCP_JSON", {})
    return {
        "mcpServers": {
            "github": {
                "type": "http",
                "url": _env("MCP_GITHUB_URL", "http://mcp-github:4000"),
            }
        }
    }

def build_claude_md(template_text: str):
    replacements = {
        "{{ SANDBOX_HOST }}": _env("CLAUDE_SANDBOX_HOST", "claude-code-sandbox"),
        "{{ SANDBOX_USER }}": _env("CLAUDE_SANDBOX_USER", "somebody"),
        "{{ WORKSPACE_HOME }}": _env("WORKSPACE_HOME", "/workspace"),
    }
    rendered = template_text
    for key, value in replacements.items():
        rendered = rendered.replace(key, value)
    appended_prompt = _env_text("CLAUDE_APPEND_SYSTEM_PROMPT").strip()
    if appended_prompt:
        rendered = f"{rendered.rstrip()}\n\n{appended_prompt}\n"
    return rendered

template_text = template_file.read_text()
name = template_file.name
if name == "settings.json.j2":
    rendered = json.dumps(build_settings(), indent=2) + "\n"
elif name == "mcp.json.j2":
    rendered = json.dumps(build_mcp(), indent=2) + "\n"
elif name == "CLAUDE.md.j2":
    rendered = build_claude_md(template_text)
else:
    rendered = template_text

output_file.parent.mkdir(parents=True, exist_ok=True)
output_file.write_text(rendered)
print(f"Configuration rendered: {template_file} -> {output_file}")
