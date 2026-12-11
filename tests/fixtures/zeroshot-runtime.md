# Sonde locale Zeroshot 17.6.1

Depuis la racine du projet, utiliser Bash, Python 3, jq et un répertoire privé neuf. Le jeton est fictif. Le script d’import le lit dans le workspace local et ne le publie pas dans le graphe.

```bash
work=$(mktemp -d)
cp tests/fixtures/probe.py "$work/"
(umask 077; echo fixture > "$work/token")
echo '{"task":"probe"}' > "$work/input"
run=(zeroshot run --workspace --cwd "$work" --no-environment --title smoke
     --graph tests/fixtures/zeroshot-smoke-graph.json
     --runtime-config tests/fixtures/zeroshot-smoke-runtime.json --input "$work/input")
key="phase1-$(basename "$work")"
"${run[@]}" --submission-key "$key" --validate-only
id=$("${run[@]}" --submission-key "$key" --detach | jq -er .runId)
zeroshot watch "$id"
test "$("${run[@]}" --submission-key "$key" --detach | jq -er .runId)" = "$id"
cat "$work/stages"
touch "$work/pause"
paused=$("${run[@]}" --submission-key "$key-stop" --detach | jq -er .runId)
zeroshot force-stop "$paused"
zeroshot status "$paused"
```

Validation observée le 11 décembre 2026 sur Linux. Le run `01a264a2-40fe-71e3-9ace-639888c10ef9` a renvoyé quatre lignes dans l’ordre collecte, normalisation, qualite, importation et un résultat terminal `succeeded`. Le rejeu a rendu le même identifiant et le fichier de trace contenait toujours quatre lignes. Le flux durable de watch a montré la phase running au curseur 3, puis une exécution active du nœud collecte avec startedAt au curseur 4. Ce dernier événement atteste du démarrage de la première étape.

Le second run `01a264a2-7b53-7852-b0ab-e65854f193c3` a atteint la phase finished avec terminalResult.status égal à failed et reason égal à force_stopped, confirmé par une lecture distincte de status. Cette preuve concerne un run identifié. Une liste vide ne permet pas de libérer le créneau après une soumission incertaine.
