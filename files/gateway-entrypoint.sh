#!/bin/sh -e

CLAUDE_HOME="${CLAUDE_HOME:-/opt/data}"
WORKSPACE_HOME="${WORKSPACE_HOME:-/workspace}"
RENDER_CONFIG_BIN="${RENDER_CONFIG_BIN:-/render-config.py}"
SETTINGS_TEMPLATE_PATH="${SETTINGS_TEMPLATE_PATH:-/settings.json.j2.default}"
MCP_TEMPLATE_PATH="${MCP_TEMPLATE_PATH:-/mcp.json.j2.default}"
CLAUDE_TEMPLATE_PATH="${CLAUDE_TEMPLATE_PATH:-/CLAUDE.md.j2.default}"
CLAUDE_SECURE_WRAPPER_PATH="${CLAUDE_SECURE_WRAPPER_PATH:-/usr/local/bin/claude-secure}"

mask_set() {
  _name="$1"
  eval "_value=\${${_name}:-}"
  if [ -n "$_value" ]; then
    echo "  - $_name: set"
  else
    echo "  - $_name: unset"
  fi
}

echo "==== Reading Docker Secrets ===="
_ssh_key_from_secret=false
_secret_names=""
for secret in /run/secrets/*; do
  test -e "$secret" || continue
  varname=$(basename "$secret" | tr '[:lower:]-' '[:upper:]_')
  _secret_names="${_secret_names:+$_secret_names, }$varname"
  if [ "$varname" = "CLAUDE_SANDBOX_SSH_PRIVATE_KEY" ]; then
    echo "Setting SSH private key from secret"
    _ssh_key_from_secret=true
  else
    echo "$varname from secret"
  fi
  export "$varname=$(sed -z 's/\n/\\n/g' "$secret")"
done
if [ -n "$_secret_names" ]; then
  echo "Secrets loaded: $_secret_names"
else
  echo "Secrets loaded: none"
fi

echo "==== Configuration Summary ===="
echo "CLAUDE_HOME=$CLAUDE_HOME"
echo "WORKSPACE_HOME=$WORKSPACE_HOME"
for _var in ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN CLAUDE_SANDBOX_SSH_PRIVATE_KEY MCP_GITHUB_URL DOCKER_HOST; do
  mask_set "$_var"
done

if [ -z "${ANTHROPIC_API_KEY:-}" ] && [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && [ -z "${CLAUDE_CODE_USE_BEDROCK:-}" ] && [ -z "${CLAUDE_CODE_USE_VERTEX:-}" ]; then
  echo "ERROR: No Claude Code authentication configured." >&2
  echo "       Set ANTHROPIC_API_KEY, CLAUDE_CODE_OAUTH_TOKEN, CLAUDE_CODE_USE_BEDROCK, or CLAUDE_CODE_USE_VERTEX." >&2
  exit 1
fi

if [ -z "${CLAUDE_SANDBOX_SSH_PRIVATE_KEY:-}" ]; then
  echo "ERROR: CLAUDE_SANDBOX_SSH_PRIVATE_KEY is not set." >&2
  echo "       Provide it as an environment variable or as Docker secret claude_sandbox_ssh_private_key." >&2
  exit 1
fi
if [ "$_ssh_key_from_secret" != "true" ]; then
  echo "Setting SSH private key from environment"
fi
mkdir -p "$CLAUDE_HOME/.ssh" "$CLAUDE_HOME/.claude" "$WORKSPACE_HOME"
printf '%b' "${CLAUDE_SANDBOX_SSH_PRIVATE_KEY}" | tr -d '\r' > "$CLAUDE_HOME/.ssh/claude-code-sandbox"
cat > "$CLAUDE_HOME/.ssh/config" <<EOF_SSH
Host ${CLAUDE_SANDBOX_HOST:-claude-code-sandbox}
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
    IdentityFile ${CLAUDE_HOME}/.ssh/claude-code-sandbox
EOF_SSH
chmod 700 "$CLAUDE_HOME/.ssh"
chmod 600 "$CLAUDE_HOME/.ssh/claude-code-sandbox" "$CLAUDE_HOME/.ssh/config"

python3 "$RENDER_CONFIG_BIN" "$SETTINGS_TEMPLATE_PATH" "$CLAUDE_HOME/.claude/settings.json.rendered"
python3 "$RENDER_CONFIG_BIN" "$MCP_TEMPLATE_PATH" "$CLAUDE_HOME/.mcp.json.rendered"
python3 "$RENDER_CONFIG_BIN" "$CLAUDE_TEMPLATE_PATH" "$CLAUDE_HOME/CLAUDE.md.rendered"

echo "==== Configuring Claude Code ===="
_overwrite_config="${OVERWRITE_CONFIG:-true}"
if [ "$_overwrite_config" = "true" ] || [ "$_overwrite_config" = "1" ] || [ "$_overwrite_config" = "yes" ] || [ "$_overwrite_config" = "on" ] || [ ! -e "$CLAUDE_HOME/.claude/settings.json" ]; then
  cp "$CLAUDE_HOME/.claude/settings.json.rendered" "$CLAUDE_HOME/.claude/settings.json"
  echo "settings.json written"
else
  echo "settings.json preserved (OVERWRITE_CONFIG=false)"
fi
if [ "$_overwrite_config" = "true" ] || [ "$_overwrite_config" = "1" ] || [ "$_overwrite_config" = "yes" ] || [ "$_overwrite_config" = "on" ] || [ ! -e "$CLAUDE_HOME/.mcp.json" ]; then
  cp "$CLAUDE_HOME/.mcp.json.rendered" "$CLAUDE_HOME/.mcp.json"
  echo ".mcp.json written"
else
  echo ".mcp.json preserved (OVERWRITE_CONFIG=false)"
fi
if [ "$_overwrite_config" = "true" ] || [ "$_overwrite_config" = "1" ] || [ "$_overwrite_config" = "yes" ] || [ "$_overwrite_config" = "on" ] || [ ! -e "$CLAUDE_HOME/CLAUDE.md" ]; then
  cp "$CLAUDE_HOME/CLAUDE.md.rendered" "$CLAUDE_HOME/CLAUDE.md"
  echo "CLAUDE.md written"
else
  echo "CLAUDE.md preserved (OVERWRITE_CONFIG=false)"
fi

cat > "$CLAUDE_SECURE_WRAPPER_PATH" <<EOF_WRAPPER
#!/bin/sh
cd "${WORKSPACE_HOME}"
_has_model=false
for _arg in "\$@"; do
  case "\$_arg" in
    --model|--model=*|-m)
      _has_model=true
      break
      ;;
  esac
done
if [ -n "\${CLAUDE_DEFAULT_MODEL:-}" ] && [ "\$_has_model" != "true" ]; then
  exec claude \
    --model "\${CLAUDE_DEFAULT_MODEL}" \
    --settings "${CLAUDE_HOME}/.claude/settings.json" \
    --mcp-config "${CLAUDE_HOME}/.mcp.json" \
    --append-system-prompt-file "${CLAUDE_HOME}/CLAUDE.md" \
    "\$@"
else
  exec claude \
    --settings "${CLAUDE_HOME}/.claude/settings.json" \
    --mcp-config "${CLAUDE_HOME}/.mcp.json" \
    --append-system-prompt-file "${CLAUDE_HOME}/CLAUDE.md" \
    "\$@"
fi
EOF_WRAPPER
chmod 755 "$CLAUDE_SECURE_WRAPPER_PATH"

echo "==== Claude Code Ready ===="
echo "Use 'docker compose exec claude-code-gateway claude-secure' to start Claude Code with the rendered config."
exec "$@"
