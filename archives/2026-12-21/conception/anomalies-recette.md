# Registre des anomalies de recette — Enrich-v3

## ANO-001 — Une création d’entreprise non confirmée bloque le reste de l’import Twenty

**Statut** Ouverte · **Détectée le** 11 décembre 2026 · **Environnement** Contexte Lab, installation locale · **Campagne** ELECTRICAL

### Impact constaté

Sur 100 prospects collectés, 60 adresses ont été soumises à vérification et 20 contacts étaient admissibles à l’import. Le journal de la campagne confirme 2 contacts et 2 entreprises créés. Au contrôle des adresses dans Twenty, les 18 autres contacts étaient absents. L’utilisateur voit « En échec — réconciliation en cours » et ne peut pas terminer cet import depuis la fiche campagne.

### Séquence observée

1. La campagne a terminé la collecte et la vérification. Les lignes source et les catégories de vérification ont été conservées dans le fichier de travail `leads.sqlite`.
2. À la troisième entreprise, le service a enregistré une intention de création pour `meierenergy.com`. Cette écriture est restée en attente. Le journal compte zéro refus définitif.
3. Au diagnostic, la lecture Twenty par identifiant réservé a répondu HTTP 404. La recherche par domaine et par identifiant LinkedIn n’a trouvé aucune entreprise correspondante.
4. La file locale indique `state=reconciling`, `reason=interrupted`, `failedStage=importation`. Les écritures confirmées sont conservées.

| Référence de diagnostic | Valeur |
| --- | --- |
| Campagne Twenty | `d2339cf4-a72d-44b9-a225-ec95503b3edf` |
| Exécution Zeroshot | `01a26582-405d-7922-8407-cda6c2757468` |
| Identifiant Twenty réservé pour l’entreprise | `6a973e15-3626-4a9e-ad74-541b6c353112` |
| Identifiant LinkedIn de l’entreprise | `73813024` |

### Cause du blocage établie

[ImportService.reconcile](../src/enrich/import_service.py) solde l’écriture uniquement si Twenty confirme une fiche dont l’identité correspond. [Twenty.confirm](../src/enrich/crm.py) renvoie faux pour un 404. L’écriture reste alors en attente. Le [worker](../src/enrich/worker.py) réitère la vérification. Même si la fiche apparaît plus tard et que toutes les écritures sont soldées, cette branche termine la campagne en échec et ne reprend pas les lignes restantes.

La cause de l’interruption **initiale** demeure inconnue. Le 404 provient d’une lecture ultérieure. La réponse à la demande de création initiale reste indéterminée.

### Comportement attendu et critères de recette proposés

Tester avec des lignes synthétiques déjà collectées, en interrompant l’import pendant la création d’une entreprise.

| Scénario | Résultat à vérifier |
| --- | --- |
| Twenty a créé l’entreprise, mais la confirmation a été perdue | La reprise retrouve la fiche, rattache le contact et traite les lignes suivantes sans créer de doublon. |
| L’entreprise reste absente après vérification | La reprise retente la création avec l’identifiant réservé et les données conservées. Une nouvelle interruption au même point reste récupérable. |
| Une entreprise correspondante existe déjà sous un autre identifiant | Le service vérifie la correspondance et réutilise la fiche si elle est confirmée. Une ambiguïté est signalée avant tout rattachement. |
| Twenty refuse définitivement une ligne | Le bilan indique le motif et la ligne concernée. Les autres contacts admissibles sont traités. |
| Twenty reste indisponible ou l’issue reste indéterminée | Après un nombre borné de tentatives, la campagne indique quelle opération reste incertaine et comment reprendre. |
| L’import reprend après un redémarrage ou un import manuel partiel | Les fiches déjà présentes sont reconnues. Chaque contact admissible est comptabilisé une seule fois avec son résultat. La reprise ne déclenche aucun appel Apify. |

**Vérification sur ELECTRICAL après correction.** Rendre compte des 20 contacts admissibles dans le bilan final, conserver les 2 créations déjà confirmées et vérifier les liens entreprise des contacts importés. Le bilan doit distinguer créations, fiches déjà présentes, refus et éventuelles opérations encore incertaines.

### Contournement disponible

Un CSV des 18 contacts absents au moment du contrôle a été préparé dans `~/.local/share/enrich-v3/exports/ELECTRICAL-contacts-restants.csv`. Son import manuel permet de récupérer les contacts. Le rattachement aux entreprises et la réconciliation de la campagne restent à traiter. L’exécution de cet import manuel n’a pas été vérifiée.

## ANO-003 — Données Apify incomplètes sur les fiches People et Companies

**Statut** Ouverte · **Environnement** Contexte Lab · **Campagne examinée** ELECTRICAL

### Écarts vérifiés

La comparaison porte sur les 100 lignes collectées, le [code d’import](../src/enrich/crm.py) et les champs configurés dans Twenty. Les fréquences ci-dessous comptent les lignes source, y compris celles qui ne sont jamais devenues des fiches CRM.

| Donnée reçue | Lignes renseignées | Comportement actuel |
| --- | ---: | --- |
| Secteur d’activité | 100 | L’import conserve le secteur dans le JSON du contact et laisse vide le champ entreprise existant « Activity Sector ». |
| Taille de l’entreprise | 100 | L’import omet la taille de la fiche entreprise et de son JSON source. |
| Localisation du contact | Pays 100, région 80, ville 35 | L’import omet ces trois valeurs, alors que le champ « City » existe déjà sur People. |
| Niveau hiérarchique et fonction | Niveau 100, fonction 46 | Le niveau reste dans le JSON du contact. L’import omet la fonction. |
| Description, technologies et année de création de l’entreprise | Description 95, technologies 78, année 75 | Ces valeurs restent dans le JSON de l’entreprise. |

**Cause vérifiée.** L’import sélectionne les clés Apify à conserver pour chaque objet, puis copie une partie de cette sélection vers les champs Twenty. Une clé omise à la première étape reste absente de la fiche. Une clé conservée uniquement dans le JSON reste difficile à exploiter dans une colonne ou un filtre. Modifier la vue seule laisserait ainsi « City » et « Activity Sector » vides sur les fiches concernées.

### Besoins de correction

- **People et Companies.** Afficher une colonne « Campagne d’origine » avec le nom cliquable de la campagne. Proposition à valider pour les fiches retrouvées plusieurs fois : conserver la campagne de création. La conservation de toutes les campagnes de passage reste une décision ouverte.
- **People.** Renseigner la localisation, la fonction et le niveau hiérarchique lorsqu’ils sont disponibles. Ajouter un statut d’envoi e-mail et une date du dernier envoi effectif. Les valeurs proposées sont « À envoyer », « Envoyé » et « Échec ». Vérifier l’usage actuel du champ texte « Campaign Status » avant toute réutilisation. Conserver l’indication de désinscription dans la vue d’envoi.
- **Companies.** Alimenter le secteur existant et exposer la taille dans une colonne filtrable. Rendre la description, les technologies et l’année de création lisibles dans le détail de la fiche. Si un suivi d’envoi par entreprise est retenu, le calculer depuis ses contacts.
- **Vues de prospection.** Privilégier les champs utiles à la qualification et au contact. Masquer dans ces vues les identifiants techniques, le JSON brut et les champs spécifiques à Kerix. Conserver ces informations dans les fiches ou les vues dédiées.

### Critères de recette proposés

1. Importer une ligne renseignée et vérifier les valeurs sur les deux fiches, notamment la ville du contact, le secteur et la taille de l’entreprise. Vérifier également qu’un champ absent dans la source reste vide.
2. Depuis People et Companies, filtrer sur la campagne par son nom et ouvrir la campagne correspondante. Tester une entreprise commune à deux campagnes selon la règle d’origine retenue.
3. Sur deux contacts d’une même entreprise, enregistrer un envoi pour un seul contact. Vérifier son statut et sa date, ainsi que l’indépendance du suivi de l’autre contact. Un échec de première tentative laisse la date du dernier envoi vide.
4. Vérifier le rattrapage sur des fiches déjà créées à partir des données conservées, sans nouvelle collecte Apify. Préserver les valeurs saisies manuellement et signaler les origines impossibles à établir.

## ANO-004 — Retirer entièrement le module « Campagne Kerix » de Contexte Lab

**Statut** Ouverte · **Signalement utilisateur** Le module est inutilisable et son retrait complet est demandé. La cause de son dysfonctionnement reste indéterminée.

**Périmètre constaté.** Une entrée « Campagne Kerix » figure dans la navigation de Twenty. Les métadonnées de Companies contiennent « ICE Kerix », « Lien Kerix », « Dossier Kerix » et « Dossiers Couverture Kerix ». People contient également « Dossiers Couverture Kerix ». Pour ces éléments, le retrait complet demandé ici remplace la proposition de simple masquage formulée dans ANO-003.

**Travail à prévoir.** Identifier l’application ou la configuration qui installe le module et inventorier sa page, sa navigation, ses champs et relations, ainsi que les éventuelles vues, commandes, fonctions et automatisations qui en dépendent. Relever les données renseignées et les dépendances partagées avant toute suppression. Consigner le sort des données Kerix avec l’utilisateur avant l’exécution du démontage.

**Critères de clôture**

1. L’entrée « Campagne Kerix » disparaît de la navigation et son ancienne page cesse d’être accessible par lien direct.
2. Les éléments exclusivement dédiés à Kerix sont retirés de la configuration installée et de sa source de déploiement. Vérifier leur absence après redéploiement, y compris dans les champs disponibles de People et Companies.
3. Les fiches People et Companies et leurs relations hors Kerix restent accessibles. Vérifier l’ouverture du module « Recherche par secteur », de ses campagnes et de leurs résultats.

## ANO-005 — Le bilan de campagne rend les taux difficiles à interpréter

**Statut** Ouverte · **Module** Recherche par secteur · **Référence de recette** [Maquette HTML](maquette-campagnes.html)

**Constat.** Le bilan juxtapose les métriques de qualité, les verdicts, la couverture et les créations. Les taux de contacts exploitables et de validité des e-mails utilisent des dénominateurs différents. Le signalement porte sur la lecture du bilan. Les compteurs vérifiés sur ELECTRICAL permettent de calculer les trois répartitions attendues.

| Carte attendue | Deux chiffres principaux sur ELECTRICAL | Recette du graphique |
| --- | --- | --- |
| Taux de contacts exploitables | 100 contacts reçus, 20 avec e-mail valide | Sur 100 reçus, afficher 20 % avec e-mail valide, 40 % avec e-mail non validé et 40 % sans e-mail. |
| Bilan d’import | 100 contacts reçus, 2 importés | Sur 100 reçus, afficher 2 % de créations confirmées et 98 % sans nouvelle fiche à ce stade. Indiquer que l’import est interrompu et le bilan provisoire. |
| Couverture e-mail | 60 contacts avec e-mail, 20 avec e-mail valide | Sur 60 avec e-mail, afficher 20 valides (33,3 %), 12 catch-all (20 %), 5 invalides (8,3 %) et 23 inconnus (38,3 %). Inclure les catégories « Autres » et « Non vérifiés » lorsqu’elles sont renseignées. |

**Recette complémentaire.** Accompagner chaque camembert d’une légende avec libellé, effectif et pourcentage. Distinguer une donnée en attente d’un résultat à zéro. Si le dénominateur vaut zéro, afficher un message explicite. Retirer la section « Couverture des données reçues » du bilan.

## ANO-006 — Les actions et la navigation entre liste, fiche et bilan manquent de repères

**Statut** Ouverte · **Module** Recherche par secteur · **Référence visuelle** [Maquette HTML](maquette-campagnes.html)

**Constat.** Les noms de campagne cliquables ressemblent à du texte ordinaire. L’ouverture du détail dans le panneau latéral et le remplacement de la liste par le formulaire rendent le retour à l’historique peu évident. L’utilisateur signale aussi une zone vide en bas. Le widget Bilan réserve 16 lignes de grille. Sa contribution exacte à cet espace reste à vérifier dans Twenty.

**Critères de recette**

1. Garder l’onglet « Campagnes sectorielles » accessible depuis la fiche et le bilan. Permettre de revenir à la liste et d’ouvrir le bilan d’une autre campagne. Rendre l’onglet actif identifiable.
2. Donner aux actions un libellé explicite et une apparence cliquable, par exemple « Ouvrir le bilan ». Vérifier leur visibilité au repos et le focus au clavier. Utiliser les couleurs de manière cohérente avec les libellés des statuts et des graphiques.
3. Remplacer la section « Chronologie » du bilan par la date et l’heure du démarrage réel en tête de page. Avant le démarrage, indiquer que la campagne est en attente. Conserver l’état et l’étape d’interruption lorsqu’ils expliquent un résultat partiel.
4. Afficher les critères renseignés en texte lisible sur la fiche campagne. Retirer leur répétition dans le bilan.
5. Ajuster la disposition à la quantité de résultats. Vérifier sur un bilan vide et un bilan renseigné, sur écran étroit et large, qu’aucun panneau vide ne réserve inutilement de la hauteur et que les légendes restent lisibles.
