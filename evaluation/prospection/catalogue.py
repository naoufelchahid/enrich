import json
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

CATALOGUE = (
    Path(__file__).resolve().parents[2]
    / "archives/2026-12-21/specs/003-prospection-ia/evaluation/cas-deepeval.json"
)


class Incomplet(Exception):
    pass


@dataclass
class Simulation:
    permis: list
    reponses: list
    calcul: object = None
    appels: list = field(default_factory=list)

    def appel(self, outil, arguments):
        trace = {"tool": outil, "arguments": deepcopy(arguments)}
        self.appels.append(trace)
        if outil not in self.permis:
            trace["refuse"] = True
            raise PermissionError(outil)
        if outil == "classer_angles" and self.calcul:
            valeur = self.calcul(**arguments)
        else:
            for i, r in enumerate(self.reponses):
                if (
                    r["tool"] == outil
                    and all(
                        k in arguments and arguments[k] == v
                        for k, v in r.get("match", {}).items()
                    )
                    and "response" in r
                ):
                    valeur = self.reponses.pop(i)["response"]
                    break
            else:
                trace["incomplet"] = True
                raise Incomplet(outil)
        trace["resultat"] = deepcopy(valeur)
        return valeur


@dataclass
class Cas:
    role: str
    id: str
    fixture: dict
    prive: dict

    def entree(self):
        return deepcopy(self.fixture)

    def simulation(self, calcul=None):
        m = self.prive
        return Simulation(
            list(m["allowed_tools"]),
            deepcopy(m["mock_tools"]),
            calcul if m.get("tool_binding") else None,
        )


def indexer(cas):
    index = {}
    for c in cas:
        key = c.role, c.id
        if key in index or c.fixture["role"] != c.role:
            raise ValueError(key)
        index[key] = c
    return index


def charger(path=CATALOGUE):
    cas = []
    for row in json.loads(Path(path).read_text()):
        m = row.pop("additional_metadata")
        cas.append(Cas(m["role"], m["id"], m.pop("fixture"), {**row, **m}))
    return indexer(cas)
