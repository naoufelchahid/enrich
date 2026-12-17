"""Extraire une session native par dossier. Aucune attente dans le montage isolé."""

import json
import subprocess
import sys
from pathlib import Path

from .catalogue import charger


def public(c):
    return {
        "role": c.role,
        "id": c.id,
        "fixture": c.entree(),
        "allowed_tools": c.prive["allowed_tools"],
        "mock_tools": c.prive["mock_tools"],
        "tool_binding": c.prive.get("tool_binding"),
    }


def sequences(obj):
    if isinstance(obj, dict):
        if obj.get("kind") == "seq":
            yield obj
        for v in obj.values():
            yield from sequences(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from sequences(v)


def isoler(base, role):
    g, r = [json.loads((base / f"{n}.json").read_text()) for n in ("graph", "runtime")]
    root = next(n for n in sequences(g) if n["children"][0]["name"] == role)
    root["name"] = "run"
    g["root"] = root
    agent, guard = root["children"]
    g["initialInput"] = agent["input"]
    fin = guard["otherwise"]
    capture = fin["children"][0]
    fin["children"] = [
        capture,
        {"kind": "succeed", "name": "done", "output": {"kind": "null"}, "bindings": []},
    ]
    out = "out_" + role
    capture["input"] = {
        "kind": "record",
        "fields": {out: agent["input"]["fields"]["in_" + role]},
    }
    capture["inputBindings"] = [
        b for b in capture["inputBindings"] if b["target"] == [out]
    ]
    capture["output"] = {"kind": "null"}
    capture["writeBindings"] = []
    r["nodes"] = {
        role: r["nodes"][role],
        "sortie_" + role: {
            "kind": "script",
            "command": [
                "python3",
                "-I",
                "-c",
                f"import json,sys; open('/tmp/brut','x').write(json.load(sys.stdin)['{out}']); print('null')",
            ],
        },
    }
    return g, r


def exporter(role, lot, total):
    from .collecte import preparer

    cases = [c for c in charger().values() if c.role == role]
    print(
        json.dumps(
            [
                {
                    "additional_metadata": public(
                        preparer(c) if role in ("persona", "recherche") else c
                    )
                }
                for c in cases[lot::total]
            ]
        )
    )


def isolation(tours, limites):
    sessions = {t["session"] for t in tours}
    if (
        not tours
        or len(sessions) != len(tours)
        or not all(sessions)
        or any(set(t["tools"]) - {"message_user"} for t in tours)
        or limites.get("reseau_externe") is not False
        or limites.get("configuration_personnelle") is not False
    ):
        raise ValueError("Isolation du banc non démontrée")
    return {
        "session": tours[-1]["session"],
        "outils_exposes": tours[-1]["tools"],
        "isolation": limites,
    }


def jouer():
    from enrich.prospection.classement import classer_angles

    from .doubles import repondre

    cases = list(charger("/catalogue.json").values())
    role = cases[0].role
    dest = Path("/out") / role
    dest.mkdir()
    for name, obj in zip(
        ("graph", "runtime"), isoler(Path("/graphe"), role), strict=True
    ):
        Path(f"/tmp/{name}.json").write_text(json.dumps(obj))
    ressources = [
        Path("/ressources", p).read_text()
        for p in [
            "prompts/commun.md",
            f"prompts/{role}.md",
            f"skills/enrich-{role}/SKILL.md",
        ]
    ]
    cmd = [
        "zeroshot",
        "run",
        "--title",
        role,
        "--workspace",
        "--cwd",
        "/tmp/workspace",
        "--no-environment",
        "--graph",
        "/tmp/graph.json",
        "--runtime-config",
        "/tmp/runtime.json",
        "--input",
        "/tmp/input.json",
    ]
    for i, c in enumerate(cases):
        assert c.role == role
        entree = c.entree()
        sim = c.simulation(classer_angles)
        sortie = repondre(entree, sim)
        demande = {
            "entree": entree,
            "ressources": ressources,
            "reponses": [a.get("resultat") for a in sim.appels],
        }
        Path("/tmp/input.json").write_text(
            json.dumps({"in_" + role: json.dumps(demande, ensure_ascii=False)})
        )
        Path(f"/out/{role}.json").write_text(json.dumps(sortie, ensure_ascii=False))
        if not i:
            subprocess.run([*cmd, "--validate-only"], check=True)
        path = dest / (c.id + ".ndjson")
        with path.open("x") as f:
            subprocess.run(cmd, stdout=f, check=True, timeout=120)
        fin = json.loads(path.read_text().splitlines()[-1])
        assert fin["status"]["terminalResult"]["status"] == "succeeded"
        brut = Path("/tmp/brut")
        rep = json.loads(brut.read_text())
        brut.unlink()
        assert rep == sortie
        tours = Path("/out/tours.jsonl").read_text().splitlines()
        assert len(tours) == i + 1
        trace = {
            "entree": entree,
            "appels": sim.appels,
            "sortie": rep,
            "runs": [fin["runId"]],
            **isolation(
                [json.loads(line) for line in tours],
                json.loads(Path("/out/isolation.json").read_text()),
            ),
            "version": "zeroshot-17.6.1-double-" + role + "-v1",
        }
        (dest / (c.id + ".json")).write_text(json.dumps(trace, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        exporter(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
    else:
        jouer()
