# Plan d’implémentation — Prospection IA des PME marocaines

**16 décembre 2026** · Cible Spec Kit `003-prospection-ia` · Branche Git observée `main` · [Spécification](spec.md) · [Mandat](prompts/plan-apres-validation.md)

## Synthèse

Le consultant configure son plan dans Twenty et choisit les personnes. Un graphe Zeroshot de pilotage réserve un seul dossier et confie son traitement au graphe individuel. Recherche entreprise et Buyer Persona travaillent en parallèle. Des scripts confrontent les preuves et contrôlent la cible avant la décision commerciale. Après rédaction et revue, seul le Sender peut demander le départ au service verrouillé. Le journal SQLite permet de reprendre au dernier résultat certain et de restaurer les reports dans Twenty.

## Contexte technique

Application Twenty et SDK 2.26.0 en TypeScript 5.9 et React, fonctions serveur, FastAPI, Python 3.12, Pydantic v2 strict et SQLite sur un hôte Linux. Zeroshot 17.6.1 et Codex natif. Vitest pour le module, pytest pour les scripts, DeepEval pour les six rôles et double lecture métier pour les douze messages. Un dossier actif, vingt opérations de recherche nouvelles au maximum, un plafond local au jour du plan et moins de deux minutes pour retrouver un motif après rétablissement.

**Phase 0.** Les [résultats de faisabilité](research.md) identifient les mécanismes réutilisables et les preuves manquantes. Les arbitrages validés sont couverts par la spécification. Les limites des connecteurs conditionnent l’activation. Conserver les scénarios sur doubles, aucune écriture réelle, aucun changement de réglage.

**Phase 1.** Le [modèle](data-model.md) fixe les invariants. Les contrats couvrent [Twenty et les graphes](contracts/graphes.md), [les rôles](contracts/agents.md), [le départ](contracts/depart.md) et [l’évaluation](contracts/evaluation.md). Le [guide](quickstart.md) distingue les contrôles exécutables aujourd’hui et les essais futurs.

## Contrôle constitutionnel avant et après conception

| Principe de la [constitution 1.0.0](../../.specify/memory/constitution.md) | Avant recherche | Après conception |
|---|---|---|
| I | Conforme, extension de l’application Twenty | Conforme au plan, interfaces SDK identifiées. Recette de sélection concurrente requise. |
| II | Conforme, orchestration Zeroshot exclusive | Conforme au plan, agents natifs et scripts distincts. Aucun lancement Codex par Python. Vérifier les liaisons et l’isolation à l’exécution. |
| III | Conforme, TDD exigé | Pour chaque comportement script, conserver échec pytest initial, succès minimal, puis succès après refactorisation et non-régression. |
| IV | Conforme, DeepEval réservé aux agents | Six rôles, critères exacts et métier, rapport par couple. Les tests pytest ne jugent aucun agent. |
| V | Conforme, réutilisation par contrat | Stockage, outils, projections et graphes dédiés. Rejouer les tests sectoriels et préserver import et Dernier essai. |

Aucune dérogation de conception. La revue d’intégration devra joindre le manifeste Twenty, les configurations typées, les résultats de tests et les traces DeepEval. Une capacité non démontrée garde l’action correspondante inactive.

## Organisation du dépôt

| Chemin cible depuis la racine | Responsabilité |
|---|---|
| specs/003-prospection-ia/ | plan.md, research.md, data-model.md, contracts/ et quickstart.md |
| apps/twenty/src/{objects,commands,components,logic,views}/ | Statut, sélection, pilotage, détail et fonctions autorisées |
| graphs/prospection-pilotage/ et graphs/prospection-individuelle/ | graph.json et runtime.json par graphe, entrées et sorties explicites |
| src/enrich/{worker,zeroshot,storage,api,crm}.py | Réutiliser transport, transactions, réveil et relais authentifié via points d’extension |
| src/enrich/prospection/ | Modèles, scripts de nœuds, sélection, preuves, classement, contrôles, journal, synchronisation et services bornés |
| tests/unit/prospection/, tests/integration/prospection/, apps/twenty/tests/ | Doubles, concurrence, pannes, parcours et interface |
| evaluation/prospection/ | Consommation DeepEval des traces natives isolées du catalogue versionné |

## Traçabilité fonctionnelle

Les colonnes Contrat renvoient aux fichiers de même nom dans contracts/ ou au [modèle de données](data-model.md). Les références SC renvoient aux manipulations du guide.

| Exigence | Composant | Contrat | Preuve de recette |
|---|---|---|---|
| FR-001 | Configuration Twenty | graphes | SC-001, plan incomplet ou nul |
| FR-002 | Commande et pilotage | graphes, modèle | SC-001, lot, ordre, retrait et reprise |
| FR-003 | Registre de capacité | depart | SC-001, solde et refus tardif |
| FR-004 | Réservation globale | depart, modèle | SC-001 et SC-003, verifier_nominatif avant recherche et nouveau verdict après correction |
| FR-005 | Synchronisation | graphes | SC-005, bloquer le suivant jusqu’à confirmation |
| FR-006 | Recherche | agents | SC-003, homonymes et preuves datées |
| FR-007 | Recherche et curseur | graphes | SC-004, ordre, arrêt et budget |
| FR-008 | Cache entreprise | modèle | SC-003, événement annoncé, péremption et séparation des fonctions |
| FR-009 | Régulateur TinyFish | graphes | SC-004, délais et renouvellement |
| FR-010 | Consolidation et CRM | graphes | SC-003, onze corrections distinctes et absence de mutation personnelle avant arbitrage de cible |
| FR-011 | Décideur | agents | SC-002, données, processus et décision humaine |
| FR-012 | classer_angles | agents, evaluation | SC-002, quatre gagnants possibles, égalités et neutralité |
| FR-013 | Validation décision | agents | SC-002, dossier inexploitable ou profil absent |
| FR-014 | Ressources versionnées | modèle | SC-006, activation puis retrait du profil en V1 à V3, résolution idempotente sur nouvelle révision |
| FR-015 | Writer et assemblage | agents | SC-002, niveaux et seuil de 120 mots |
| FR-016 | Reviewer | agents | SC-002 et SC-006, deux lectures, verdict et contexte |
| FR-017 | Compteurs de corrections | modèle, evaluation | SC-006, troisième refus et JSON invalide en V3 |
| FR-018 | Validation et Sender | depart | SC-006, dix départs et mutations |
| FR-019 | depart_controle | depart | SC-001, arbitrage SQLite de l’engagement avec le retrait et avec la désinscription, expiration avant engagement puis entre engagement et appel |
| FR-020 | Historique global | depart | SC-005, domaine, copies et pages tronquées |
| FR-021 | Journal fournisseur | depart | SC-001 et SC-005, trois refus, acceptation et référence |
| FR-022 | Réveil et rapprochement | depart | SC-005, trois interruptions et trois échéances |
| FR-023 | Tableau et détail | graphes, modèle | SC-005, dix statuts, motif et durée |
| FR-024 | Orientation et vérificateur | agents, depart | SC-007, boîte unique et verdicts |
| FR-025 | Identité et invitation | graphes | SC-008, précocité, indépendance et limite |

## Critères de sortie de la recette

| Critère | Composant et contrat | Résultat exigé |
|---|---|---|
| SC-001 | Pilotage et depart | 100 fiches dont 20 doublons, zéro violation de cible, capacité ou plage. Pilotage seul en T034, validation complète en T079 après raccordement du Sender |
| SC-002 | Writer, Reviewer et evaluation | 12 sur 12 conformes, au moins 10 accords indépendants sur 12 |
| SC-003 | Consolidation et graphes | 11 corrections justifiées, aucune correction abusive |
| SC-004 | Régulateur et graphes | Cycle complet gratuit, aucune attente assimilée à une absence |
| SC-005 | Journal, depart et détail | Aucune resoumission ni référence perdue, consultation en moins de deux minutes |
| SC-006 | Validation et depart | 10 sur 10 sans approbation, zéro texte refusé ou modifié |
| SC-007 | Orientation et depart | Une seule demande admissible, aucun repli |
| SC-008 | Persona et graphes | Invitation précoce sans note, zéro doublon et zéro rattrapage |
