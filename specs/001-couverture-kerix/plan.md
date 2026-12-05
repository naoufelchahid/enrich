# Plan d’implémentation — Couverture d’une rubrique Kerix

**Branche Git** `main` · **Fonctionnalité Spec Kit** `001-couverture-kerix` · **Date** 3 décembre 2026 · [Spécification](spec.md)

## Synthèse

Figer la population Kerix avant la première dépense, puis travailler uniquement sur les entreprises encore éligibles. Le service Python conserve les preuves et réserve chaque passage en SQLite. Zeroshot orchestre la recherche de contacts et la préparation des brouillons. Twenty présente la couverture et permet de reprendre les dossiers. Le worker conserve la responsabilité de la transmission. La conception est prête pour le découpage en tâches. L’intégration du nouvel orchestrateur dépend de la disposition architecturale décrite ci-dessous.

## Contexte technique

| Élément | Choix de conception |
| --- | --- |
| Exécution | Service Python 3 sur Linux et volume SQLite persistant, compatible avec le service et l’ordonnanceur existants. Pour le module intégré à Twenty, application TypeScript avec composant de campagne et données CRM. Épingler le SDK compatible avec le workspace de recette lors de la création du module. |
| Graphe et dépendances | Profils natifs Zeroshot versionnés pour Kerix et les brouillons. Codex Server App pour développer les agents. Browsentic pour la recherche métier. LangGraph 1.2.24 est la dépendance du parcours historique. |
| Collecte et vérification | Lecteur Kerix paginé, client Apify existant étendu aux lots et au rapprochement des soumissions. Adaptateurs de données spécifiques à chaque acteur. Paramétrer le moteur effectif du second avis avant activation. |
| Persistance | Journal SQLite privé et migrations additives. Une projection Twenty par entreprise de campagne. Les données d’exécution et preuves restent lisibles après une panne de CRM. |
| Charge et coût | Une rubrique complète, pagination des résultats et lots par acteur. Le jeu de recette compte 100 entreprises. Trois recherches de contacts et deux vérifications maximum par entreprise, plus la résolution SERP distincte. Aucun objectif de latence ni taux de couverture garanti. |
| Tests | `unittest`, SQLite temporaire, réponses fournisseurs, CRM, agents, navigateur et transport contrôlés. Recette du module dans un workspace Twenty de test. Les contrôles statiques de graphe précèdent l’exécution des agents natifs. |

## Contrôle de la constitution

| Disposition | Avant recherche | Après conception |
| --- | --- | --- |
| I · Twenty comme interface principale | Requis pour la configuration, le lancement, le bilan et la reprise. | Le contrat du module expose les actions et l’accès à l’inspection du graphe. L’acceptation se fait depuis Twenty. |
| II · Intégrations en modules | Les adaptateurs externes doivent être isolés et configurables depuis Twenty. | Le module porte paramètres, état et vues. Les accès Kerix, Apify et CRM passent par des adaptateurs testables. |
| IV · Développement avec Codex Server App | Applicable aux rôles natifs, y compris la résolution de domaine. | Prévoir le développement avec Codex Server App, les instructions versionnées et les tests des sorties de chaque rôle. |
| V · TDD | Applicable à chaque changement applicatif, migrations et interfaces comprises. | Chaque incrément ci-dessous débute par un test rouge à sa frontière, puis implémentation minimale et refactorisation. |
| Architecture et gouvernance | Le principe III est retiré. La section « Architecture technique » attribue toujours les workflows en arrière-plan à LangGraph. La spécification demande de traiter cet écart avant intégration. | La conception isole le choix du moteur par campagne. **Intégration de Zeroshot bloquée** tant que la disposition concernée et la décision entre composants ne sont pas alignées. L’ADR est proposé, son adoption reste à obtenir. |

La recherche et la conception documentaire peuvent aboutir sous cette condition. La revue d’intégration devra constater la mise en cohérence du texte, l’acceptation de l’ADR et la réussite de la recette. [Constitution en vigueur](../../.specify/memory/constitution.md) · [ADR proposé](../../docs/adr/0001-orchestration-couverture-kerix.md)

## Structure du projet

| Emplacement | Travail prévu |
| --- | --- |
| `prospection/campagne.py`, `prospection/collecte.py`, futur `prospection/couverture/` | Introduire le mode Kerix, l’instantané, les adaptateurs, le journal des passages et la sélection déterministe. Réutiliser le client HTTP et le suivi de run. |
| `prospection/verification.py`, `prospection/admission.py`, `prospection/twenty.py` | Historiser verdicts et preuves, étendre l’identité au cas sans LinkedIn, effectuer la projection et reprendre un import sans perdre le lien CRM. |
| Futur `modules/twenty/couverture-kerix/` | Application Twenty, objet campagne–entreprise, paramètres, lancement, reprise, graphique et listes filtrées. Les actions du module authentifiées pour le workspace transmettent des commandes au service associé. |
| Futur `prospection/zeroshot/`, `prospection/graphe.py`, `prospection/service.py` | Versionner les deux graphes de production et leur runtime, adapter le chargeur, la sélection du seul destinataire retenu et le cache de simulation. |
| `prospection/worker.py`, `prospection/transport.py` | Garder réservations, reçus et reprise. Étendre le contrôle CRM à l’identité prouvée sans LinkedIn et aux verdicts normalisés. |
| `prospection/tests/`, `docs/propositions/zeroshot/` | Ajouter les tests de contrat et de bout en bout sous le premier chemin. Le second fournit les graphes, entrées et tests de maquette de référence. |

### Livrables de conception

La [recherche](research.md) justifie les choix et alternatives. Le [modèle de données](data-model.md) fixe les clés, transitions et règles de migration. Les contrats couvrent les [lots et le classement](contracts/lots-et-classement.md), le [module Twenty](contracts/module-twenty.md) et la [remise au worker](contracts/admission-worker.md). Le [guide de recette](quickstart.md) donne les commandes disponibles et les scénarios d’intégration à réaliser.

### Ordre de réalisation et preuves attendues

| Incrément | Première preuve à écrire | Dépendances et exigences |
| --- | --- | --- |
| 1. Figer la cible | Deux pages, doublon et coupure de pagination. Un seul instantané complet, même après reprise. Les homonymes restent au bilan. | Fondement du comptage et des lots. FR-001, FR-002. |
| 2. Journaliser et sélectionner | Deux appels concurrents et une réponse au démarrage perdue. Une seule réservation par entreprise/passage, puis relecture du run et du dataset. | Après 1. FR-003, FR-006 à FR-008, FR-011, FR-013. |
| 3. Classer et admettre | Matrice A/B, verdicts contradictoires, catch-all, générique, repli sans LinkedIn. Contrôler le contenu des lots et l’arrêt dès admission. | Après 2. FR-004, FR-005, FR-009, FR-010, FR-012. |
| 4. Projeter dans Twenty | Rejouer un import dont la réponse a été perdue, préserver les statuts et cliquer les cinq parts du jeu 45/100. | Après 1 pour le tableau, après 3 pour l’identité et les écritures. FR-013 à FR-015. |
| 5. Remettre au worker | Un élu sans LinkedIn traverse le parcours avec preuves, une correction ouvre une nouvelle revue, un incident de synchronisation garde le reçu. | Après 3 et 4. FR-016 à FR-020. Comparer les campagnes historiques avant bascule. |

## Écart architectural et bascule

Activer le moteur par campagne après levée de la condition constitutionnelle. Garder la version du graphe avec l’instantané et les résultats. La validation commence avec fournisseurs et transport simulés, puis vérifie le module Twenty, les agents et le navigateur dans l’environnement d’intégration. En cas de retrait, suspendre les nouveaux lots Kerix et traiter les effets déjà engagés depuis le journal. L’unicité des réservations doit rester vérifiée sur une reprise et sur deux exécutions concurrentes. [Décision et alternatives](../../docs/adr/0001-orchestration-couverture-kerix.md)


## Amendement T014 — Agent de résolution de domaine

Décision du 5 décembre 2026 : confier le rattachement des résultats SERP à un agent dédié, plutôt que poursuivre les corrections des heuristiques textuelles sensibles à la ponctuation. Ce jugement doit être motivé et sourcé et permettre l’abstention ; il ne garantit pas à lui seul la justesse. Introduire un rôle dédié au rattachement SERP avec instructions versionnées et sortie structurée. Conserver dans le service la validation des sources et domaines fournis, les transitions, l’idempotence et les plafonds. Le site indiqué par Kerix conserve le parcours prévu. Mettre à jour le graphe et le contrat d’appel lors de l’implémentation de T014 ; aucun nouveau run n’est lancé par cet amendement documentaire. Prévoir les tests de contrat avec agent contrôlé et une évaluation réelle des contre-exemples FR-002 avant T015. L’ajout de ce rôle ne lève pas la condition d’intégration de Zeroshot décrite ci-dessus.
