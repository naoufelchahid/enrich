"""Contrôle hors ligne des noms MCP, une fois par parcours de brouillon."""
import json
import os
import sys
from pathlib import Path

os.environ.update(
    DEEPEVAL_TELEMETRY_OPT_OUT="YES",
    DEEPEVAL_DISABLE_DOTENV="1",
    DEEPEVAL_UPDATE_WARNING_OPT_IN="NO",
)

from deepeval.metrics import ToolCorrectnessMetric
from deepeval.models.base_model import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, ToolCall


class SansJuge(DeepEvalBaseLLM):
    """DeepEval 3.7.2 initialise un modèle même en comparaison locale."""

    def load_model(self):
        return None

    def get_model_name(self):
        return "hors-ligne"

    def generate(self, *args, **kwargs):
        raise RuntimeError("Aucun appel de modèle autorisé")

    async def a_generate(self, *args, **kwargs):
        return self.generate()


def mesurer(role, appels, attendus):
    # Chaque alternative est suffisante. Aucun ordre ni nombre de pages imposé.
    def score(nom):
        cas = LLMTestCase(
            input=role,
            actual_output="trace MCP",
            tools_called=[ToolCall(name=n) for n in appels],
            expected_tools=[ToolCall(name=nom)] if nom else [],
        )
        metric = ToolCorrectnessMetric(
            model=SansJuge(), threshold=1, async_mode=False, include_reason=False
        )
        return metric.measure(cas, _show_indicator=False, _log_metric_to_confident=False)

    return max(score(n) for n in attendus or [None])


def evaluer(trace):
    rapport = {}
    for role, ligne in trace.items():
        if not ligne["termine"]:
            rapport[role] = {**ligne, "score": None}
            continue
        appels = ligne["appels"]
        if role == "persona" and trace.get("identification", {}).get("appels"):
            # Le contrat autorise la réutilisation de la lecture Identification.
            appels = trace["identification"]["appels"] + appels
            ligne = {**ligne, "lecture_partagee": "identification"}
        rapport[role] = {**ligne, "score": mesurer(role, appels, ligne["alternatives"])}
    return rapport


def traiter(base):
    rapports = base / "rapports"
    rapports.mkdir(mode=0o700, exist_ok=True)
    for path in (base / "attente").glob("*.json"):
        rapport = evaluer(json.loads(path.read_text()))
        tmp = rapports / (path.stem + ".tmp")
        tmp.write_text(json.dumps(rapport, ensure_ascii=False, indent=2))
        tmp.replace(rapports / path.name)
        path.unlink()


if __name__ == "__main__":
    traiter(Path(sys.argv[1]))
