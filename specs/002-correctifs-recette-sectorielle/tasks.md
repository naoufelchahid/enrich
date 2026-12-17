# Tâches du correctif de recherche par secteur

Références : [spécification](spec.md), [plan](plan.md), [recherche](research.md), [modèle](data-model.md), [contrats](contracts/) et [recette](quickstart.md). Les chemins de code partent de la racine du dépôt. Les citations de champs utilisent les noms descriptifs du modèle. Pour chaque modification Python, reproduire le comportement attendu par un test pytest rouge, le faire passer puis refactoriser au vert. Les numéros US reprennent ceux de la spécification.

## Phase 1 · Préparer la recette

Établir le témoin avant toute modification.

- [X] T001 [P] Exécuter la suite pytest du dépôt avec `pyproject.toml`, puis noter le résultat initial dans `specs/002-correctifs-recette-sectorielle/quickstart.md`.
- [X] T002 [P] Exécuter les scripts test et build de `apps/twenty/package.json` et relever dans l’espace Twenty 2.26.0 la présentation de la liste, les actions et les relations actuelles.

## Phase 2 · Fixer les références communes

Disposer des mêmes états et populations pour la recette du service et du CRM.

- [X] T003 Préparer les jeux synthétiques décrits dans `specs/002-correctifs-recette-sectorielle/quickstart.md` avec deux campagnes, une entreprise commune, un historique ancien, un bilan vide et le bilan 50/30/12/9. Identifier les champs installés, le catalogue et les capacités du SDK sur l’instance de test.

## Phase 3 · US1 · Reprendre un lot interrompu (P1, MVP)

Recette indépendante : terminer un lot ordinaire puis les six cas ELECTRICAL sur des lots indépendants. Deux reprises donnent les mêmes liens et compteurs, sans collecte supplémentaire.

- [X] T004 [P] [US1] Reproduire la confirmation tardive à la troisième entreprise et l’arrêt entre deux lignes dans `tests/unit/test_worker.py`. Vérifier la poursuite de la ligne suivante et la conservation du budget de vérification au redémarrage. Consigner le déclencheur initial comme inconnu. FR-001, SC-001.
- [X] T005 [P] [US1] Couvrir les six situations de la spécification dans `tests/unit/test_import_contacts.py`, dont ambiguïté paginée, absence suivie d’une seconde interruption, refus de ligne et contact manuel. Vérifier les quatre décisions du vérificateur sur les états correspondants. FR-002, FR-003.
  - Sur le cas ELECTRICAL, laisser la troisième entreprise incertaine pendant deux cycles. Vérifier deux décisions **Revérifier** et zéro écriture CRM pour la ligne suivante. Confirmer la création au troisième cycle et vérifier le rattachement du contact, puis le traitement de la ligne suivante une seule fois.
  - Sur un lot indépendant, maintenir la même incertitude pendant trois cycles. Vérifier la décision **Suspendre** au troisième et la présence du motif, de l’opération bloquante et du reste à traiter dans la réponse du vérificateur.
  - Rejouer ce dernier cas avec un redémarrage après le deuxième cycle infructueux. Vérifier que le compteur restauré vaut deux et que le cycle infructueux suivant suspend le lot.
- [X] T006 [P] [US1] Écrire le test de contrat dans `tests/integration/test_launch_api.py` pour les réponses 202/200/409/401/403/404, l’entrée à la vérification, le rejeu après réponse perdue et la génération périmée selon `specs/002-correctifs-recette-sectorielle/contracts/reprise.md`.
- [X] T007 [US1] Migrer le schéma existant dans `src/enrich/storage.py` en appliquant `data-model.md` aux champs `Campagne et lot qualifié.rang de file existant`, `Campagne et lot qualifié.date de démarrage initial`, `Tentative de reprise.numéro de génération`, `Tentative de reprise.clé de soumission stable pour cette génération`, `Tentative de reprise.jeton révocable`, `Tentative de reprise.nombre de vérifications` et `Tentative de reprise.prochaine vérification`. Réserver atomiquement la tentative et protéger les projections du rejeu. Appliquer les définitions de `data-model.md` pour `Campagne et lot qualifié.Workspace`, `Campagne et lot qualifié.UUID campagne`, `Tentative de reprise.Campagne`.
- [X] T008 [US1] Adapter `src/enrich/run_data.py`, `src/enrich/nodes/verify.py` et le nettoyage dans `src/enrich/storage.py` selon `data-model.md` pour `Campagne et lot qualifié.référence au jeu qualifié`. Conserver la sortie de qualification et la base jusqu’à clôture, respecter la rétention de l’archive brute et signaler les preuves historiques manquantes.
- [X] T009 [US1] Journaliser puis réconcilier dans `src/enrich/import_service.py`, `src/enrich/storage.py` et `src/enrich/crm.py` selon `data-model.md` pour `Écriture CRM.UUID réservé`, `Écriture CRM.corps initial`, `Écriture CRM.UUID effectivement lié`, `Écriture CRM.rang source`, `Écriture CRM.issue` et `Écriture CRM.motif`. Rendre le résultat de réconciliation accessible au vérificateur et réserver les créations au chemin d’importation. Appliquer la recherche exhaustive, les deux observations d’absence du contrat, la reprise du corps historique démontrable et le refus motivé par ligne. Appliquer les définitions de `data-model.md` pour `Écriture CRM.Rang de campagne`, `Écriture CRM.clé d’opération existante`, `Écriture CRM.type d’objet`, `Écriture CRM.identité métier`, `Personne et entreprise.Personne identifiée par e-mail normalisé`, `Personne et entreprise.entreprise par domaine ou UID LinkedIn`.
- [X] T010 [US1] Valider d’abord sur Zeroshot 17.6.1 un retour vers le même nœud dans un run actif et une entrée à la vérification après perte du run. Modifier `graphs/recherche-par-secteur/graph.json` et son `runtime.json`, créer le script `src/enrich/nodes/verification_import.py` et adapter `src/enrich/zeroshot.py` et `src/enrich/nodes/import_contacts.py`. Router la fin et les interruptions récupérables d’importation vers verification_import. Câbler les quatre décisions du contrat, dont le retour vers le nœud importation existant. Réutiliser la clé par génération et le script existant, reconnaître les résultats journalisés et conserver l’ordre source. Appliquer les définitions de `data-model.md` pour `Tentative de reprise.identifiant de run`, `Tentative de reprise.échéance`.
- [X] T011 [US1] Adapter `src/enrich/worker.py` et `src/enrich/api.py` pour retrouver le run vivant ou, après perte confirmée, révoquer son jeton et restaurer la vérification dans le même graphe. Persister le budget et les échéances, appliquer la suspension décidée par le vérificateur et remettre une reprise explicite dans la file à créneau unique. Publier motif, opération, reste et compteurs pour la campagne concernée.
- [X] T013 [US1] Rejouer le lot initial, les six interruptions, deux commandes concurrentes et le redémarrage avec une ancienne SQLite dans `tests/integration/test_campaign_graph.py` et `tests/unit/test_queue.py`. Tracer sur le runtime installé les passages importation → verification_import → importation et l’entrée directe à la vérification après perte du run. Vérifier le rattachement et la ligne suivante après confirmation de la troisième entreprise, le créneau, le rejet du jeton périmé, les preuves manquantes, zéro doublon et zéro appel Apify supplémentaire. SC-001.
- [X] T012 [US1] Après validation de T013, exposer la commande de reprise via `apps/twenty/src/logic/resumeImport.ts`, `apps/twenty/src/roles/campaign-user.ts` et `apps/twenty/src/components/CampaignDetailView.tsx`. Reprendre les autorisations du lancement, afficher la progression et neutraliser une deuxième activation.

## Phase 4 · US6 · Saisir et lancer la campagne (P1)

Recette indépendante : R1, R2, R7 et R8 à 360 et 960 px. Relire sur la fiche les critères retenus et retrouver une seule campagne par lancement valide.

- [X] T014 [P] [US6] Couvrir multisélection, recherche, clavier, volume et revenus dans `apps/twenty/tests/form.test.tsx` selon R1/R2/R7. FR-014, FR-015, SC-007.
- [X] T015 [P] [US6] Simuler double activation avant obtention de l’UUID, réponse incertaine et refus définitif dans `apps/twenty/tests/launch.test.ts`. FR-016.
- [X] T016 [US6] Adapter les quatre groupes et les 20 champs dans `apps/twenty/src/components/CampaignForm.tsx` avec le catalogue de `apps/twenty/src/criteria.ts`. Appliquer `data-model.md` à `Sélection de formulaire.sens`, `Sélection de formulaire.valeurs ordonnées` et `Sélection de formulaire.texte de recherche local`. Implémenter étiquettes, recherche, retraits et restitution du focus selon FR-014/015. Appliquer les définitions de `data-model.md` pour `Sélection de formulaire.Champ`.
- [X] T017 [US6] Appliquer la hiérarchie visuelle FR-012, les statuts FR-013, la validation et les messages FR-016 dans `apps/twenty/src/components/CampaignForm.tsx`. Vérifier contraste, repli sous 760 px, focus sur la première erreur et marge basse selon R8.
- [X] T018 [US6] Verrouiller la première activation dans `apps/twenty/src/components/CampaignList.tsx` et `apps/twenty/src/components/campaign-client.ts`. Conserver UUID et critères soumis pour le rejeu incertain, présenter le refus définitif et ouvrir la fiche admise. Assurer dans `apps/twenty/src/components/CampaignDetailView.tsx` la restitution des critères effectifs en français selon FR-011 et FR-018. Reprendre les groupes du formulaire, le volume, les bornes renseignées, les valeurs intégrales et le sens de chaque filtre. Omettre les filtres vides. Avant de livrer US6, comparer le formulaire à la fiche sur R1 aux deux largeurs et vérifier SC-006 et SC-007. Appliquer les définitions de `data-model.md` pour `Campagne et lot qualifié.critères soumis`.

Suivi de recette · SC-006 et SC-007 vérifiés dans Twenty 2.26.0 avec le correctif de focus du moteur. Voir les [mesures et captures de la phase 4](quickstart.md#phase-4--saisie-et-lancement--12-décembre-2026).

## Phase 5 · US2 · Qualifier les prospects et suivre les envois (P2)

Recette indépendante : importer deux contacts et une entreprise commune à deux campagnes, rattraper une fiche manuelle puis enregistrer des essais individuels.

- [X] T019 [P] [US2] Écrire les tests de mapping, d’origine initiale et de rattrapage rejouable dans `tests/unit/test_crm_qualification.py`, y compris valeur vide, preuve absente et saisie manuelle. Prévisualiser Casablanca puis injecter Rabat entre la dernière lecture et l’écriture. Vérifier Rabat, le conflit signalé et zéro modification au second passage. Couvrir le témoin sans concurrence (Casablanca écrit) et la prévisualisation seule en l’absence de mécanisme conditionnel. FR-004, FR-005.
- [X] T020 [P] [US2] Identifier le producteur des événements d’envoi, les valeurs et consommateurs de Campaign Status et le champ de désinscription. Vérifier si chaque événement identifie la personne, l’essai, sa date effective et son résultat. Consigner le mode retenu (événement ou saisie depuis People), les observations qui le justifient et les identifiants installés dans `specs/002-correctifs-recette-sectorielle/contracts/twenty.md`. FR-006.
- [X] T021 [US2] Configurer leets champs et relations natifs dans `apps/twenty/src/objects/person-fields.ts` et `apps/twenty/src/objects/company-fields.ts`, puis adapter `src/enrich/crm.py` pour alimenter City, Activity Sector, taille filtrable, source et origine. Appliquer `data-model.md` à `Personne et entreprise.Relation native`, `Personne et entreprise.champs source`, `Personne et entreprise.champs métier` et `Personne et entreprise.relation vers la campagne de création`. FR-004, FR-005.
- [X] T022 [US2] Fournir le rattrapage avec prévisualisation puis application dans `src/enrich/backfill.py`. Raccorder « Prévisualiser le rattrapage » et « Appliquer le rattrapage » aux fiches ouvertes depuis les vues de suivi People et Companies, via une fonction logique Twenty et le service dans `src/enrich/api.py`. Vérifier le workspace, l’objet, l’identifiant et les droits à chaque appel. Afficher les propositions puis les résultats par champ selon le contrat Twenty. Tester le parcours depuis les deux types de fiches et contrôler qu’une fiche témoin distincte conserve ses valeurs. Vérifier et consigner dans le contrat Twenty la précondition disponible sur l’instance. Conditionner chaque écriture selon ce contrat, traiter les conflits de version et limiter les champs concernés à la prévisualisation motivée si la garantie manque. Croiser les données conservées, préserver les champs manuels y compris en cas de modification concurrente, signaler les origines indéterminables et vérifier un deuxième passage sans modification. FR-005.
- [X] T023 [US2] Raccorder le suivi People à l’essai effectif via `apps/twenty/src/logic/recordSendAttempt.ts` et les champs de `apps/twenty/src/objects/person-fields.ts`. Appliquer `data-model.md` à `Suivi d’envoi.Identifiant de personne`, `Suivi d’envoi.référence et horodatage de l’essai`, `Suivi d’envoi.résultat`, `Suivi d’envoi.dernier succès` et `Suivi d’envoi.désinscription`. Selon T020, connecter le producteur ou exposer « Consigner un essai d’envoi » depuis la fiche People selon le contrat Twenty. Couvrir le cas sans producteur et la double validation du même formulaire. Tester les événements dupliqués ou tardifs, un succès puis un échec sur A et un premier échec sur B. Vérifier dates, statuts, désinscription et isolement des contacts. FR-006.
- [X] T024 [US2] Configurer les vues de suivi dans `apps/twenty/src/views/person-tracking.ts` et `apps/twenty/src/views/company-tracking.ts`, filtrer et ouvrir chaque origine, vérifier l’isolement des envois entre personnes. FR-005, SC-010.

## Phase 6 · US3 · Comprendre le bilan (P2)

Recette indépendante : afficher 24 % de valides sur 50 reçus, 40 % sur 30 avec e-mail et 18 % de créations sur 50 reçus.

- [ ] T025 [P] [US3] Tester les trois bases, les six verdicts et les mesures manquantes dans `apps/twenty/tests/record.test.tsx`. FR-009, SC-003.
- [ ] T026 [P] [US3] Tester la projection des compteurs provisoires, des refus et des liens conservés dans `tests/unit/test_campaign_projection.py`. FR-003, FR-011.
- [ ] T027 [US3] Compléter la projection dans `src/enrich/storage.py` et `src/enrich/crm.py` pour distinguer créations, préexistants, doublons, refus, opérations incertaines et reste à traiter. Garder distinctes les mesures absentes et nulles. FR-003, FR-009. Appliquer les définitions de `data-model.md` pour `Campagne et lot qualifié.compteurs`, `Campagne et lot qualifié.état projeté`.
- [ ] T028 [US3] Construire les trois cartes dans `apps/twenty/src/components/CampaignResults.tsx` avec anneaux, légendes, populations, arrondi français et état provisoire ou clos. Afficher démarrage Casablanca, étape, détails LinkedIn, bases et liens. Retirer chronologie, critères répétés et ancienne couverture du bilan. FR-009, FR-011, FR-019, SC-003.

## Phase 7 · US4 · Naviguer entre campagnes (P2)

Recette indépendante : naviguer au clavier entre deux campagnes et revenir sur la ligne d’origine depuis la fiche et le bilan.

- [ ] T029 [P] [US4] Tester l’onglet épinglé, le changement de campagne, le focus et la stabilité des commandes de liste dans `apps/twenty/tests/history.test.tsx`. FR-010, FR-017.
- [ ] T030 [US4] Adapter `apps/twenty/src/pages/campaign-layouts.ts` et `apps/twenty/src/components/CampaignList.tsx` pour garder Campagnes sectorielles à gauche et ouvrir à droite la fiche et le bilan avec titre actif et restitution du focus. Préserver lignes, colonnes et actions. FR-010, FR-017.
- [ ] T031 [US4] Afficher le nom, la date, l’état et l’accès à la fiche complète dans `apps/twenty/src/components/CampaignDetailView.tsx`. Unifier les statuts et motifs avec `apps/twenty/src/components/campaign-client.ts`, y compris l’attente de la campagne suivante. FR-011, FR-013, FR-018, SC-004.

## Phase 8 · US5 · Retirer Kerix (P2)

Recette indépendante : vérifier après redéploiement l’ancien lien, la liste des champs et les relations hors Kerix.

- [X] T032 [US5] Inventorier propriétaire, chemin exact de déploiement, données renseignées, champs et consommateurs de chaque dépendance dans `specs/002-correctifs-recette-sectorielle/contracts/twenty.md` selon FR-008. Relever les parcours témoins hors Kerix.
- [X] T033 [US5] Consigner dans `specs/002-correctifs-recette-sectorielle/contracts/twenty.md` la décision du responsable sur les données, par élément exclusif, et son exécution avant tout retrait.
- [X] T034 [US5] Retirer, dans la source exacte identifiée à la première tâche de cette phase puis dans l’installation, la navigation, la page, les champs FR-008 et les autres éléments exclusivement Kerix recensés. Redéployer et relever dans `specs/002-correctifs-recette-sectorielle/quickstart.md` le contrôle du lien direct, des champs et du parcours sectoriel. SC-005.

## Phase 9 · US7 · Consulter le panneau et agir sur les résultats (P2)

Recette indépendante : R3 à R5 et R8, bilan vide puis rempli, clavier et panneau réel.

- [X] T035 [P] [US7] Préparer les quatre combinaisons largeur/remplissage et tester les états de reprise et d’admission dans `apps/twenty/tests/record.test.tsx`. SC-008, SC-009.
- [X] T036 [US7] Relier fiche et bilan dans `apps/twenty/src/components/CampaignDetailView.tsx` avec les deux actions distinctes, leurs motifs et leurs retours de progression. Adapter la hauteur et les légendes de `apps/twenty/src/components/CampaignResults.tsx` et du widget dans `apps/twenty/src/pages/campaign-record.ts`. FR-012, FR-013, FR-017, FR-018, FR-019.
- [X] T037 [US7] Exécuter R3 à R5 et R8 dans Twenty puis consigner dans `specs/002-correctifs-recette-sectorielle/quickstart.md` les largeurs utiles mesurées, le focus, la lisibilité en niveaux de gris et la marge basse. SC-004, SC-008, SC-009.

## Phase 10 · US8 · Lire les données source dans Twenty (P2)

Recette indépendante : vérifier le mapping des 29 lignes brutes, puis contrôler dans Twenty les 14 et 22 colonnes dans l’ordre FR-020, les fiches attendues après qualification et les liens d’origine des deux objets.

- [X] T038 [P] [US8] Comparer hors Twenty le mapping des 14 champs People et des 22 champs Companies aux valeurs de chacune des 29 lignes brutes dans `tests/unit/test_crm_source_columns.py`. Inclure les valeurs vides, les deux villes et les montants bruts et normalisés. FR-020.
- [X] T039 [US8] Compléter le mapping des 36 clés dans `src/enrich/crm.py` et les déclarations dans `apps/twenty/src/objects/person-fields.ts` et `apps/twenty/src/objects/company-fields.ts`, en séparant la valeur source du champ métier quand il y a transformation. FR-004, FR-020.
- [X] T040 [US8] Déclarer les tableaux dans `apps/twenty/src/views/person-apify.ts` et `apps/twenty/src/views/company-apify.ts`. Ordonner uniquement les 14 et 22 clés FR-020 et masquer localement les métadonnées CRM. Avant l’import, relever identités, valeurs et rattachements témoins et établir les résultats attendus par ligne selon le contrat Twenty. Vérifier les quatre cas de ville du guide de recette et les valeurs source et métier selon SC-002. Dans le workspace, vérifier les cellules des fiches attendues, les relations avec l’entreprise commune et l’absence de création People pour les lignes exclues. Vérifier R6, les filtres et les relations hors tableaux. FR-007, SC-002, SC-010.

## Phase 11 · Recette transversale

Rejouer les parcours assemblés et relever les écarts par scénario.

- [X] T041 Exécuter les commandes et parcours de `specs/002-correctifs-recette-sectorielle/quickstart.md`. Comparer les preuves au témoin initial, contrôler les types de nœuds de `graphs/recherche-par-secteur/graph.json` (cinq nœuds script dont un seul importateur), les traces de boucle et de reprise à la vérification, les points d’extension Twenty 2.26.0 et le passage au vert de pytest, Vitest et du build SDK.

## Dépendances et livraison incrémentale

Préparation → références communes → US1 et US6. Livrer US1 en premier comme MVP après validation des six interruptions. US6 constitue le second incrément P1 et inclut la relecture des critères sur la fiche (T018). Intégrer T018 avant T031, qui complète cette même fiche. US2, US3, US4 et l’inventaire US5 peuvent démarrer sur les jeux de référence. Intégrer US1 avant les projections finales de US3 et les actions de US7. US7 assemble US1, US3, US4 et US6. US8 réutilise les champs et les suivis de US2. Le retrait US5 dépend de la décision sur les données. Terminer par la recette transversale.

| Scénario | Exécution parallèle possible |
|---|---|
| US1 | Tests worker, import et API sur trois fichiers distincts. |
| US6 | Tests de saisie et tests de lancement en parallèle. |
| US2 | Tests du mapping et inventaire du producteur d’envoi en parallèle. |
| US3 | Tests du composant et tests de projection en parallèle. |
| US4 | Tests de navigation pendant les tests de calcul US3. |
| US5 | Inventaire Kerix pendant les travaux du formulaire US6. Les étapes de retrait sont séquentielles. |
| US7 | Préparation des cas de panneau pendant les tests de cellules US8. |
| US8 | Tests de colonnes pendant la recette du panneau US7. |

Les tâches qui touchent un fichier commun sont à intégrer successivement, en particulier la projection CRM, la fiche campagne et les comptes rendus de recette.
