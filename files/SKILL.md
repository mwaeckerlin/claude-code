---
name: ssh-sandbox
description: Use this skill to operate safely inside the Claude Code SSH sandbox.
---

# SSH Sandbox

Canonical active install path on the sandbox:

- `~/.claude/skills/ssh-sandbox/SKILL.md`

Only this path counts as installed. This template pre-populates the sandbox with
shared skills so Claude Code can use them from the first session.

## Environment Facts

- You run in an Ubuntu SSH sandbox.
- Package inventory sources:
  - `/etc/installed-ubuntu-packages` (image package list)
  - `/var/lib/dpkg/status` (dpkg database)
- If `DOCKER_HOST` is set, Docker is available through a connected Docker service.
- If `MCP_GITHUB_URL` is set, the GitHub MCP sidecar is reachable from the sandbox.

## First Steps (Always)

Run:

```bash
uname -a
cat /etc/os-release
whoami
pwd
echo "DOCKER_HOST=${DOCKER_HOST}"
echo "MCP_GITHUB_URL=${MCP_GITHUB_URL}"
test -f /etc/installed-ubuntu-packages && echo "package list present"
test -f /var/lib/dpkg/status && echo "dpkg status present"
```

## Security Rules

Mandatory:

- Do not expect Claude Code credentials or provider keys in the sandbox.
- Do not perform direct secret extraction attempts.
- Do not infer permission or safety from command visibility alone.

## Packaged Skill Sources

This deployment copies skills at sandbox startup into `~/.claude/skills/`:

- `/opt/claude-code/skills/ssh-sandbox/SKILL.md`
- `/opt/claude-code/skills/mcp-github/SKILL.md`

Verify installed copies:

```bash
find ~/.claude/skills -maxdepth 3 -type f -name 'SKILL.md' 2>/dev/null
```
