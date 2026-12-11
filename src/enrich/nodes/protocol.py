"""Échanges JSON communs aux scripts Zeroshot."""

import json
import sys
from pathlib import Path
from uuid import UUID


def resolve_artifact(root, reference):
    if not isinstance(reference, str):
        raise ValueError("Référence de travail invalide")
    path = Path(reference)
    root = Path(root).resolve()
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError("Chemin relatif de fichier requis")
    target = (root / path).resolve()
    if target == root or not target.is_relative_to(root):
        raise ValueError("Artefact hors du répertoire de travail")
    return target


def _check_references(message, root):
    artifacts = message.get("artifacts", {})
    if not isinstance(artifacts, dict):
        raise ValueError("Objet artifacts requis")
    for ref in artifacts.values():
        resolve_artifact(root, ref)
    if "archive_id" in artifacts:
        raise ValueError("archive_id doit être une référence persistante séparée")
    if "archive_id" in message and UUID(message["archive_id"]) != UUID(
        message["campaign_id"]
    ):
        raise ValueError("Archive étrangère à la campagne")


def run_stage(stage, handler, root, stdin=None, stdout=None, stderr=None):
    try:
        data = json.load(sys.stdin if stdin is None else stdin)
        if not isinstance(data, dict):
            raise ValueError("Objet JSON requis")
        UUID(data["campaign_id"])
        _check_references(data, root)
        previous = data.get("previous")
        if previous:
            if previous.get("campaign_id") != data["campaign_id"]:
                raise ValueError("Résultat issu d’une autre campagne")
            _check_references(previous, root)
        from enrich.run_data import progress

        progress(root, activeStage=stage)
        result = handler(data)
        if result["stage"] != stage or result["campaign_id"] != data["campaign_id"]:
            raise ValueError("Étape ou campagne incohérente")
        if "artifacts" not in result or not isinstance(result["counters"], dict):
            raise ValueError("Artefacts et compteurs requis")
        if stage in ("collect", "collecte") and "archive_id" not in result:
            raise ValueError("Référence d’archive requise")
        _check_references(result, root)
        progress(
            root,
            **{
                key: result[key]
                for key in (
                    "counters",
                    "archive_id",
                    "archived_at",
                    "retention",
                    "createdPeople",
                    "proposedState",
                )
                if key in result
            },
            confirmedStage=stage,
        )
        encoded = json.dumps(result, allow_nan=False, ensure_ascii=False)
    except Exception as exc:
        # Les exceptions fournisseur peuvent contenir des secrets ou le payload.
        print(
            f"Échec de l’étape {stage} ({type(exc).__name__})",
            file=sys.stderr if stderr is None else stderr,
        )
        return 1
    print(encoded, file=sys.stdout if stdout is None else stdout)
    return 0
