"""Adaptateur pour le CLI local Zeroshot 17.6.1."""

import hashlib
import json
import os
import subprocess
import sys
import time

from .storage import token_name


class Zeroshot:
    def __init__(self, settings):
        self.settings = settings

    @staticmethod
    def command(*args, timeout=25):
        # Le CLI traite les variables héritées comme une connexion explicite.
        # Les nœuds utilisent les connexions complètes enregistrées sur l’hôte.
        managed = {
            "APIFY_TOKEN",
            "ENRICH_ARCHIVE_DIR",
            "ENRICH_START_DEADLINE",
            "ENRICH_RUN_TOKEN_FILE",
            "ENRICH_INTERNAL_URL",
            "TWENTY_API_KEY",
            "ENRICH_SERVICE_SECRET",
        }
        environment = {k: v for k, v in os.environ.items() if k not in managed}
        try:
            result = subprocess.run(
                ["zeroshot", *args],
                env=environment,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=True,
            )
            return json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise ConnectionError("Commande Zeroshot indisponible") from exc

    def title(self, row):
        return "enrich-" + hashlib.sha256(row["submission_key"].encode()).hexdigest()

    def runtime(self, row, work):
        template = self.settings.graph_path.with_name("runtime.json")
        runtime = json.loads(template.read_text())
        connection = self.title(row)
        required = {}
        for stage, binding in runtime["nodes"].items():
            fields = binding.get("connections", {}).pop("enrich-run", None)
            if fields:
                key = f"{connection}-{stage}"
                required[key] = fields
                binding["connections"][key] = fields
            if binding.get("command", [])[:2] == ["python3", "-m"]:
                binding["command"][0] = sys.executable
        if not required:
            return template
        values = {
            "APIFY_TOKEN": self.settings.apify_token,
            "ENRICH_ARCHIVE_DIR": str(self.settings.archive_dir),
            "ENRICH_START_DEADLINE": str(row["start_deadline"]),
            "ENRICH_RUN_TOKEN_FILE": str(
                self.settings.database_path.parent / "run-tokens" / token_name(row)
            ),
            "ENRICH_INTERNAL_URL": os.environ.get(
                "ENRICH_INTERNAL_URL", "http://127.0.0.1:8000"
            ),
        }
        path = work / (
            "runtime.json"
            if row["generation"] == 1
            else f"runtime-{row['generation']}.json"
        )
        path.write_text(json.dumps(runtime))
        try:
            for key, fields in required.items():
                subprocess.run(
                    ["zeroshot", "connection", "set", key, "--json-stdin"],
                    input=json.dumps({field: values[field] for field in fields}),
                    text=True,
                    capture_output=True,
                    check=True,
                    timeout=25,
                )
        except (subprocess.SubprocessError, OSError) as exc:
            raise ConnectionError("Connexion du graphe indisponible") from exc
        return path

    def cleanup(self, row):
        from .run_data import cleanup_work

        work = self.settings.work_dir / row["campaign_id"]
        for generation in range(1, row["generation"] + 1):
            key = f"{row['workspace']}/{row['campaign_id']}"
            if generation > 1:
                key += f"/{generation}"
            path = work / (
                "runtime.json" if generation == 1 else f"runtime-{generation}.json"
            )
            if path.is_file():
                bindings = json.loads(path.read_text())["nodes"]
                for stage, binding in bindings.items():
                    connection = self.title({"submission_key": key}) + "-" + stage
                    if connection in binding.get("connections", {}):
                        self.command("connection", "delete", connection)
            (
                self.settings.database_path.parent
                / "run-tokens"
                / token_name(dict(row, generation=generation))
            ).unlink(missing_ok=True)
        cleanup_work(self.settings.work_dir, row["campaign_id"])

    def submit(self, row):
        graph = self.settings.graph_path
        work = self.settings.work_dir / row["campaign_id"]
        work.mkdir(mode=0o700, exist_ok=True, parents=True)
        (work / "criteria.json").write_text(row["criteria"])
        initial = {
            "campaign_id": row["campaign_id"],
            "criteria_ref": "criteria.json",
            "previous": {},
        }
        if "prepare" in json.loads(graph.read_text())["initialInput"]["fields"]:
            normal = ["run"] if row["generation"] == 1 else []
            initial.update(prepare=normal, imports=normal)
        (work / "input.json").write_text(json.dumps(initial))
        receipt = self.command(
            "run",
            "--workspace",
            "--cwd",
            str(work),
            "--no-environment",
            "--graph",
            str(graph),
            "--runtime-config",
            str(self.runtime(row, work)),
            "--title",
            self.title(row),
            "--submission-key",
            self.title(row),
            "--input",
            str(work / "input.json"),
            "--detach",
            timeout=max(1, row["start_deadline"] - time.time()),
        )
        return receipt["runId"]

    def lookup(self, row):
        title = self.title(row)
        work = str(self.settings.work_dir / row["campaign_id"])
        for run in self.command("list")["runs"]:
            if (
                run["title"] == title
                and run.get("workspace", {}).get("localDirectory") == work
            ):
                return run["runId"], False
        # La liste ne prouve pas l'absence d'une soumission encore en vol.
        return None, False

    def stopped(self, run):
        return self.command("status", run)["status"]["phase"] == "finished"

    def stop(self, run):
        self.command("force-stop", run)

    def observe(self, run):
        status = self.command("status", run)["status"]
        # Rejouer les événements durables récupère aussi les étapes très courtes.
        try:
            watch = subprocess.run(
                ["zeroshot", "watch", run], capture_output=True, timeout=1, check=False
            )
            lines = watch.stdout
        except subprocess.TimeoutExpired as exc:
            lines = exc.stdout or b""
        except OSError as exc:
            raise ConnectionError("Observation Zeroshot indisponible") from exc
        starts = []
        for line in lines.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            starts.extend(
                x["startedAt"] for x in event["status"].get("activeExecutions", [])
            )
        terminal = status.get("terminalResult", {})
        result = {"started": min(starts) / 1000 if starts else None}
        if status["phase"] == "finished":
            result["terminal"] = (
                "succeeded" if terminal["status"] == "succeeded" else "failed"
            )
            output = terminal.get("output") or {}
            output = output.get("previous", output)
            result["snapshot"] = {
                key: output[key]
                for key in (
                    "counters",
                    "createdPeople",
                    "proposedState",
                    "archive_id",
                    "archived_at",
                    "retention",
                )
                if key in output
            }
            if terminal.get("reason"):
                result["snapshot"]["failedStage"] = terminal["reason"]
        return result


def verifier_noeuds(nodes):
    for name, node in nodes.items():
        if node.get("kind") == "script":
            if not isinstance(node.get("command"), list) or not node["command"]:
                raise ValueError(name)
        elif node.get("kind") != "agent" or "command" in node:
            raise ValueError(name)


class TransportGraphe:
    """Transport seul. Le graphe et le runtime proviennent du déploiement."""

    def __init__(self, moteur, graph, runtime, racine):
        self.moteur, self.graph, self.runtime = moteur, graph, runtime
        self.racine = racine.resolve()
        verifier_noeuds(json.loads(runtime.read_text())["nodes"])

    def submit(self, key, entree):
        nodes = json.loads(self.runtime.read_text())["nodes"]
        verifier_noeuds(nodes)
        if any(node["kind"] == "agent" for node in nodes.values()):
            raise PermissionError("Agent natif réservé au lanceur isolé")
        work = self.racine / key
        work.mkdir(mode=0o700, parents=True, exist_ok=False)
        fichier = work / "input.json"
        fichier.write_text(json.dumps(entree))
        return self.moteur.command(
            "run",
            "--workspace",
            "--cwd",
            str(work),
            "--no-environment",
            "--graph",
            str(self.graph.resolve()),
            "--runtime-config",
            str(self.runtime.resolve()),
            "--title",
            key,
            "--submission-key",
            key,
            "--input",
            str(fichier),
            "--detach",
        )["runId"]

    def lookup(self, key):
        matches = [
            run["runId"]
            for run in self.moteur.command("list")["runs"]
            if run["title"] == key
            and run.get("workspace", {}).get("localDirectory") == str(self.racine / key)
        ]
        return matches[0] if len(matches) == 1 else None
