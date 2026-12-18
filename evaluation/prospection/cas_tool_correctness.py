"""Cas DeepEval sans réseau ni modèle. Exécuter avec le Python du banc."""

from tool_correctness import evaluer


def cas(appels, *alternatives, termine=True):
    return {"appels": appels, "alternatives": list(alternatives), "termine": termine}


for appels, attendu in [
    (["get_wallet", "list_fetch_usage", "get_search_usage"], 0),
    (["get_search_usage", "search"], 1),
    ([], 0),
    (["search"], 1),
    (["fetch_content"], 1),
    (["fetch_content", "search", "search"], 1),
    (["search_people"], 0),
]:
    trace = {"recherche": cas(appels, "search", "fetch_content")}
    assert evaluer(trace)["recherche"]["score"] == attendu

for outil in ("get_person_profile", "search_people"):
    trace = {
        "identification": cas([outil], outil),
        "persona": cas([], outil),
        "angle": cas(["classer_angles"], "classer_angles"),
    }
    rapport = evaluer(trace)
    assert all(r["score"] == 1 for r in rapport.values())
    assert rapport["persona"]["appels"] == []
    assert rapport["persona"]["lecture_partagee"] == "identification"

trace = {
    "identification": cas(["search_people"], "get_person_profile"),
    "persona": cas([], "get_person_profile", termine=False),
    "angle": cas([], "classer_angles"),
}
assert {k: v["score"] for k, v in evaluer(trace).items()} == {
    "identification": 0,
    "persona": None,
    "angle": 0,
}
print("10 scénarios Tool Correctness validés")
