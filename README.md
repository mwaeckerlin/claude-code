# Simple Secure Claude Code in SSH Sandbox

Run Claude Code in the same secure container structure used by
[`mwaeckerlin/hermes`](https://github.com/mwaeckerlin/hermes) and
[`mwaeckerlin/openclaw`](https://github.com/mwaeckerlin/openclaw):

- a **gateway** container that holds Claude Code credentials and configuration,
- a hardened **SSH sandbox** for shell execution,
- optional **Docker-in-Docker** for container workflows,
- **MCP GitHub** sidecar integration without exposing the GitHub token to the sandbox,
- a lightweight **dashboard** on port `9119`, and
- rendered `settings.json`, `.mcp.json`, and `CLAUDE.md` files for repeatable startup.

## Security Model

### Container Segregation

- `claude-code-gateway` stores Claude Code authentication material and renders the
  effective Claude Code configuration.
- `claude-code-sandbox` exposes only SSH and workspace tooling.
- `mcp-github` holds the GitHub token; the sandbox receives only `MCP_GITHUB_URL`.
- `claude-code-dind` provides isolated Docker access through `DOCKER_HOST`.

### Network Isolation

- The sandbox only joins the internal Docker networks required for SSH, DinD, and MCP.
- The dashboard only talks to the gateway-facing network.
- No inbound ports are opened on the gateway; use `docker compose exec` or Claude Code
  Remote Control for interactive access.

### Secrets

The gateway supports direct environment variables and Docker secrets. Secret files in
`/run/secrets/*` are mapped automatically to uppercase environment variables.

### SSH Trust Assumptions

The gateway writes an SSH config that disables strict host key checking for the sandbox.
This mirrors the Hermes/OpenClaw pattern: the sandbox lives on a private Compose network
and gets a new host key whenever the container is recreated.

### Docker-in-Docker

If `DOCKER_HOST=tcp://claude-code-dind:2375` is set, Claude Code can use Docker from
inside the gateway and the sandbox without binding the host Docker socket.

## Full Architecture

The deployment follows the same overall template architecture as Hermes/OpenClaw:

- `claude-code-gateway`: Claude Code CLI, rendered config, SSH private key, Remote Control.
- `claude-code-dashboard`: operator landing page on `http://localhost:9119`.
- `claude-code-sandbox`: hardened Ubuntu sandbox with skills and SSH access.
- `claude-code-dind`: optional Docker service for containerized builds.
- `mcp-github`: GitHub MCP server for repository/issue/PR operations.

## Local Development Setup

### 1. Generate SSH Keypair and `.env`

```bash
ssh-keygen -t ed25519 -f ./.claude-code-sandbox -N ""
cat > .env <<EOF_ENV
CLAUDE_SANDBOX_SSH_PRIVATE_KEY=$(python3 - <<'PY'
from pathlib import Path
print(Path('.claude-code-sandbox').read_text().replace('\n', '\\n'))
PY
)
CLAUDE_SANDBOX_SSH_PUBLIC_KEY=$(cat .claude-code-sandbox.pub)
ANTHROPIC_API_KEY=...
GITHUB_TOKEN=...
EOF_ENV
```

For OAuth-based interactive sessions, you can provide `CLAUDE_CODE_OAUTH_TOKEN` instead of
`ANTHROPIC_API_KEY`.

### 2. Start

```bash
npm run start
```

Then use one of the following entry points:

```bash
docker compose exec claude-code-gateway claude-secure
```

```bash
docker compose exec claude-code-gateway claude-secure remote-control --sandbox
```

The dashboard is available at [http://localhost:9119](http://localhost:9119).
The npm scripts fetch the pinned Claude Code npm tarballs into `vendor/claude-code/`
before building so Docker builds stay reproducible even when the build environment
cannot validate npm's registry certificate chain from inside the container.

## Full Configuration Guide

### Automatic Secret Mapping

The gateway entrypoint reads every file in `/run/secrets/` and exports it as an uppercase
variable. For example, `claude_sandbox_ssh_private_key` becomes `CLAUDE_SANDBOX_SSH_PRIVATE_KEY`.

### Core Variables

- `CLAUDE_SANDBOX_SSH_PRIVATE_KEY` — required, used by the gateway to reach the sandbox.
- `CLAUDE_SANDBOX_SSH_PUBLIC_KEY` — required, installed as `authorized_keys` in the sandbox.
- `OVERWRITE_CONFIG` — defaults to `true`; when `false`, preserves existing rendered files.
- `CLAUDE_PERMISSION_MODE` — defaults to `acceptEdits`.
- `CLAUDE_DEFAULT_MODEL` — optional default model injected by `claude-secure` unless you pass `--model` explicitly.

### Authentication

One of the following must be configured:

- `ANTHROPIC_API_KEY`
- `CLAUDE_CODE_OAUTH_TOKEN`
- `CLAUDE_CODE_USE_BEDROCK`
- `CLAUDE_CODE_USE_VERTEX`

### MCP GitHub Routing (Sandbox)

The gateway and sandbox receive `MCP_GITHUB_URL=http://mcp-github:4000`, while the GitHub
access token stays only in the `mcp-github` sidecar.

### Claude Code Settings Overrides

- `CLAUDE_SETTINGS_JSON` — replace the rendered `settings.json` entirely.
- `CLAUDE_MCP_JSON` — replace the rendered `.mcp.json` entirely.
- `CLAUDE_ALLOW_RULES` — append newline-delimited permission allow rules.
- `CLAUDE_DENY_RULES` — append newline-delimited permission deny rules.
- `CLAUDE_APPEND_SYSTEM_PROMPT` — append extra system prompt text to the rendered `CLAUDE.md`.

### Config Persistence

The rendered files live in the persistent `claude-code-home` volume:

- `/opt/data/.claude/settings.json`
- `/opt/data/.mcp.json`
- `/opt/data/CLAUDE.md`

## Docker-in-Docker

Docker support is enabled through the `claude-code-dind` sidecar. Both the gateway and the
sandbox receive `DOCKER_HOST=tcp://claude-code-dind:2375`.

### DinD in Docker Swarm

The same guidance as Hermes/OpenClaw applies: if you deploy beyond local Compose, prefer
an encrypted overlay network and treat DinD storage as sensitive state.

## Tests

The repository includes focused tests for the Claude Code template:

- configuration rendering (`tests/test_render_config.py`)
- gateway entrypoint end-to-end rendering and wrapper generation (`tests/test_gateway_entrypoint_e2e.py`)

Run them with:

```bash
npm test
```

## Production Checklist

- Provide sandbox SSH keys via Docker secrets or environment variables.
- Provide Claude Code authentication (`ANTHROPIC_API_KEY`, OAuth token, or cloud provider mode).
- Provide `GITHUB_TOKEN` for the MCP GitHub sidecar.
- Review `CLAUDE_SETTINGS_JSON` / `CLAUDE_MCP_JSON` overrides before enabling them.
- Keep `OVERWRITE_CONFIG=true` unless you intentionally manage the persisted files yourself.
