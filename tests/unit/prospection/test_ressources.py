import subprocess
from concurrent.futures import ThreadPoolExecutor

import pytest

from enrich.prospection.journal import Conflit, Journal
from enrich.prospection.ressources import activer, figer, resoudre, retirer
from enrich.storage import Store


def test_ressources(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True)

    git("init")
    for p in ("profil", "commun", "prompt", "skill", "regles"):
        (tmp_path / p).write_text("test")
    git("add", ".")
    git("-c", "user.email=a@example.org", "-c", "user.name=A", "commit", "-m", "v1")
    j = Journal(Store(tmp_path / "db"))
    paths = {p: p for p in ("profil", "commun", "prompt", "skill", "regles")}
    v1 = figer(tmp_path, "HEAD", "v1", paths)
    activer(j, v1)
    r = j.reserver("a", "w", "p", "s", "e", 1)
    activer(j, figer(tmp_path, "HEAD", "v2", paths))
    with j.store.transaction() as db:
        assert '"v1"' in db.execute("select ressources from pr_parcours").fetchone()[0]
        db.execute(
            "update pr_parcours set technique=2,redaction=2,validation='ok',transmission='possible'"
        )
    retirer(j, "v1")

    def resolve(op):
        return resoudre(j, "a", 1, op, "v2")

    with pytest.raises(Conflit):
        resolve("op")
    with j.store.transaction() as db:
        db.execute("update pr_parcours set transmission='close_sans_appel',retire=1")
    with pytest.raises(Conflit):
        resolve("op")
    with j.store.transaction() as db:
        db.execute("update pr_parcours set retire=0")
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(resolve, ["op", "op"])) == [2, 2]
    with pytest.raises(Conflit):
        resolve("autre")
    with j.store.transaction() as db:
        assert db.execute("select count(*) from pr_revisions").fetchone()[0] == 2
        row = db.execute("select * from pr_parcours").fetchone()
        assert (
            row["technique"],
            row["redaction"],
            row["validation"],
            row["revision"],
        ) == (2, 0, None, 2)
        assert (
            row["transmission"] == "close_sans_appel"
            and row["execution"] != r.execution
        )
