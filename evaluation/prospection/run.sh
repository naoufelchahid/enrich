#!/usr/bin/env bash
set -euo pipefail
umask 077
root="$(cd "$(dirname "$0")/../.." && pwd)"
fixture="$root/tests/fixtures/prospection"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
export HOME="$work" CODEX_HOME="$work/codex" XDG_CONFIG_HOME="$work/config"
mkdir "$work/workspace"
printf '%s\n' '{"task":"sonde"}' >"$work/input.json"
run=(env -i PATH="$PATH" HOME="$HOME" CODEX_HOME="$CODEX_HOME" XDG_CONFIG_HOME="$XDG_CONFIG_HOME" zeroshot)
[[ "$("${run[@]}" --version)" == "zeroshot 17.6.1" ]]
args=(run --title sonde --workspace --cwd "$work/workspace" --no-environment --graph "$fixture/graph.json" --runtime-config "$fixture/runtime.json" --input "$work/input.json")
"${run[@]}" "${args[@]}" --validate-only
[[ ${1:-} != --validate-only ]] || exit 0
extra=()
case "${1:-}" in
  --writer|--reviewer|--recherche|--persona|--angle)
    "$root/.venv/bin/python" -m evaluation.prospection.rejeu "${1#--}" "${3:-0}" "${4:-1}" >"$work/catalogue.json"
    set -- --collecte "$2"
    extra+=(--ro-bind "$work/catalogue.json" /catalogue.json --setenv REJEU 1)
    ;;
esac
if [[ ${1:-} == --sender || ${1:-} == --collecte || ${1:-} == --collecte-linkedin ]]; then
  extra+=(--setenv RECETTE_SOURCE "${1##*-}" --ro-bind "$root/graphs/prospection-individuelle" /graphe --ro-bind "$root/graphs/prospection-pilotage" /pilotage
    --ro-bind "$root/src/enrich" /libp/enrich --ro-bind "$root/evaluation/prospection" /libp/evaluation/prospection
    --ro-bind "$root/.venv/lib/python3.12/site-packages" /deps
    --ro-bind "$root/archives/2026-12-21/specs/003-prospection-ia/prompts" /ressources/prompts
    --ro-bind "$root/archives/2026-12-21/specs/003-prospection-ia/skills" /ressources/skills
    --ro-bind "$fixture/python-banc" /tools/python3)
fi
if [[ ${1:-} == --sender ]]; then
  python3 - "$root/archives/2026-12-21/specs/003-prospection-ia/evaluation/cas-deepeval.json" >"$work/catalogue.json" <<'PYTHON'
import json,sys
cases = [c["additional_metadata"] for c in json.load(open(sys.argv[1]))]
print(json.dumps([{"additional_metadata":{k:c[k] for k in ("id","role","fixture","allowed_tools","mock_tools")}} for c in cases if c["role"]=="sender"]))
PYTHON
  extra+=(--ro-bind "$work/catalogue.json" /catalogue.json)
fi
[[ ( ${1:-} == --sonde || ${1:-} == --sender || ${1:-} == --collecte || ${1:-} == --collecte-linkedin ) && $# == 2 && ! -e "$2" ]] || exit 77
zs="$(dirname "$(readlink -f "$(command -v zeroshot)")")/native"
codex="$(find "$(npm root -g)/@openai/codex" -path '*/bin/codex' -type f -print -quit)"
test -x "$codex"
mkdir -m700 "$2"
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin \
  --dev /dev --proc /proc --tmpfs /tmp --dir /etc --ro-bind /etc/ssl/certs /etc/ssl/certs \
  --ro-bind "$zs" /zs --ro-bind "$codex" /tools/codex --ro-bind "$(command -v node)" /tools/node \
  --setenv PATH /tools:/zs:/usr/bin --setenv HOME /tmp/home --setenv CODEX_HOME /tmp/home/.codex \
  "${extra[@]}" --ro-bind "$fixture" /fixture --bind "$2" /out --chdir /tmp -- bash /fixture/isolated.sh
