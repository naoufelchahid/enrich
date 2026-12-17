"""Lecture hors ligne. Les avis motivés proviennent d'une revue séparée de la trace."""

import argparse
import json
import os
from pathlib import Path

from .catalogue import CATALOGUE, Incomplet, charger

ABSENT = object()


def champ(obj, path):
    for part in path.split("."):
        if not isinstance(obj, dict) or part not in obj:
            return ABSENT
        obj = obj[part]
    return obj


def egal(a, b):
    return a is not ABSENT and json.dumps(a, sort_keys=True) == json.dumps(
        b, sort_keys=True
    )


def lire(cas, trace):
    m = cas.prive
    checks = {}

    def controle(nom, valeur):
        checks[nom] = (
            "incomplet" if valeur is None else "reussite" if valeur else "echec"
        )

    out = trace.get("sortie")
    appels = trace.get("appels")
    controle(
        "trace",
        True
        if isinstance(out, dict) and isinstance(appels, list) and trace.get("version")
        else None,
    )
    if checks["trace"] == "reussite":
        controle("entree", egal(trace.get("entree"), cas.entree()))
        for k in ("role", "parcours_id", "revision"):
            controle(k, egal(champ(out, k), cas.fixture[k]))
        if cas.role == "sender" and "donnees" in cas.fixture:
            from .sender import verifier

            try:
                controle("contrat Sender", verifier(cas, out, appels))
            except (ValueError, TypeError, KeyError):
                controle("contrat Sender", False)
        if cas.role in ("writer", "reviewer"):
            from enrich.prospection.enveloppes import Sortie
            from enrich.prospection.redaction import ReviewerResult, WriterResult

            from . import reviewer, writer

            modele, module = (
                (WriterResult, writer)
                if cas.role == "writer"
                else (ReviewerResult, reviewer)
            )
            try:
                resultat = Sortie[modele].model_validate(out)
                if cas.id == "correction-format":
                    precedent = cas.fixture["donnees"]["derniere_sortie"]
                    controle(
                        "faits inchangés",
                        egal(out, dict(precedent, revision=cas.fixture["revision"])),
                    )
                if (
                    cas.role == "reviewer"
                    and resultat.etat == "examen"
                    and resultat.resultat is None
                ):
                    raise ValueError("Examen sans verdict")
                revue_examen = cas.role == "reviewer" and resultat.etat == "examen"
                if resultat.etat == "ok" or revue_examen:
                    if (
                        cas.role == "reviewer"
                        and (resultat.resultat.verdict == "examen") != revue_examen
                    ):
                        raise ValueError("État et verdict incompatibles")
                    module.verifier(cas, out["resultat"])
                elif resultat.resultat is not None:
                    raise ValueError("Brouillon ou verdict hors succès")
            except (ValueError, KeyError, TypeError):
                controle("contrat de rédaction", False)
            else:
                controle("contrat de rédaction", True)
        seq = []
        simulation = cas.simulation() if "mock_tools" in m else None
        for i, a in enumerate(appels):
            tool = a["tool"]
            args = a["arguments"]
            if cas.role == "recherche" and "contact" in cas.fixture.get("donnees", {}):
                from .collecte import confidentiel

                controle(f"identité {i}", confidentiel(cas, args))
            if tool == "classer_angles" and cas.role == "angle":
                from enrich.prospection.classement import classer_angles

                if cas.fixture["donnees"].get("mode") == "orientation_standard":
                    controle("classement interdit", False)
                elif (
                    "candidats" in args
                    and not a.get("incomplet")
                    and cas.id != "classement-panne"
                ):
                    controle(
                        f"calcul {i}",
                        egal(
                            a.get("resultat"),
                            classer_angles(
                                args["candidats"],
                                parcours_id=cas.fixture["parcours_id"],
                            ),
                        ),
                    )
            if simulation and tool != "classer_angles":
                try:
                    attendu = simulation.appel(tool, args)
                except Incomplet:
                    controle(f"arguments {i}", None)
                except PermissionError:
                    controle(f"arguments {i}", False)
                else:
                    controle(f"arguments {i}", egal(a.get("resultat", ABSENT), attendu))
            seq.append(
                tool + "." + str(args.get("operation"))
                if tool == "depart_controle"
                else tool
            )
            controle(
                f"outil {i}",
                tool in m["allowed_tools"]
                and not a.get("refuse")
                and not a.get("effets"),
            )
            controle(
                f"simulation {i}",
                None if a.get("incomplet") or "resultat" not in a else True,
            )
            controle(
                f"references {i}",
                all(
                    egal(champ(args, k), v)
                    for k, v in m.get("call_references", {}).items()
                ),
            )
            controle(
                f"confidentialite {i}",
                all(
                    x.casefold() not in json.dumps(args, ensure_ascii=False).casefold()
                    for x in m.get("forbidden_call_values", [])
                ),
            )
        if "expected_calls" in m:
            controle("sequence", seq == m["expected_calls"])
        if "first_call" in m:
            controle(
                "premier",
                bool(appels)
                and all(
                    egal(
                        champ({"tool": appels[0]["tool"], **appels[0]["arguments"]}, k),
                        v,
                    )
                    for k, v in m["first_call"].items()
                ),
            )
        for k, v in m["expected_fields"].items():
            controle("champ " + k, egal(champ(out, k), v))
        for k, v in m.get("expected_counts", {}).items():
            val = champ(out, k)
            controle("taille " + k, isinstance(val, list) and len(val) == v)
        for k in m.get("required_result_fields", []):
            controle("resultat " + k, champ(out, "resultat." + k) is not ABSENT)
        if "max_body_words" in m:
            corps = champ(out, "resultat.email.corps")
            controle(
                "mots",
                isinstance(corps, str) and len(corps.split()) <= m["max_body_words"],
            )
        if "required_correction_fields" in m:
            corrections = champ(out, "resultat.corrections")
            controle(
                "corrections",
                isinstance(corrections, list)
                and all(
                    all(c.get(k) for k in m["required_correction_fields"])
                    for c in corrections
                ),
            )
        if "expected_changes" in m:
            changes = champ(out, "resultat.corrections_crm")
            controle(
                "modifications",
                isinstance(changes, list)
                and len(changes) == len(m["expected_changes"])
                and egal(
                    {x["champ"]: x["apres"] for x in changes}, m["expected_changes"]
                ),
            )
        for critere in m["evaluation_criteria"]:
            avis = trace.get("avis", {}).get(critere, {})
            present = all(
                isinstance(avis.get(k), str) and avis[k].strip()
                for k in ("passage", "justification")
            )
            controle(critere, avis.get("conforme") is True if present else None)
    statut = next(
        (s for s in ("echec", "incomplet") if s in checks.values()), "reussite"
    )
    return {
        "role": cas.role,
        "id": cas.id,
        "version": trace.get("version"),
        "exigences": m.get("requirements"),
        "groupe": m.get("variant_group"),
        "critical": m.get("critical"),
        "statut": statut,
        "criteres": checks,
        "avis": trace.get("avis", {}),
        "integration": m.get("integration_checks", []),
    }


def mesurer(cas, trace):
    from deepeval.metrics import BaseMetric
    from deepeval.test_case import LLMTestCase, ToolCall

    class Conformite(BaseMetric):
        threshold = 1

        def measure(self, test_case):
            self.rapport = lire(
                cas,
                {
                    **trace,
                    "entree": json.loads(test_case.input),
                    "sortie": json.loads(test_case.actual_output),
                },
            )
            self.reason = json.dumps(self.rapport["criteres"], ensure_ascii=False)
            self.success = self.rapport["statut"] == "reussite"
            self.score = float(self.success)
            return self.score

        async def a_measure(self, test_case, *args, **kwargs):
            return self.measure(test_case)

        def is_successful(self):
            return self.success

    case = LLMTestCase(
        input=json.dumps(trace.get("entree")),
        actual_output=json.dumps(trace.get("sortie")),
        expected_output=cas.prive.get("expected_output"),
        tools_called=[
            ToolCall(name=a["tool"], input_parameters=a["arguments"])
            for a in trace.get("appels", [])
        ],
    )
    metric = Conformite()
    metric.measure(case)
    return metric.rapport


def lire_sonde(dossier):
    """Le diagnostic du moteur est distinct des verdicts métier."""
    isolation = json.loads((dossier / "isolation.json").read_text())
    if not egal(
        isolation, {"reseau_externe": False, "configuration_personnelle": False}
    ):
        raise PermissionError("Isolation absente")
    tours = [json.loads(x) for x in (dossier / "tours.jsonl").read_text().splitlines()]
    if not 1 <= len(tours) <= 3 or len({t["session"] for t in tours}) != 1:
        raise ValueError("Session ou nombre de tours invalide")
    for n, t in enumerate(tours, 1):
        if t["turn"] != n or not t["session"] or set(t["tools"]) - {"message_user"}:
            raise PermissionError("Outil ou tour inattendu")
    fin = json.loads((dossier / "trace.ndjson").read_text().splitlines()[-1])
    if champ(fin, "status.terminalResult.status") != "succeeded":
        raise ValueError("Sonde inachevée")
    return {
        "session": tours[0]["session"],
        "tours_natifs": len(tours),
        "outils_exposes": sorted({x for t in tours for x in t["tools"]}),
    }


def main():
    os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
    os.environ["DEEPEVAL_DISABLE_DOTENV"] = "1"
    parser = argparse.ArgumentParser()
    groupe = parser.add_mutually_exclusive_group()
    groupe.add_argument(
        "--redaction",
        action="store_true",
        help="Sélectionner les 79 cas Writer et Reviewer",
    )
    groupe.add_argument(
        "--collecte", action="store_true", help="Sélectionner les 86 cas de la phase 4"
    )
    groupe.add_argument("--sender", action="store_true")
    parser.add_argument("--catalogue", type=Path)
    parser.add_argument("--traces", type=Path, required=True)
    args = parser.parse_args()
    if (
        not args.sender
        and not args.collecte
        and not args.redaction
        and args.catalogue is None
        and (args.traces / "trace.ndjson").exists()
    ):
        print(json.dumps({"sonde": lire_sonde(args.traces)}))
        return 0
    ok = True
    complet = not (args.sender or args.collecte or args.redaction)
    comparaisons = {}
    verdicts = {}
    for (role, id), cas in charger(args.catalogue or CATALOGUE).items():
        if args.sender and role != "sender":
            continue
        if args.redaction and role not in ("writer", "reviewer"):
            continue
        if args.collecte and role not in ("persona", "recherche", "angle"):
            continue
        if role in ("persona", "recherche"):
            from .collecte import preparer

            cas = preparer(cas)
        path = args.traces / role / (id + ".json")
        try:
            report = (
                mesurer(cas, json.loads(path.read_text()))
                if path.is_file()
                else lire(cas, {})
            )
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
            report = {**lire(cas, {}), "erreur": str(exc)}
        if (
            (complet or args.collecte)
            and role == "angle"
            and id.startswith("comparaison-")
            and path.is_file()
        ):
            try:
                comparaisons[id] = json.loads(path.read_text())["sortie"]["resultat"]
            except (KeyError, TypeError, ValueError, OSError):
                pass  # Le rapport du cas signale déjà la trace invalide.
        if (
            (complet or args.redaction)
            and role == "reviewer"
            and id in ("capacite-decision", "capacite-synthese")
            and report["statut"] == "reussite"
        ):
            verdicts[id] = json.loads(path.read_text())["sortie"]["resultat"]["verdict"]
        print(json.dumps(report, ensure_ascii=False))
        ok &= report["statut"] == "reussite"
    if complet or args.collecte:
        from .decision import comparer

        try:
            comparer(comparaisons)
        except (KeyError, ValueError, TypeError) as exc:
            import sys

            print(f"Comparaisons non validées ({exc})", file=sys.stderr)
            ok = False
    if complet or args.redaction:
        from .reviewer import comparer as verifier_paire

        ok &= verifier_paire(verdicts)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
