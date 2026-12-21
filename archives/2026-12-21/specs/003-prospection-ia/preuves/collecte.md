# Phase 4 · Collecte et décision · 16 décembre 2026

## Rejeu T052 du 17 décembre

[86 traces de rôles](recette-roles/) mesurées par DeepEval avec les doubles du banc. Les 25 cas Recherche, 27 cas Persona et 34 cas Angle satisfont les contrôles appliqués, dont 33 critiques. Le journal compte 16 appels de recherche, 62 lectures Persona et 26 calculs locaux. Les critères et limites de la revue par Codex figurent dans le [bilan](recette.md). Les observations sans pièce datée ne donnent lieu à aucune correction.

- SC-003, [deux passages du graphe](rejeu-graphes.json) avec onze modifications acquittées. Le site confirme cinq champs entreprise et trois champs personnels. Le second passage confirme trois champs personnels via LinkedIn. Chaque ligne contient la valeur initiale, la nouvelle valeur et la provenance.
- SC-004, le régulateur suspend au solde inconnu, rejoue la même URL à 9 puis 26 secondes après limitation, confirme la lecture, bloque un autre dossier puis réserve à 51 secondes après renouvellement. Le plafond et les autres transitions sont couverts dans test_tinyfish.py.
- SC-008, une invitation simulée par passage après identification et avant reprise de Recherche et Persona. La consolidation attend la fin des branches. L’effet d’une invitation lente sur la durée totale reste à qualifier.
- Quatre groupes de trois décisions, chacun avec témoin, retrait des outils et retrait des publications. Les quatre notes, conditions, finalistes et gagnants sont stables. La variante de couverture complète exclut le besoin déjà couvert. Ces résultats sont ceux de règles déterministes.
- Les deux exécutions intégrées utilisent des réponses préparées et des services locaux. Les homonymes, conflits de version et pertes de réponse sont testés séparément. Aucun connecteur réel activé.

## Périmètre initial du 16 décembre

Essai indépendant sur réservation fictive. T034 reste ouvert. Le graphe utilise uniquement les adaptateurs de recette et s’arrête au brief. Aucune écriture réelle, aucune invitation réelle, aucun email. Le composant de détail reçoit les pièces du parcours, son ouverture par une commande Twenty dépend de T033.

## Vérifications

- Les cinq suites de départ échouaient à la collecte des modules absents. Le test de rejeu a ensuite révélé une deuxième lecture CRM après perte de réponse. Le journal restitue désormais l’accusé enregistré pour la même opération.
- 124 tests Python réussis, dont 73 de prospection et 51 de référence. Un avertissement de dépréciation Starlette sur le client HTTP de test.
- Twenty, 41 tests réussis, un essai conditionné à ENRICH_TEST_TWENTY_CAMPAIGN ignoré. Compilation SDK réussie, 23 fichiers. Ruff et git diff --check réussis.

## Deux passages natifs sur données fictives

Les [extraits de traces](collecte-simulations.json) donnent les identifiants des deux exécutions, l’ordre des scripts, les corrections et le contrôle de la cible. Zeroshot 17.6.1 exécute quatre sessions Codex distinctes dans Bubblewrap. Le serveur Responses local restitue des exemples déterminés à l’avance. La simulation contrôle les échanges et les scripts. Elle ne mesure aucune aptitude commerciale du modèle.

- SC-003. Le premier passage applique cinq corrections entreprise et trois personnelles du site. Le second applique les trois personnelles de LinkedIn. Chaque changement d’adresse entraîne une nouvelle preuve ok en révision 2. Les contre-exemples, les départs et les erreurs du vérificateur sont testés séparément avec pytest.
- SC-004. Solde inconnu, deux limitations avec attente de 8 puis 16 secondes, reprise de la page, épuisement et renouvellement sur un deuxième dossier simulé. Une limitation attestée gratuite restitue la réservation. Un coût incertain reste débité. Aucune observation du compte réel.
- SC-008. La recherche et l’analyse Persona sont bloquées artificiellement jusqu’à l’invitation simulée. Un seul appel par profil. Le premier essai LinkedIn n’a pas retrouvé la source dans le processus de consolidation. Après persistance du choix dans le répertoire isolé, le rejeu complet réussit.
- Ordre vérifié sur les deux passages. Identification puis invitation avant déblocage, sorties des deux branches, consolidation, arbitrage, corrections, Décideur. Le graphe utilise une jointure complète. Une invitation lente pourrait donc encore retarder la consolidation. L’indépendance de la fin du parcours email reste à démontrer avec un transport compatible. L’action réelle reste désactivée.

## Diagnostic initial avant le rejeu

Le diagnostic initial sur les 86 couples rendait 25 Recherche, 27 Persona et 34 Décideur incomplets. Le banc de parcours produit deux scénarios, sans les traces individuelles ni les avis motivés nécessaires à DeepEval. Aucune note métier ni validation des douze variantes ne peut être attribuée. Le runtime expose encore message_user, interdit aux rôles. Le transport connecté demeure désactivé. Le dossier de preuves ne vaut pas validation globale des critères de succès.

## Reproduction

Depuis la racine, dans un environnement de développement Linux doté des outils de la phase 2. Chaque destination de simulation doit être neuve. Pour le bilan archivé, utiliser le Python de DeepEval 3.7.2.

```bash
.venv/bin/python -m pytest -q tests/unit/prospection tests/integration/prospection specs/003-prospection-ia/evaluation/test_score.py tests/unit/test_verify.py tests/unit/test_queue.py tests/unit/test_worker.py
(cd apps/twenty && npm test && npm run build)
racine=$(mktemp -d)
evaluation/prospection/run.sh --collecte "$racine/site"
evaluation/prospection/run.sh --collecte-linkedin "$racine/linkedin"
"$PYTHON_DEEPEVAL" -m evaluation.prospection.evaluate --collecte --traces specs/003-prospection-ia/preuves/recette-roles
```
