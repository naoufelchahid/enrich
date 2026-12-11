# Plan d'implémentation · Recherche par secteur

**Fonctionnalité** `001-recherche-par-secteur` · **Date** 2026-12-10 · [Spécification](spec.md)

**Branche Git** Aucune dans cet espace de travail. Spec Kit résout le dossier par `.specify/feature.json`.

## Résumé

Une application installable dans Twenty permet au compte autorisé de lancer une recherche de contacts, de consulter sa fiche et de retrouver l'historique. Un service Python valide et enregistre les demandes, puis démarre un seul graphe Zeroshot à la fois. Les quatre scripts collectent les résultats Apify, écartent les lignes sans e-mail, vérifient les adresses et importent les contacts admissibles. La fiche présente les métriques et les écritures confirmées. Le service purge l'archive brute après 30 jours.

## Contexte technique

| Sujet | Choix |
|---|---|
| Langages et versions | Python 3.12 côté service et scripts, TypeScript côté Twenty, Zeroshot 17.6.1 comme référence initiale. |
| Dépendances | FastAPI, client Python Apify, validation JSON Schema, client HTTP Twenty et SDK Twenty compatible avec l'instance déployée. |
| Stockage | SQLite persistante pour la file et le journal d'import, SQLite temporaire par run, archive JSON sur volume persistant et objets CRM Twenty pour l'historique visible. |
| Tests | pytest pour les tests unitaires Python en TDD. Fixtures, paramétrage, SQLite temporaire, horloge contrôlée et doubles des intégrations. Suite pytest d'intégration et recette sur un espace Twenty de test. |
| Déploiement | Application installée dans Twenty et service Linux avec worker unique, Zeroshot local et accès aux API Twenty et Apify depuis le serveur. Le proxy HTTPS termine TLS hors développement local et transmet l’appel à FastAPI sur l’interface locale. |
| Périmètre et objectifs | Un utilisateur, une campagne active, volume proposé de 100 contacts modifiable, confirmation après admission durable, premier lancement et ouverture de fiche en moins de trois minutes lors de la recette. |
| Contraintes | Délai de démarrage configurable de cinq minutes par défaut dès la réservation du créneau, délai d’exécution configurable de deux heures par défaut dès le démarrage effectif, file FIFO, conservation du JSON brut 30 jours et import sur verdict exact `ok`. |

## Vérification de la constitution

| Principe | Avant recherche | Après conception |
|---|---|---|
| I. Module Twenty | Le formulaire et l'historique sont intégrés au CRM. | Les points d'extension documentés, l'autorisation et la recette sur la version cible figurent dans le [contrat Twenty](contracts/twenty.md). |
| II. Graphe Zeroshot | Les quatre responsabilités de la spécification ont chacune un nœud script. | Le [contrat du graphe](contracts/graphe.md) décrit les échanges et les sorties d'échec. |
| III. TDD Python | pytest est retenu pour tout comportement Python ajouté ou modifié. | Le [guide de validation](quickstart.md) donne les commandes et les régressions à couvrir, avec le cycle rouge, vert, refactorisation. |
| IV. DeepEval | La fonctionnalité prévoit quatre nœuds script. | La composition du graphe est confirmée. DeepEval s'applique aux ajouts ou modifications de nœuds agents Codex. |
| V. Modules et interfaces | L'application, le service et les scripts ont des responsabilités définies. | Les contrats de lancement, de graphe et de CRM fixent les interfaces. Les schémas et exemples existants servent de références. |

## Structure du projet

```text
specs/001-recherche-par-secteur/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── lancement.md
    ├── graphe.md
    └── twenty.md
```

### Structure cible

```text
apps/twenty/
└── src/                    # Campagne, navigation, pages, formulaire et fonction de lancement
graphs/recherche-par-secteur/
└── graph.json              # Chaîne Zeroshot des quatre scripts
src/enrich/
├── api.py                  # API d'admission et opérations internes d'import
├── config.py               # Configuration partagée, délais et chemins persistants
├── criteria.py             # Validation et canonicalisation des critères de lancement
├── storage.py              # File FIFO, réservation, journal d'import et projections à publier
├── zeroshot.py             # Soumission, observation, arrêt et réconciliation des runs
├── run_data.py             # SQLite par run, registre d'archives et nettoyage
├── retention.py            # Purge rejouable des archives échues
├── worker.py               # File FIFO, intégration Zeroshot, échéance et purge
├── crm.py                  # Opérations Twenty et réconciliation
└── nodes/
    ├── protocol.py            # Échanges JSON et validation des références d'artefacts
    ├── collect.py
    ├── filter_emails.py
    ├── verify.py
    └── import_contacts.py
tests/
├── unit/
└── integration/
pyproject.toml
```

## Phase 0 · Décisions

Les preuves de compatibilité et les choix techniques sont regroupés dans [research.md](research.md). Au début de l'implémentation, confirmer la version de l'instance Twenty et les droits de la fonction serveur. T002 doit démontrer sur l’instance cible qu’une personne et une entreprise créées peuvent être retrouvées après une réponse perdue grâce à un identifiant fourni à la création ou à une clé d’import unique et relisible.

Pour une personne et pour une entreprise, T002 vérifie également quelle preuve fournie par l’instance cible établit qu’une demande de création a définitivement échoué et ne peut plus créer de fiche. Une lecture vide de l’identité stable, même répétée, laisse l’écriture incertaine. Consigner dans `quickstart.md` les observations qui permettent de confirmer une création et celles qui permettent de conclure à son échec définitif. Si l’une de ces conclusions ne peut pas être établie sur l’instance cible, réviser le contrat de clôture et le plan avant T027, T028 et T029.

T003 doit démontrer avec Zeroshot 17.6.1 la reprise d’une soumission incertaine par la même clé, l’identification du démarrage effectif et la capacité à établir qu’aucune soumission ne peut encore démarrer ou à confirmer l’arrêt du run. Vérifier également le passage du fichier privé au script d’import. Valider T003 avant T015, T016 et T031. Si une vérification échoue, réviser le contrat et le plan concernés avant d’engager les tâches qui en dépendent. Les tâches indépendantes peuvent avancer.

## Phase 1 · Conception

1. **Twenty et admission** — Définir l'objet Campagne, la navigation, l'historique, le formulaire et la fiche. Appliquer `ui-ux-pro-max` à la conception et à la revue des trois vues. Réutiliser l’identifiant de soumission en cas de double clic. Après une réponse indéterminée, y compris un `503` sans `admission_refused`, ouvrir la fiche « Admission à confirmer » et permettre de rejouer les critères enregistrés avec le même identifiant. Confirmer après enregistrement durable et préserver la campagne déjà admise lors d’un conflit `409`. FR-001, FR-002, FR-003, FR-009 et FR-011. [Contrat de lancement](contracts/lancement.md) · [Contrat Twenty](contracts/twenty.md)
2. **File, délai et conservation** — Démarrer la première demande admissible, retrouver une soumission Zeroshot incertaine avec la même clé et traiter les suivantes dans l'ordre. À échéance avant démarrage, arrêter toute soumission et réconcilier la clé pour établir l’absence de run ou son arrêt. À échéance d’exécution, révoquer le jeton du run, arrêter le graphe et réconcilier les écritures engagées. Projeter l’indication de réconciliation dans Twenty, conserver le motif et la prochaine vérification en SQLite et reprendre les vérifications après redémarrage, avec un délai croissant jusqu’à un plafond configurable. Clore le bilan avant de libérer le créneau. Purger les archives arrivées à échéance, y compris après redémarrage. En cas d’interruption avant échéance, utiliser le même mécanisme persistant de révocation, de réconciliation et de libération du créneau que pour une expiration. Conserver comme cause d’échec l’interruption à l’étape concernée. FR-003, FR-004 et FR-009. [Modèle de données](data-model.md)
3. **Collecte, filtre et vérification** — Archiver avant filtrage sur le volume persistant, exposer une référence distincte des fichiers temporaires, mesurer la couverture, écarter les e-mails absents et rapprocher les verdicts par adresse normalisée. Le graphe publie les catégories, les métriques et le jeu de lignes admissibles. FR-004, FR-005, FR-006 et FR-010. [Contrat du graphe](contracts/graphe.md)
4. **Import et bilan** — Authentifier les opérations avec le jeton de la réservation active, retenir la première ligne admissible par adresse principale normalisée dans l’ordre source, préserver les fiches reconnues, réconcilier tout résultat incertain avant une relance autorisée, puis publier les compteurs et liens confirmés. FR-007, FR-008, FR-009 et FR-010. [Contrat Twenty](contracts/twenty.md) · [Guide de validation](quickstart.md)

Pour T027 à T029 sur Twenty 2.26.0, appliquer la branche de réconciliation persistante du contrat Twenty à toute réponse perdue suivie d’une lecture vide. La clôture automatique sur preuve négative reste désactivée sur cette cible.
