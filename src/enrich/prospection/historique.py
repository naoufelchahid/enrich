"""Port en lecture. Chaque dossier expose une version stable pour tout le parcours."""

import re
from dataclasses import dataclass
from email import policy
from email.parser import Parser


def domaine(adresse, interdits):
    if (
        not isinstance(interdits, (tuple, list, set, frozenset))
        or adresse.count("@") != 1
    ):
        return None
    nom = adresse.casefold().split("@")[1]
    if not all(
        isinstance(x, str) and re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", x)
        for x in [nom, *interdits]
    ):
        return None
    return not any(
        nom == x.casefold() or nom.endswith("." + x.casefold()) for x in interdits
    )


def destinataires(m):
    headers = []
    for k in ("to", "cc", "bcc"):
        value = m[k]
        if not isinstance(value, str) or "\n" in value or "\r" in value:
            raise ValueError()
        if value:
            headers.append(policy.default.header_factory(k, value))
    if "raw" in m:
        msg = Parser(policy=policy.default).parsestr(m["raw"], headersonly=True)
        if msg.defects:
            raise ValueError()
        for k in ("to", "cc", "bcc"):
            headers.extend(msg.get_all(k, []))
    if not headers:
        raise ValueError()
    for h in headers:
        if h.defects:
            raise ValueError()
        for a in h.addresses:
            if not a.domain or not a.username:
                raise ValueError()
            yield a.addr_spec.strip().casefold()


@dataclass
class Thunderbird:
    declares: set
    inventaire: object
    page: object

    def absent(self, adresse):
        try:
            declares = frozenset(self.declares)
            if not declares or declares != self.inventaire():
                return None
            versions = {}
            for dossier in sorted(declares):
                vus = set()
                while True:
                    p = self.page(dossier, len(vus))
                    if (
                        p["truncated"] is not False
                        or type(p["hasMore"]) != bool
                        or not isinstance(p["messages"], list)
                        or p["version"] is None
                        or versions.setdefault(dossier, p["version"]) != p["version"]
                    ):
                        return None
                    for m in p["messages"]:
                        if not m["id"] or m["id"] in vus:
                            return None
                        vus.add(m["id"])
                        if adresse.strip().casefold() in destinataires(m):
                            return False
                    if not p["hasMore"]:
                        break
                    if not p["messages"]:
                        return None
            return (
                True
                if self.inventaire() == declares
                and all(self.page(d, 0)["version"] == v for d, v in versions.items())
                else None
            )
        except (
            KeyError,
            ValueError,
            TypeError,
            AttributeError,
            IndexError,
            OSError,
            RuntimeError,
        ):
            return None

    def initial(self, adresse, interdits, eligible):
        for valeur in (
            lambda: eligible(adresse),
            lambda: domaine(adresse, interdits),
            lambda: self.absent(adresse),
        ):
            ok = valeur()
            if ok is not True:
                return ok
        return True
