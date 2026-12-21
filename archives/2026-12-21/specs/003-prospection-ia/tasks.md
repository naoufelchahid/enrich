# Tâches — Prospection IA des PME marocaines

[Spécification](spec.md) · [Plan](plan.md) · [Faisabilité](research.md) · [Modèle](data-model.md) · [Recette](quickstart.md) · [Constitution](../../.specify/memory/constitution.md)

Les chemins de travail partent de la racine. Les quatre histoires ont la priorité P1. Chaque groupe contigu [P] commence après ses prérequis et permet de travailler sur des fichiers distincts. Les autres tâches suivent l’ordre indiqué. Pour chaque script, obtenir d’abord un échec pytest sur le comportement ciblé, le faire passer puis refactoriser et rejouer les tests. Tester les interfaces avec Vitest. Réserver le jugement des six agents à DeepEval sur les traces de nœuds natifs. Utiliser des données fictives, des connecteurs simulés et une horloge contrôlée pour toute la recette.

Les citations Entité.champ reprennent les libellés français du tableau [Entités](data-model.md#entités). Les champs regroupés sont cités séparément. Les variantes et clés JSON des agents suivent [les contrats](contracts/agents.md).

## Phase 1 — Préparation

- [X] T001 [P] Déclarer Pydantic v2 directement pour Python 3.12 et épingler DeepEval dans un extra de test isolé de `pyproject.toml`. Vérifier la résolution avec FastAPI.
- [X] T002 [P] Rejouer le bloc de référence de `specs/003-prospection-ia/quickstart.md` sur l’environnement existant et consigner les 51 résultats, les 194 couples et les 137 séquences dans `specs/003-prospection-ia/preuves/reference.md`.
- [X] T003 [P] Vérifier le SDK et le moteur 2.26.0 de `apps/twenty/package.json`, les commandes sur sélection et les capacités de filtrage de `apps/twenty/src/logic/recordSendAttempt.ts`. Consigner les limites de concurrence et de lot dans `specs/003-prospection-ia/preuves/twenty.md`.
- [X] T004 Préparer base éphémère, horloge, doubles de transport et refus des connexions réelles dans `tests/fixtures/prospection.py`. Vérifier leur isolation entre deux dossiers fictifs.

## Phase 2 — Socle bloquant

### Contrats et tests initiaux

- [X] T005 [P] Écrire les tests de migration depuis une base sectorielle, verrou concurrent, transaction interrompue, résultat obsolète et report atomique dans `tests/unit/prospection/test_journal.py`.
- [X] T006 [P] Tester enveloppes strictes, mauvaise révision, entrée invalide, compteur de réparation persistant et refus des champs supplémentaires sur JSON synthétique dans `tests/unit/prospection/test_enveloppes.py`.
- [X] T007 [P] Tester la clé de lancement perdue, le retour intergraphes périmé et les liaisons agent sans commande avec un moteur simulé dans `tests/integration/prospection/test_runtime.py`.
- [X] T008 [P] Tester le chargeur de catalogue, la confidentialité des attentes, les collisions d’ID et les réponses simulées manquantes dans `tests/unit/prospection/test_catalogue.py`. Limiter pytest au fonctionnement du banc.
- [X] T009 [P] Tester les droits du membre, la portée par espace, les clés idempotentes et les conflits des routes de [graphes.md](contracts/graphes.md) dans `tests/integration/prospection/test_acces.py`.

### Construction

- [X] T010 Créer les tables dédiées et migrations rejouables dans `src/enrich/prospection/journal.py` en réutilisant `src/enrich/storage.py`. Réserver sous transaction courte et contrôler la génération active. [data-model.md](data-model.md#entités) — `Parcours.ID`, `Parcours.sélection d’origine`, `Parcours.entreprise initiale`, `Parcours.révision`, `Parcours.mode`, `Parcours.cible`, `Parcours.étape certaine`, `Parcours.motif`, `Parcours.échéance`, `Parcours.références des ressources Git`, `Parcours.état de report`, `Parcours.verrou actif`, `Parcours.exécution`, `Parcours.génération`.
- [X] T011 Persister les entrées, résultats horodatés avec producteur, empreintes, références et reprise conditionnelle dans `src/enrich/prospection/etapes.py`. [data-model.md](data-model.md#entités) — `Étape.parcours`, `Étape.révision`, `Étape.nœud`, `Étape.opération`, `Étape.clé de lancement`, `Étape.ID Zeroshot`, `Étape.entrée`, `Étape.résultat`, `Étape.erreurs`, `Étape.durée`, `Étape.curseur`, `Étape.version du texte`. [data-model.md](data-model.md#entités) — `Résultat.parcours`, `Résultat.révision`, `Résultat.producteur`, `Résultat.date`, `Résultat.empreinte`, `Résultat.références des entrées`.
- [X] T012 Enregistrer événement et projection à acquitter dans `src/enrich/prospection/reports.py`, puis exposer la lecture du dernier état certain. [data-model.md](data-model.md#entités) — `Événement.opération`, `Événement.personne`, `Événement.date`, `Événement.motif`, `Événement.étape`, `Événement.référence de tentative`. [data-model.md](data-model.md#entités) — `Report.opération`, `Report.version projetée`, `Report.accusé`, `Report.incident`.
- [X] T013 Construire les enveloppes Pydantic et deux scripts distincts de validation dans `src/enrich/prospection/enveloppes.py`, `src/enrich/prospection/entree.py` et `src/enrich/prospection/sortie.py`. Appliquer [data-model.md, Compteurs.Format](data-model.md#compteurs-persistants-indépendants) et FR-017, sans outils lors des réparations. Donner priorité aux effets potentiels.
- [X] T014 Monter le routeur authentifié de `src/enrich/prospection/api.py` dans `src/enrich/api.py` et le relais de `apps/twenty/src/logic/prospection-access.ts` avec droits par personne, versions attendues, rejeu et erreurs du contrat.
- [X] T015 Adapter le transport dans `src/enrich/zeroshot.py` et le réveil dans `src/enrich/worker.py`. Distinguer scripts et agents natifs, retrouver une exécution par clé et suspendre un lancement ambigu. Laisser au graphe les décisions de routage.
- [X] T016 Figer profil, prompts, skills et règles par révision Git dans `src/enrich/prospection/ressources.py`. Tester d’abord dans `tests/unit/prospection/test_ressources.py` l’activation de v2, le retrait de v1, les dépendances invalidées et le maintien de l’historique FR-014. Implémenter la résolution idempotente FR-014 sous contrôle de la révision attendue. Tester le rejeu, deux résolutions concurrentes et le refus de changer de profil tant qu’une transmission reste possible. Après clôture durable sans appel selon FR-019, autoriser la résolution sur sélection active uniquement, sans rouvrir la tentative close.
- [X] T017 Isoler les capacités par rôle, parcours et révision dans `src/enrich/prospection/capacites.py`. Tester d’abord les accès directs, hérités, hors rôle et après reprise dans `tests/integration/prospection/test_capacites.py`. Fermer tout accès dont l’isolation reste indémontrée.
- [X] T018 Charger le catalogue dans `evaluation/prospection/catalogue.py` selon [evaluation.md](contracts/evaluation.md). Séparer fixture, environnement simulé et attentes privées, indexer par rôle et ID, isoler les variantes et signaler toute simulation incomplète.
- [X] T019 Préparer dans `evaluation/prospection/evaluate.py` la lecture DeepEval des traces natives, les assertions de séquence, arguments, références, champs, tailles et modifications, le jugement qualitatif motivé et le rapport par critère. Tester d’abord le lecteur sur traces synthétiques dans `tests/unit/prospection/test_lecture_traces.py`. Aucun script Python ne lance Codex.
- [X] T020 Créer le lanceur de recette Zeroshot dans `evaluation/prospection/run.sh` avec export des traces isolées pour DeepEval. Valider un graphe mixte hors ligne dans `tests/fixtures/prospection/runtime.json` et `tests/fixtures/prospection/graph.json` avec Zeroshot 17.6.1. Contrôler la portée des sessions, les refus effectifs et le nombre de tours de réparation dans `tests/integration/prospection/test_isolation.py`.

**Jalon** — Vérifier migrations, droits, reprise, isolation et séparation des données de recette avant les histoires.

## Phase 3 — US1 · Maîtriser les départs · P1 · MVP

**But** — Configurer le plan, choisir les contacts et réserver une personne éligible à la fois.

**Essai indépendant** — Sur 100 fiches dont 20 doublons et des résultats fournisseur simulés, vérifier le volet pilotage de SC-001, la sélection explicite, le report avant progression et les soldes après redémarrage.

### Tests

- [X] T021 [P] [US1] Tester GET et PUT /plan, POST /selection, GET /suivi et détail par personne, y compris conflit partiel d’un lot et retrait concurrent dans `tests/integration/prospection/test_pilotage_api.py`.
- [X] T022 [P] [US1] Tester ancienneté, dates absentes, ordre des ID, concurrence, plages, changement de jour, domaines, exclusions et adresse sans preuve dans `tests/unit/prospection/test_file.py`. Tester le retrait durable avant projection, le rejeu et le rejet d’une génération périmée. Tester la preuve nominative initiale exacte et une preuve liée à une autre adresse.
- [X] T023 [P] [US1] Simuler le volet pilotage de SC-001 dans `tests/integration/prospection/test_journee.py` avec deux réveils, réservation préalable, plafond incomplet ou nul, refus directs et tardifs, retrait et report indisponible.
- [X] T024 [P] [US1] Couvrir dans `apps/twenty/tests/prospection-selection.test.tsx` les anciennes fiches, Dernier essai, la sélection individuelle et en masse, le retrait tardif signalé sans confirmation d’annulation, les dix statuts et l’accès au détail.

### Réalisation

- [X] T025 [P] [US1] Modéliser le plan et calculer les créneaux du jour métier dans `src/enrich/prospection/plan.py` pour FR-001. [data-model.md](data-model.md#entités) — `Plan.espace`, `Plan.version`, `Plan.expéditeur`, `Plan.fuseau`, `Plan.jours`, `Plan.intervalles locaux`, `Plan.plafond`.
- [X] T026 [P] [US1] Implémenter les transitions de sélection et l’ordre FR-002 dans `src/enrich/prospection/selection.py`. Journaliser le retrait autorisé par génération selon [l’arbitrage du retrait](contracts/depart.md#arbitrage-du-retrait) avant projection CRM. [data-model.md](data-model.md#entités) — `Sélection.personne`, `Sélection.génération`, `Sélection.statut`, `Sélection.date de sélection`, `Sélection.auteur`, `Sélection.version CRM`, `Sélection.retrait`, `Sélection.parcours lié`.
- [X] T027 [P] [US1] Créer le registre global de cibles et le contrôle initial FR-004 dans `src/enrich/prospection/cibles.py`. Exiger la validation de la preuve initiale par verifier_nominatif dans `src/enrich/prospection/verification.py` selon [les contrôles de cible](contracts/depart.md#cibles). Exiger une preuve d’éligibilité incluant l’historique fourni par le port simulé. [data-model.md](data-model.md#entités) — `Cible.identifiant`, `Cible.révision`, `Cible.adresse exacte`, `Cible.clé`, `Cible.type`, `Cible.preuve de publication`, `Cible.contrôle positif`.
- [X] T028 [P] [US1] Construire le registre de capacité FR-003 dans `src/enrich/prospection/capacite.py`, avec mise à jour idempotente par tentative et libération prouvée. Exclure du solde consommé toute place libérée après clôture durable sans appel, y compris lors du recalcul après redémarrage. [data-model.md](data-model.md#entités) — `Tentative.tentative_id`, `Tentative.validation`, `Tentative.adresse`, `Tentative.jour`, `Tentative.fuseau`, `Tentative.instant`, `Tentative.état de place`, `Tentative.engagement`, `Tentative.résultat`, `Tentative.référence`, `Tentative.preuve fournisseur`.
- [X] T029 [US1] Déclarer dans `apps/twenty/src/objects/prospection-status.ts` et `apps/twenty/src/objects/prospection-plan.ts` les extensions Twenty, initialiser les fiches existantes et séparer sélection, version et historique de campagne.
- [X] T030 [US1] Écrire la lecture et les mutations conditionnelles dans `src/enrich/prospection/crm.py` et `apps/twenty/src/logic/prospection-selection.ts`. Vérifier les ID retournés, réconcilier une réponse perdue et préserver un choix concurrent. Pour chaque retrait individuel ou en lot, restituer le résultat durable de T026 même après perte de réponse. Vérifier que les écritures directes ne contournent pas la commande.
- [X] T031 [US1] Implémenter les scripts lire_plan, choisir, réserver et transmettre dans `src/enrich/prospection/pilotage.py`. Lier sélection, verrou et cible, vérifier le solde puis attendre confirmation FR-005 avant le suivant.
- [X] T032 [US1] Exposer plan, sélection, suivi paginé et historique individuel dans `src/enrich/prospection/api.py` et `apps/twenty/src/logic/prospection.ts`. Retourner les conflits par fiche et la capacité du jour.
- [X] T033 [US1] Ajouter les commandes SDK dans `apps/twenty/src/commands/prospection.ts` et `apps/twenty/src/commands/prospection-person.ts`, le plan et le tableau de bord dans `apps/twenty/src/components/Prospection.tsx`, le détail dans `apps/twenty/src/components/ProspectionDetail.tsx`. Prévoir une liste à cases si le SDK ne fournit qu’un ID.
- [X] T034 [US1] Décrire le pilotage dans `graphs/prospection-pilotage/graph.json` et `graphs/prospection-pilotage/runtime.json`, du journal à l’acquittement, avec un retour individuel simulé injecté par `tests/integration/prospection/test_journee.py`. Rejouer le volet pilotage de SC-001 et la recette Twenty. Laisser ouverts les contrôles de départ de T065 jusqu’à T079.

**Jalon** — Démontrer la file et ses soldes avec les doubles avant de brancher le parcours individuel.

## Phase 4 — US2 · Justifier la proposition faite à chaque PME · P1

**But** — Réunir les preuves, appliquer les corrections autorisées et produire une décision explicable ou une orientation.

**Essai indépendant** — Partir d’un parcours réservé fictif et arrêter avant rédaction. Vérifier les onze corrections SC-003, le quota SC-004, le choix reproductible et le signal SC-008.

### Tests et évaluations à préparer

- [X] T035 [P] [US2] Couvrir les entrées et sorties synthétiques Recherche, Persona et Décideur, les variantes partielles et les contradictions dans `tests/unit/prospection/test_modeles_recherche.py`. Accepter les cinq champs seuls du résultat orientation_standard et rejeter tout classement ou brief commercial dans ce mode. En commercial, refuser une évaluation manquante parmi les quatre.
- [X] T036 [P] [US2] Simuler ordre de recherche, péremption, changement de personne, limitation et renouvellement SC-004 dans `tests/integration/prospection/test_tinyfish.py`.
- [X] T037 [P] [US2] Tester SC-003, modifications concurrentes, adresses contradictoires, neutralisation après départ et réservation impossible dans `tests/integration/prospection/test_consolidation.py`. Simuler sur adresse corrigée un nouvel ok, invalid, une panne, une preuve absente, périmée, contradictoire, d’une autre clé ou révision. Vérifier zéro transfert du verdict initial et zéro poursuite sans nouvel ok. Couvrir les trois cas FR-024 de T047 et vérifier l’arrêt avant rédaction si la fin du poste est certaine sans nouvel employeur établi. Espionner les mutations CRM avec une proposition prête avant le retour Persona. Vérifier zéro écriture personnelle avant arbitrage, après départ ou sans contrôle nominatif valide, puis une seule par champ admis dans le cas éligible.
- [X] T038 [P] [US2] Tester SC-008 sur signaux injectés dans `tests/integration/prospection/test_invitation.py` en bloquant poste, publications et recherche. Couvrir homonyme, autre employeur, limite avant ou pendant, double signal et perte de réponse.
- [X] T039 [P] [US2] Étendre les tests du calcul dans `tests/unit/prospection/test_classement.py` avec permutations, doublon de même rang, axes nuls, besoin couvert, égalité et trace des finalistes. Utiliser le prototype comme référence.
- [X] T040 [P] [US2] Préparer les 25 cas Recherche et les 27 cas Persona dans `evaluation/prospection/collecte.py`. Compléter séparément les lectures simulées et séquences manquantes, contrôler l’absence de données nominatives dans les requêtes et les publications interdites.
- [X] T041 [P] [US2] Préparer les 34 cas Décideur dans `evaluation/prospection/decision.py`. Comparer les notes par angle, l’admissibilité, les hypothèses et le départage des douze variantes, compléter les inconnues facultatives et le témoin déjà couvert.

### Réalisation

- [X] T042 [US2] Définir ResearchInput, ResearchResult, PersonaInput et PersonaResult dans `src/enrich/prospection/collecte.py` selon [agents.md](contracts/agents.md). Séparer les faits d’entreprise réutilisables des observations individuelles FR-006 et FR-008. [data-model.md](data-model.md#entités) — `Preuve.ID`, `Preuve.entreprise`, `Preuve.personne`, `Preuve.portée`, `Preuve.nature`, `Preuve.URL`, `Preuve.extrait`, `Preuve.consultation`, `Preuve.publication`, `Preuve.événement`.
- [X] T043 [US2] Implémenter le régulateur persistant de search et fetch_content dans `src/enrich/prospection/tinyfish.py`, avec réservation atomique, coût incertain, curseur par opération, plafond du dossier, délais FR-009 et suspension sur quota inconnu. [data-model.md](data-model.md#entités) — `Quota.compte`, `Quota.produit`, `Quota.fenêtres`, `Quota.solde`, `Quota.prochain instant`, `Quota.délai précédent`. [data-model.md](data-model.md#entités) — `Appel.opération`, `Appel.dossier`, `Appel.rang`, `Appel.requête`, `Appel.URL`, `Appel.réservation`, `Appel.résultat`, `Appel.couverture`.
- [X] T044 [US2] Intégrer la bibliothèque marocaine et la couverture FR-007 dans `src/enrich/prospection/recherche.py`. Contrôler la fraîcheur, les étapes obligatoires, le budget et les URL déjà traitées avant de reconstituer l’entrée de reprise.
- [X] T045 [US2] Borner les lectures LinkedIn et valider le signal précoce dans `src/enrich/prospection/persona.py`. Déclencher le script distinct de `src/enrich/prospection/invitation.py` sur identité prouvée selon FR-025, sans attente du poste, note ni rattrapage. Garder l’intégration incompatible désactivée. [data-model.md](data-model.md#entités) — `Invitation.profil_id`, `Invitation.preuve d’identité`, `Invitation.signal consommé`, `Invitation.engagement`, `Invitation.linkedin_invitation_status`, `Invitation.linkedin_invitation_date`, `Invitation.linkedin_invitation_reference`, `Invitation.linkedin_invitation_motif`.
- [X] T046 [US2] Joindre les deux résultats de même révision dans `src/enrich/prospection/consolidation.py`. Vérifier les huit champs FR-010 source par source, fusionner les preuves et produire les propositions et motifs de rejet sans écriture CRM. Réserver l’application à T047. [data-model.md](data-model.md#entités) — `Correction.fiche`, `Correction.champ`, `Correction.opération`, `Correction.avant`, `Correction.après`, `Correction.sources`, `Correction.vérification`, `Correction.motif`, `Correction.version CRM`, `Correction.accusé`.
- [X] T047 [US2] Gérer dans `src/enrich/prospection/cibles.py` la révocation de l’ancienne cible, la nouvelle réservation FR-004 et l’invalidation des dépendances. Étendre verifier_nominatif de T027 dans `src/enrich/prospection/verification.py` avec le connecteur sectoriel simulé en recette et la fonction verdict de `src/enrich/nodes/verify.py`. Ne valider la réservation corrigée qu’après un nouveau verdict ok lié à la clé et à la révision courantes pour [data-model.md, Cible.contrôle positif](data-model.md#entités). Appliquer FR-024 avant rédaction selon [depart.md](contracts/depart.md). Sans départ établi, conserver la voie nominative si éligible. Si la fin du poste est certaine, neutraliser la cible nominative et les corrections personnelles. Sans nouvel employeur établi, passer alors à « À examiner » sans rédiger ni réserver de boîte standard. Avec poste actuel ailleurs attesté après la fin du poste initial, neutraliser le profil commercial individuel et réserver provisoirement la boîte officielle unique si admissible, avec [data-model.md, Cible.contrôle positif](data-model.md#entités) nul. Après arbitrage, appliquer les corrections autorisées dans `src/enrich/prospection/consolidation.py` avant la décision. Exiger une cible nominative éligible de la révision courante pour toute correction personnelle. Relire les valeurs, tracer refus et accusés selon T046.
- [X] T048 [US2] Adapter `specs/003-prospection-ia/skills/enrich-angle/scripts/score.py` dans `src/enrich/prospection/classement.py` en préservant la source validée. Fournir classer_angles, les exclusions, totaux et finalistes, avec le départage SHA-256 par angle FR-012.
- [X] T049 [US2] Définir DecisionInput et DecisionResult dans `src/enrich/prospection/decision.py`. Vérifier le processus FR-011, le calcul, la traçabilité et les branches inexploitable, examen et orientation FR-013. En commercial, vérifier les quatre évaluations et transmettre le brief uniquement si exploitable. En orientation_standard, valider et transmettre le résultat réduit de [agents.md](contracts/agents.md) sans appeler classer_angles. [data-model.md](data-model.md#entités) — `Décision.parcours`, `Décision.révision`, `Décision.références profil`, `Décision.prompts`, `Décision.skills`, `Décision.règles`, `Décision.évaluations`, `Décision.candidats`, `Décision.finalistes`, `Décision.motifs`, `Décision.brief`, `Décision.orientation`.
- [X] T050 [US2] Déclarer les nœuds natifs Recherche, identification et analyse Persona puis Décideur dans `graphs/prospection-individuelle/graph.json` et `graphs/prospection-individuelle/runtime.json`. Intercaler les validations, déclencher l’invitation indépendamment, préserver une sortie Persona finale et enchaîner consolidation sans écriture, arbitrage de cible, corrections autorisées puis Décideur.
- [X] T051 [US2] Afficher sources, corrections, limites, scores, motifs et invitation séparée dans `apps/twenty/src/components/ProspectionEvidence.tsx` intégré à `apps/twenty/src/components/ProspectionDetail.tsx`. Tester les branches commerciales et orientation dans `apps/twenty/tests/prospection-evidence.test.tsx`.
- [X] T052 [US2] Produire les traces natives isolées avec `graphs/prospection-individuelle/runtime.json`, évaluer les 86 cas via `evaluation/prospection/evaluate.py` et rejouer SC-003, SC-004 et SC-008 avec le graphe. Consigner les écarts et l’ordre observé dans `specs/003-prospection-ia/preuves/collecte.md`.

**Jalon** — Pouvoir expliquer le choix ou l’arrêt sur pièces, même lorsque LinkedIn reste indisponible.

## Phase 5 — US3 · Obtenir un message adapté et contrôlé · P1

**But** — Produire un email fidèle au dossier, relu indépendamment et lié à une validation vérifiable.

**Essai indépendant** — Injecter des décisions figées couvrant quatre angles et trois niveaux. Vérifier SC-002, l’orientation séparée et l’invalidation de tout texte modifié.

### Tests et évaluations à préparer

- [X] T053 [P] [US3] Tester les modèles synthétiques Writer et Reviewer, l’absence d’annotations internes, la signature unique, les longueurs 119/120/121 et les mutations de l’empreinte dans `tests/unit/prospection/test_message.py`.
- [X] T054 [P] [US3] Tester refus successifs, erreur de format en V3, panne, changement de profil et examen sans brouillon dans `tests/integration/prospection/test_revue.py`. Couvrir les retraits en V1, V2 et V3 de SC-006, y compris après redémarrage. Vérifier historique intact, révision unique, nouvelle V1, deux corrections disponibles, compteur technique conservé et rejet des anciens résultats.
- [X] T055 [P] [US3] Préparer les 42 cas Writer dans `evaluation/prospection/writer.py` avec corps masqué, preuve officielle, question propre au niveau, quatre briefs B à contexte constant et orientation sans offre.
- [X] T056 [P] [US3] Préparer les 37 cas Reviewer dans `evaluation/prospection/reviewer.py` avec double lecture, 24 critères, correction complète et comparaison synthèse contre décision. Exiger un seul verdict justifié.

### Réalisation

- [X] T057 [US3] Définir WriterInput, WriterResult, ReviewerInput et ReviewerResult dans `src/enrich/prospection/redaction.py`. Construire les deux contextes indépendants depuis les pièces figées et distinguer les modes FR-015 et FR-024.
- [X] T058 [US3] Assembler et vérifier la version exacte dans `src/enrich/prospection/message.py`. Contrôler objet, destinataire, longueur, question finale, signature et empreinte avant revue. [data-model.md](data-model.md#entités) — `Message.parcours`, `Message.révision`, `Message.version`, `Message.cible`, `Message.expéditeur`, `Message.mode`, `Message.objet`, `Message.corps`, `Message.signature`, `Message.empreinte`. [data-model.md](data-model.md#entités) — `Revue.parcours`, `Revue.révision`, `Revue.version`, `Revue.contrôles`, `Revue.observations`, `Revue.verdict`, `Revue.validation_id`.
- [X] T059 [US3] Appliquer FR-016 et FR-017 dans `src/enrich/prospection/revue.py`. Relier les observations dédoublonnées aux modifications, gérer examen et clôture, persister [data-model.md, Compteurs.Rédaction](data-model.md#compteurs-persistants-indépendants). À la résolution de T016, initialiser la rédaction en V1 sur la nouvelle révision uniquement.
- [X] T060 [US3] Figer l’acceptation dans `src/enrich/prospection/validation.py` pour FR-018. Vérifier les dépendances et invalider toute modification de contenu, cible ou ressource retirée avant engagement.
- [X] T061 [US3] Ajouter Writer et Reviewer natifs et les scripts de validation, assemblage et correction dans `graphs/prospection-individuelle/graph.json` et `graphs/prospection-individuelle/runtime.json`. Rendre la validation opaque à la frontière du Sender simulé.
- [X] T062 [US3] Afficher versions, observations et motifs dans `apps/twenty/src/components/ProspectionMessages.tsx` depuis `apps/twenty/src/components/ProspectionDetail.tsx`. Vérifier les arrêts dans `apps/twenty/tests/prospection-messages.test.tsx`.
- [ ] T063 [US3] Évaluer les 79 traces Writer et Reviewer avec `evaluation/prospection/evaluate.py`. Recueillir dans `specs/003-prospection-ia/preuves/lecture-metier.md` les réponses indépendantes de deux lecteurs sur corps seul puis demande révélée. Exiger 12 conformités et au moins 10 accords complets pour SC-002.

**Jalon** — Seule une acceptation sur contenu inchangé rend une validation utilisable. Conserver la lecture métier en attente tant que les deux avis manquent.

## Phase 6 — US4 · Reprendre sans renvoyer · P1

**But** — Autoriser une soumission contrôlée et retrouver la seule opération sûre après interruption.

**Essai indépendant** — Injecter une validation figée dans le banc fictif, interrompre avant engagement, après appel puis avant report. Vérifier SC-005, SC-006 et SC-007 avec les références d’origine.

### Tests et évaluations à préparer

- [X] T064 [P] [US4] Tester dans `tests/unit/prospection/test_historique.py` domaines par frontière, anciens comptes, pages instables ou tronquées malgré hasMore faux, Cc, Cci disponible et en-têtes inaccessibles.
- [X] T065 [P] [US4] Tester les opérations de [depart.md](contracts/depart.md), références périmées, soumissions concurrentes, signature et contrôles finaux dans `tests/integration/prospection/test_depart.py`. Inclure les dix dossiers SC-006 et les mutations après validation. Vérifier la réservation avant FR-020. Pendant la lecture Thunderbird, simuler séparément retrait et fin de plage. Exiger une nouvelle vérification, zéro appel fournisseur et libération de la place non engagée. Avec deux connexions SQLite et une barrière après la dernière lecture CRM, imposer les deux ordres de commit de T026 et T074. Retrait premier, zéro appel même si le report échoue. Engagement premier, place conservée, retrait signalé comme tardif et aucun second appel. Simuler aussi un crash entre commit et appel, puis vérifier le rapprochement seul et le rejeu idempotent du retrait. Avec horloge contrôlée, atteindre la fin exacte de plage après commit mais avant appel. Vérifier zéro appel, clôture et libération atomiques, puis nouvelle tentative contrôlée au créneau suivant sauf retrait tardif ou désinscription. Simuler aussi la perte de cette clôture avant commit et vérifier place conservée et rapprochement seul. Avec un plafond de cinq et cette seule tentative, recalculer après redémarrage le solde du jour initial. Exiger cinq places après clôture durable malgré l’engagement historique, quatre sans preuve. Dans les deux cas, retirer le profil puis demander son remplacement après redémarrage. Sans clôture durable, refuser le changement. Avec clôture durable et sélection active, vérifier une seule nouvelle révision après rejeu, une V1 et un nouvel ID de tentative après revalidation. Avec retrait de sélection, vérifier zéro reprise. Répéter les deux ordres de commit avec une désinscription après la dernière lecture CRM, en nominatif puis pour la personne d’origine en orientation_standard. Si elle précède l’engagement, exiger zéro appel, place libérée et motif après reprise du report. Sinon préserver la tentative sans nouvelle soumission. Vérifier le blocage après resélection.
- [X] T066 [P] [US4] Simuler SC-007 dans `tests/integration/prospection/test_orientation.py`, y compris deux parcours sur une boîte, ok périmé, refus, réponses contradictoires, panne et catch_all après redémarrage. Vérifier le contrôle nul à la réservation provisoire puis l’absence d’engagement sans ok courant. Après fin de poste certaine sans nouvel employeur établi, vérifier « À examiner », zéro rédaction et zéro soumission aux deux types de cible.
- [X] T067 [P] [US4] Injecter les trois interruptions SC-005 et les reprises de 10 h 05, 10 h 20 et 11 h 20 dans `tests/integration/prospection/test_reprise.py`. Couvrir report perdu, changement de jour, révocation de sélection et JSON illisible.
- [X] T068 [P] [US4] Tester les dix statuts, la résolution sans contournement et le report tardif dans `apps/twenty/tests/prospection-suivi.test.tsx`.
- [X] T069 [P] [US4] Préparer les 29 cas Sender dans `evaluation/prospection/sender.py`. Couvrir la clôture durable après expiration de plage et son absence après crash selon [depart.md](contracts/depart.md). Vérifier appels, références, états sans appel, motifs de refus et priorité au rapprochement, même pendant une correction de format.

### Réalisation

- [X] T070 [US4] Définir SenderInput, SenderResult et SenderConsolidated dans `src/enrich/prospection/sender.py`. Rapprocher les dix champs du rôle et les 41 champs techniques selon [agents.md](contracts/agents.md). Séparer les erreurs de consolidation et de format.
- [X] T071 [US4] Implémenter dans `src/enrich/prospection/historique.py` le port Thunderbird en lecture et le contrôle FR-020, avec inventaire déclaré, pagination exhaustive, analyse exacte des destinataires et refus de conclure sur historique incomplet. Le brancher aussi au contrôle initial.
- [X] T072 [US4] Réutiliser verdict de `src/enrich/nodes/verify.py` dans `src/enrich/prospection/verification.py` pour verifier_standard. Exiger la cible et la révision courantes, conserver la preuve et renseigner [data-model.md, Cible.contrôle positif](data-model.md#entités) uniquement sur ok cohérent. Appliquer les blocages et suspensions FR-024 sans repli ni reprise automatique sur catch_all.
- [X] T073 [US4] Construire dans `src/enrich/prospection/fournisseur.py` l’adaptateur de transmission directe et de confirmation corrélée. Refuser l’activation si revue imposée, signature incontrôlée, répétition interne possible ou preuve fournisseur insuffisante.
- [X] T074 [US4] Implémenter le service verrouillé depart_controle dans `src/enrich/prospection/depart.py`. Suivre [l’ordre du service](contracts/depart.md#ordre-sous-contrôle-du-service). Authentifier le seul Sender, vérifier FR-019, réserver et horodater la place en transaction courte. Hors transaction, contrôler le domaine puis l’historique FR-020. Revalider les données volatiles après ces lectures sans décompter deux fois la place. En cas de changement, reprendre les contrôles ou arrêter et libérer la place si arrêt certain avant transmission. Sinon appliquer [l’arbitrage du retrait](contracts/depart.md#arbitrage-du-retrait) avec T026. Journaliser les désinscriptions dans `src/enrich/prospection/journal.py` et vérifier leur absence dans la transaction finale selon [l’arbitrage de la désinscription](contracts/depart.md#arbitrage-de-la-désinscription). Conditionner atomiquement l’engagement et la clé de corrélation à [data-model.md](data-model.md#entités) — `Sélection.génération` active, `Sélection.retrait` absent et `Tentative.engagement` encore disponible. Après commit, faire respecter par `src/enrich/prospection/fournisseur.py` la borne de fin exclusive au lancement de l’unique appel. Si elle est atteinte, appliquer la clôture sans appel de FR-019. Sans preuve durable, conserver la place et rapprocher uniquement. Journaliser acceptation, refus par origine ou incertitude FR-021.
- [X] T075 [US4] Implémenter rapprocher et les réveils FR-022 dans `src/enrich/prospection/reprise.py`. Persister [data-model.md, Compteurs.Technique](data-model.md#compteurs-persistants-indépendants), préserver la place initiale si transmission possible et interdire tout renvoi.
- [X] T076 [US4] Réconcilier dans `src/enrich/prospection/reports.py` la preuve technique, l’historique et l’accusé Twenty. Rejouer exclusivement le report perdu, préserver le choix concurrent et distinguer livraison, acceptation, refus et doute.
- [X] T077 [US4] Ajouter POST /parcours/{id}/resolution et les projections FR-023 dans `src/enrich/prospection/api.py` et `apps/twenty/src/logic/prospection.ts`. Afficher contrôles, références, prochaine action et échéance dans `apps/twenty/src/components/ProspectionDetail.tsx`. Pour remplacer un profil retiré, utiliser T016 et reprendre au contrôle de cible avant une nouvelle décision.
- [X] T078 [US4] Intégrer Sender natif, consolidation et retour au pilotage dans `graphs/prospection-individuelle/graph.json`, `graphs/prospection-individuelle/runtime.json`, `graphs/prospection-pilotage/graph.json` et `graphs/prospection-pilotage/runtime.json`. Raccorder le réveil et la reprise réelle des deux graphes dans `src/enrich/worker.py` avec transport simulé en recette.
- [X] T079 [US4] Évaluer les 29 traces via `evaluation/prospection/evaluate.py`, rejouer SC-001 en entier sur les 100 fiches avec les deux graphes raccordés en T078, le service T074 et le fournisseur simulé. Vérifier les courses de T065 et compter les appels à l’entrée du transport. Rejouer SC-005 à SC-007 et chronométrer la consultation du motif après reprise dans Twenty simulé. Consigner les références et durées dans `specs/003-prospection-ia/preuves/reprise.md`.

**Jalon** — Aucune resoumission, aucune référence connue perdue, motif accessible en moins de deux minutes et dix départs admissibles sur dix en simulation.

## Phase 7 — Contrôles transversaux

- [X] T080 [P] Tester d’abord la rétention sur dates frontières et dossiers incertains dans `tests/unit/prospection/test_retention.py`, puis appliquer la purge et la conservation minimale de [data-model.md](data-model.md#entités) dans `src/enrich/prospection/retention.py`.
- [X] T081 [P] Vérifier les deux configurations Zeroshot, la séparation des nœuds et l’absence de lancement Codex par Python dans `tests/integration/prospection/test_architecture.py`. Contrôler l’absence de secrets dans les traces.
- [X] T082 [P] Rejouer Vitest, la compilation du manifeste et les régressions du module sectoriel depuis `apps/twenty/package.json`. Consigner les résultats dans `specs/003-prospection-ia/preuves/interface.md`.
- [X] T083 Exécuter la recette intégrée de `specs/003-prospection-ia/quickstart.md`, les tests sectoriels et les 194 évaluations isolées. Renseigner `specs/003-prospection-ia/preuves/recette.md` avec FR-001 à FR-025, SC-001 à SC-008, résultats par couple, contrôles critiques et essais incomplets.
- [X] T084 Vérifier les cinq principes de `.specify/memory/constitution.md` et les conditions d’activation de `specs/003-prospection-ia/research.md` dans `specs/003-prospection-ia/preuves/recette.md`. Distinguer les preuves simulées des capacités démontrées, garder inactives les intégrations incompatibles. Exiger notamment la preuve que toute mutation de sélection et toute désinscription applicable passent par le journal commun avant d’activer les départs.

La [recette du 17 décembre](preuves/recette.md) couvre T052 et T083 en simulation. T063 a ses 79 évaluations sur doubles et ses [dossiers de lecture](preuves/lecture-metier.md). La double lecture reste nécessaire pour conclure sur SC-002.

## Dépendances et ordre de livraison

```mermaid
flowchart LR
  A["Préparation T001–T004"] --> B["Socle T005–T020"]
  B --> C["US1 T021–T034"]
  C --> D["US2 T035–T052"]
  D --> E["US3 T053–T063"]
  E --> F["US4 T064–T079"]
  C --> F
  F --> G["Recette T080–T084"]
```

Le graphe décrit l’ordre d’intégration. US2 consomme la réservation US1, US3 le brief US2 et US4 la validation US3 ainsi que le registre US1. Les tests isolés utilisent les entrées fictives indiquées en tête de chaque phase. Sérialiser les modifications des deux graphes, du routeur et du détail Twenty. Pour le MVP, le retour simulé de T034 appartient au banc. T078 raccorde le traitement complet.

### Exemples de travail parallèle

| Histoire | Après | Tâches simultanées | Point de réunion |
|---|---|---|---|
| US1 | T020 | T021 à T024 sur API, file, journée et interface | Après les tests rouges, T025 à T028 peuvent avancer ensemble avant T029 |
| US2 | T034 | T035 à T041 sur contrats, quota, CRM, identité, calcul et évaluations | T042 démarre la réalisation |
| US3 | T052 | T053 à T056 sur contrôles et évaluations séparées | T057 construit les entrées communes |
| US4 | T063 | T064 à T069 sur historique, service, orientation, reprise, interface et Sender | T070 fixe les modèles techniques |

## Stratégie de livraison

1. Livrer le MVP en simulation après T034. Démontrer le volet pilotage de SC-001 dans Twenty avec les états fournisseur injectés.
2. Ajouter la collecte et le choix traçable après T052, puis la rédaction validée après T063. Conserver les résultats de chaque incrément et rejouer les précédents.
3. Fermer la boucle de reprise après T079. Exécuter T080 à T084 avant toute conclusion sur la préparation opérationnelle. Évaluer séparément la couverture Thunderbird, les preuves de rapprochement, la disponibilité gratuite TinyFish, les verdicts génériques, les permissions Zeroshot et la compatibilité LinkedIn.
