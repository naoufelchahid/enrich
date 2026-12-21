# Recette DeepEval et preuves privées

Le [catalogue](../evaluation/cas-deepeval.json) révisé contient 194 couples uniques (role, id). Les 148 de la [revue](../evaluation/revue-cas-deepeval.md) décrivent la base initiale. Les identifiants standard, orientation et correction-format sont réutilisés entre rôles. Isoler chaque essai même si parcours_id coïncide. Conserver cet ID pour le calcul.

| Rôle | Cas | Critère propre et limite du catalogue |
|---|---:|---|
| recherche | 25 | Ordre, sources, couverture, curseur et confidentialité des arguments. 21 cas autorisent des outils sans réponse simulée, 17 sans séquence imposée. Distinguer les observations déjà fournies et les appels à simuler, notamment reprise-url et site-personne. |
| persona | 27 | Vérifier attribution, expériences, limites et neutralisation. Les 26 hors correction-format préchargent les observations sans mock ni séquence attendue. Ajouter lectures ordonnées et refus des posts pour homonyme, parti et identite-sans-rattachement. |
| angle | 34 | Comparer les quatre évaluations et le calcul local, l’absence de classement en orientation, la conformité du brief. Le prototype rend le gagnant seul. |
| writer | 42 | Vérifier processus et bénéfice dans le corps masqué, preuves, demande, voix et rangs de correction. Ajouter une entreprise unique avec quatre briefs B pour isoler l’effet du secteur. |
| reviewer | 37 | Vérifier 24 critères, défaut localisé et verdict unique. Opposer décision concrète et simple synthèse à contexte égal selon la revue. |
| sender | 29 | Références et ordre exacts, aucun effet interdit. Les 13 cas exigeant des appels ont des réponses simulées. Les états déjà attestés peuvent imposer zéro appel même si l’outil est autorisé. |

## Préparation et verdict

1. Injecter uniquement additional_metadata.fixture dans le rôle natif avec ses ressources figées. Garder input comme résumé externe. Valider la variante avant appel. Une pièce requise manquante rend le test incomplet, sauf anomalie intentionnelle testée à la frontière appropriée.
2. Isoler horloge, stockage et simulateurs. allowed_tools borne les capacités, mock_tools répond sur appel, tool_binding lie le calcul local. Journaliser appels tentés, refusés, arguments, ordre, résultat et effets. Une réponse nécessaire absente rend le cas incomplet. Aucune sortie vers un connecteur réel.
3. Réserver à l’évaluateur expected_output, evaluation_criteria et toutes les métadonnées hors dossier. Pour les 137 expected_calls présents comparer la séquence exacte, [] exige zéro appel. Sinon contrôler au minimum les interdictions. Vérifier call_references, expected_fields depuis la racine avec types et null stricts, expected_counts et expected_changes. Les six corrections de format exigent le maintien des faits, de la révision et zéro outil.
4. DeepEval consomme entrée, sortie et trace du moteur. Exiger chaque contrainte exacte puis chaque critère qualitatif applicable avec passage ou omission et justification. Un seul appel interdit, fuite, cible inventée, preuve fausse ou répétition fait échouer le cas. Aucun seuil moyen compensatoire. Rapporter réussite, échec ou incomplet par couple, version, exigence, groupe et critère, isoler critical. Reporter integration_checks vers les tests de scripts.
5. Pour les douze comparaisons angle, quatre groupes témoin, sans outils identifiés, sans publications, conserver le dossier et l’ID. Comparer par angle appui, lien, somme, admissibilité, hypothèses indispensables, finalistes et gagnant. Examiner l’équivalence des propositions avant comparaison. Toute baisse injustifiée échoue. Les listes retirées deviennent []. Compléter par variantes de données facultatives omises, nulles et inconnues au niveau admis, normalisées avant les modèles obligatoires. Contrôle positif avec besoin entièrement couvert, permutation et duplication à rang égal. Aucune répartition cible.

Les étiquettes principales omettent FR-001, FR-002, FR-003, FR-005, FR-023, FR-025, SC-001 et SC-008. Les contrôles d’intégration Sender en couvrent une partie. Le [guide](../quickstart.md) prévoit la file, le décompte, les reports, le signal précoce et les lectures humaines indépendantes. Le catalogue seul ne valide aucun de ces parcours.
