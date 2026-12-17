set -euo pipefail
umask 077
test ! -e "$HOME"
test ! -e /home
test "$(mawk 'NR>2 {print $1}' /proc/net/dev)" = "lo:"
printf '%s\n' '{"reseau_externe":false,"configuration_personnelle":false}' >/out/isolation.json
mkdir -p "$HOME" "$CODEX_HOME" /tmp/workspace
cat > "$CODEX_HOME/config.toml" <<'EOF'
model_provider = "localtest"
web_search = "disabled"
[model_providers.localtest]
name = "Local test"
base_url = "http://127.0.0.1:8765/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
[features]
shell_tool = false
multi_agent = false
view_image = false
goals = false
image_generation = false
send_message_to_user_async = false
EOF
node /fixture/fournisseur.mjs &
trap 'kill "$!" 2>/dev/null || true' EXIT
for i in {1..50}; do test ! -f /tmp/ready || break; sleep 0.1; done
test -f /tmp/ready
printf '%s\n' '{"task":"sonde"}' >/tmp/input.json
if [[ ${REJEU:-} == 1 ]]; then python3 -m evaluation.prospection.rejeu; exit 0; fi
if test -f /catalogue.json; then python3 -m evaluation.prospection.rejouer_sender; exit 0; fi
graph=/fixture
if test -d /graphe; then
  graph=/graphe
  python3 -m evaluation.prospection.banc
  for i in {1..6}; do python3 -m evaluation.prospection.transport; done
  test -s /out/retour.ndjson
  exit 0
fi
args=(run --title sonde --workspace --cwd /tmp/workspace --no-environment --graph "$graph/graph.json" --runtime-config "$graph/runtime.json" --input /tmp/input.json)
zeroshot "${args[@]}" --validate-only
timeout 420 zeroshot "${args[@]}" >/out/trace.ndjson
