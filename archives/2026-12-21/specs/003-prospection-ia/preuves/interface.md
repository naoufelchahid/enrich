# Interface Twenty · Recette du 17 décembre 2026

Node 24.14.0, SDK Twenty 2.26.0, Vitest 4.1.9. Exécution depuis le répertoire de l’application. Le CLI lancé avec npm --prefix depuis la racine choisissait la racine pour le manifeste. Cette tentative a été interrompue et le guide corrigé.

| Contrôle | Résultat |
|---|---|
| Suite complète sans instantanés | 49 réussites, 1 ignoré dans 11 fichiers |
| Suite complète avec les trois instantanés Python SC-005 | 52 réussites, 1 ignoré dans 11 fichiers, 27,87 s |
| Manifeste, fichiers de l’application et vérification TypeScript | Compilation réussie, 27 fichiers sous apps/twenty/.twenty/output |

Les deux passages incluent les régressions du module sectoriel. Le test de reprise sur campagne installée de record.test.tsx exige ENRICH_TEST_TWENTY_CAMPAIGN et des accès réels. Il reste ignoré hors ligne. Aucun déploiement.

Les instantanés du journal simulé ont permis de retrouver le statut, le motif et la référence après les trois interruptions. Les mesures cumulent synchronisation, lecture locale et rendu React statique. Elles excluent la navigation humaine et le réseau.

| Interruption | Temps |
|---|---:|
| Avant engagement | 32,5 ms |
| Après appel | 37,2 ms |
| Avant report | 27,1 ms |

## Reproduction depuis la racine

```bash
export ENRICH_RECETTE_SC005="$(mktemp -d)"
.venv/bin/python -m pytest -q tests/integration/prospection/test_reprise.py
(cd apps/twenty && npm test -- --maxWorkers=2 --reporter=verbose --silent=false && npm run build)
```

La concurrence des écritures, les droits effectifs, le statut initial des anciennes personnes et le passage obligatoire de toutes les sélections et désinscriptions par le journal restent à vérifier sur une instance qualifiée.
