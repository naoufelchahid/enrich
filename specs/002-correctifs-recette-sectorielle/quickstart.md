# Recette du correctif

Depuis la racine du dépôt, utiliser Python 3.12, Node/npm compatibles avec le SDK installé, Linux et Zeroshot 17.6.1. Pour la recette intégrée, préparer un workspace Twenty 2.26.0 de test et deux campagnes distinctes. Utiliser les paramètres de l’environnement de recette décrits dans le [guide de 001](../001-recherche-par-secteur/quickstart.md).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
npm --prefix apps/twenty ci
python -m pytest tests/unit/test_import_contacts.py tests/unit/test_worker.py tests/unit/test_queue.py
python -m pytest
npm --prefix apps/twenty test
(cd apps/twenty && npm run build)
```

Lors de l’implémentation, ajouter d’abord les cas de panne aux suites existantes. Vérifier leur échec pour la raison attendue sur la version initiale, puis leur réussite après correction. Pour la recette intégrée, démarrer dans deux terminaux configurés pour le même workspace et le même stockage :

```bash
python -m uvicorn enrich.api:create_app --factory
```

```bash
python -m enrich.worker
```

| Essai | Manipulation et preuve à relever |
|---|---|
| Import ordinaire puis interrompu · SC-001 | Avec les doubles Twenty et Zeroshot des tests, injecter successivement confirmation perdue, absence confirmée avec seconde interruption, autre UUID concordant puis contradictoire, refus définitif, indisponibilité prolongée et redémarrage avec contact manuel. Relever identifiants, liens, compteurs, motif et nombre d’appels Apify avant/après deux reprises simultanées puis successives. Vérifier le rejet de l’ancien jeton, la poursuite du lot dès résolution et la suspension au troisième cycle infructueux. Comparer avec le [contrat de reprise](contracts/reprise.md). |
| Formulaire · R1, R2, R7 et R8 | Exécuter les parcours détaillés dans la [spécification](spec.md). Tester notamment les bornes 10M/5M puis 10M/25M, deux villes, retrait d’un secteur sous filtre et double activation. Comparer les critères de la fiche au formulaire. Une seule fiche par soumission valide. |
| Navigation et bilan · R3 à R5 | Ouvrir deux campagnes depuis la même liste, alterner fiche et bilan puis revenir au clavier à la ligne d’origine. Sur 50 reçus, 30 avec e-mail, 12 valides et 9 créés, vérifier les parts principales 24 %, 40 % et 18 % sur leurs propres bases. Ajouter 6 catch-all, 3 invalides et 9 inconnus aux 12 valides. Tester ensuite autres, non vérifiés, base nulle, catégorie mesurée à zéro et mesure en attente. Ouvrir un contact créé. Distinguer les actions de relance et de reprise. |
| Présentation · SC-004, SC-006 à SC-009 | Capturer formulaire, sélecteur, liste, fiche et bilan vide/rempli à 360 et 960 px utiles et dans le panneau à sa largeur mesurée. Tester à la souris et dans les deux sens au clavier. Vérifier focus, absence de défilement horizontal, marge basse et lisibilité des légendes sans survol. |
| Colonnes CRM · R6, SC-002 | Exécuter T038 sur les 29 lignes brutes. Avant l’import, consigner les résultats attendus selon le [contrat Twenty](contracts/twenty.md). Dans le workspace, comparer les 14 et 22 en-têtes à FR-020 et contrôler les cellules et les rattachements selon SC-002 avec les quatre témoins ci-dessous. Vérifier l’absence de création People pour chaque ligne exclue. |
| Relations et rattrapage · R6, SC-002, SC-010 | Sur deux contacts et une entreprise commune à deux campagnes, vérifier l’identifiant partagé de l’entreprise. Ouvrir les origines depuis le filtre. Consigner la précondition vérifiée sur l’instance. Si elle manque, vérifier la prévisualisation seule et son motif. Si elle est disponible, appliquer le rattrapage, contrôler les saisies manuelles et vérifier zéro modification au second passage. |
| Suivi People · SC-002, SC-010 | Utiliser le mode relevé en T020. Sans producteur exploitable, ouvrir « Consigner un essai d’envoi » sur la fiche People. Sur A, enregistrer un succès puis un échec et vérifier « Échec » avec la date du succès. Sur B, enregistrer un premier échec et vérifier « Échec » avec une date de dernier succès vide. Rejouer le même événement ou valider deux fois le même formulaire et vérifier qu’un seul essai est enregistré. Contrôler que chaque action préserve la désinscription et le suivi de l’autre contact. |
| Kerix · SC-005 | Photographier l’état initial et inventorier données, objets exclusifs et dépendances partagées. Après décision documentée sur les données et retrait en recette, vérifier le lien direct, les champs sélectionnables et la navigation. Redéployer depuis la source identifiée et répéter. Ouvrir une campagne sectorielle avec résultats et suivre ses relations People–Companies. |

### Rattrapage depuis une fiche · T022

1. Depuis le suivi People, ouvrir une fiche témoin dont la ville est vide et pour laquelle les données conservées prouvent Casablanca. Choisir « Prévisualiser le rattrapage ». Vérifier que la proposition indique Casablanca et que la ville de la fiche reste vide.
2. Si l’écriture conditionnelle est disponible, choisir « Appliquer le rattrapage ». Vérifier le résultat « appliqué » pour la ville, puis rouvrir la fiche et lire Casablanca. Refaire le parcours et relever zéro modification supplémentaire.
3. Sur un deuxième témoin identique, prévisualiser Casablanca, puis enregistrer Rabat depuis une autre session avant d’appliquer la proposition initiale. Vérifier « ignoré — renseigné entre-temps » pour la ville et relire Rabat. Si l’instance ne garantit pas l’écriture conditionnelle, vérifier à la place le motif de prévisualisation seule et la conservation de la valeur en fiche.
4. Refaire le parcours depuis le suivi Companies avec une entreprise témoin, un champ vide et une valeur source prouvée. À chaque essai, relever l’identifiant de la fiche ciblée, le résultat par champ et le nombre de modifications. Contrôler qu’une autre fiche du même objet conserve ses valeurs.

### Témoins de ville pour T040

Relever les valeurs, identités et rattachements avant import. Employer une adresse distincte pour chaque témoin People et contrôler le rattachement des deux fiches réutilisées après import.

| Fiche avant import | Ville source | Après import ordinaire | Après rattrapage explicite |
|---|---|---|---|
| Absente | Casablanca | Casablanca | Casablanca |
| Existante, ville Rabat | Casablanca | Rabat | Rabat |
| Existante, ville vide | Casablanca | Vide | Casablanca si la valeur est prouvée et l’écriture protégée. Sinon, vide avec motif. |
| Absente | Vide | Vide | Vide en l’absence de nouvelle preuve. |

### Traces de reprise à joindre à SC-001

1. Sur Zeroshot 17.6.1, lancer le graphe sectoriel avec un double Twenty qui perd la réponse de création de la troisième entreprise. Relever la séquence `importation → verification_import → importation`, la génération inchangée, l’UUID retrouvé, le contact rattaché et la ligne suivante traitée. Comparer les appels Apify avant et après la boucle.
2. Interrompre complètement le run pendant un épisode de vérification, puis redémarrer le service. Relever la génération remplacée, le rejet de son jeton et le premier nœud exécuté sur le lot conservé (`verification_import`). Vérifier la conservation du budget, puis la suspension au troisième cycle infructueux. Rendre le CRM disponible et activer deux fois « Reprendre l’import ». Vérifier une seule tentative, une entrée à la vérification et la clôture avec les liens attendus. Relever les compteurs et confirmer zéro nouvelle exécution de collecte, normalisation ou qualification.

Pour chaque écart, consigner campagne de test, entrée, état observé et résultat attendu. Les identités et compteurs de référence figurent dans le [modèle de données](data-model.md).


### Témoin initial · T001 et T002 · 12 décembre 2026

Au commit `1cd1ac0`, Python 3.12.3 et pytest 9.2.0 ont exécuté 73 tests avec `pyproject.toml`. Résultat initial : 71 réussites et deux échecs dans `tests/unit/test_contracts.py` (lecture du modèle de payload et comparaison du schéma empaqueté). Sous Node 24.14.0, les quatre suites Vitest ont échoué au chargement et le build SDK a échoué à la résolution du même catalogue. Le modèle de payload et le schéma se trouvent désormais dans `prompt documentation /001/`. Après correction des chemins, pytest passe les 73 tests en 123 s avec un avertissement de dépréciation Starlette/TestClient. Vitest passe 13 tests et le build depuis le dossier de l’application valide les types et produit sept fichiers.

Le relevé suivant provient des métadonnées actives et du composant installé sur le serveur Twenty 2.26.0 de Contexte Lab (port 3005). Le source installé de l’historique et celui du dépôt ont la même empreinte SHA-256, `54f23928bf3790570e6539d42e1447055599fa52d02f20b1956d601fe5374221`.

| Surface installée | Témoin à comparer après correction |
|---|---|
| Page « Recherche par secteur » | Entrée de navigation de type page, un onglet du même nom, widget de 12 colonnes sur 8 lignes. L’historique présente nom cliquable, date et état, du plus récent au plus ancien. « Nouvelle campagne » ouvre le formulaire à la place de la liste. « Actualiser » relit les campagnes. Le nom ouvre le panneau de la campagne sélectionnée. |
| Vue native Campagnes sectorielles | Ouverture en panneau. Colonnes visibles dans l’ordre : Campagne, Version de projection, Compte autorisé, Critères, Admission, Démarrage, Fin, État, Run Zeroshot, Étape en échec, Motif, Compteurs, Personnes créées, Archivage, Conservation, Creation date, Created by, Last update, Updated by, Suivi de la campagne. |
| Fiche et commandes | La commande épinglée « Suivi » (« Suivre ou relancer la campagne ») est active sur la sélection de fiche. L’onglet « Bilan » contient « Résultats de la campagne » sur 12 colonnes et 16 lignes. Le composant donne accès à la fiche complète et permet de réessayer un lancement incertain. |
| Relations | `person.company` et `company.people` relient les deux objets. La campagne conserve les identifiants des personnes créées dans `createdPeople` (JSON). Les métadonnées des deux objets ne contiennent aucune relation native vers la campagne d’origine. |

### Jeux synthétiques communs · T003

Les [références](fixtures/references.json) fournissent deux projections de campagne au format du composant Twenty. Les UUID servent à relier les fiches simulées. Lors d’un import réel, effectuer les rapprochements par e-mail et domaine, puis relever les UUID attribués par le CRM.

| Jeu | Préparation et résultats attendus |
|---|---|
| Historique A | Charger la première campagne. Son archive est purgée. Le journal synthétique `historicalWrites` atteste la création de l’entreprise Atelier témoin et de P01. Le seul compteur historique conservé est une création People. L’effectif reçu est inconnu. |
| Campagne B remplie | Initialiser le double CRM avec `beforeB`, qui contient Atelier témoin et trois contacts. Donner les [50 lignes](fixtures/lignes.json) au collecteur puis les [30 verdicts](fixtures/verdicts.json) au vérificateur simulé. Comparer le résultat à la deuxième campagne. Les 12 valides comprennent P01 à P03 déjà présents et P04 à P12 créés. Les neuf créations pointent vers la même entreprise que P01. |
| Bilan B vide | Sur un essai indépendant avec les mêmes critères, fournir deux tableaux vides pour les lignes et les verdicts. Comparer à `emptyCampaignVariant`. Les populations sont mesurées à zéro et les taux sont non calculables. |
| Témoins de ville pour T040 | P02 a déjà Rabat, P03 a une ville vide. Leur source indique Casablanca. P04 et P05 sont absents avant B, avec respectivement Casablanca et une ville source vide. Les villes dans `expectedPeopleCreatedByB` décrivent la cible après le correctif de mapping. |

Le rejeu local des nœuds de collecte, normalisation, qualification et import, avec SQLite temporaire et CRM simulé, donne 50 reçus, 30 avec e-mail, 12 valides, 9 créations et 3 contacts préexistants. Les autres verdicts sont 6 catch-all, 3 invalides et 9 inconnus. Les trois taux de contrôle sont 12/50 = 24 %, 12/30 = 40 % et 9/50 = 18 %. Le même rejeu sur la variante vide donne quatre effectifs nuls. Aucun appel acteur ou envoi n’est nécessaire.

### Installation de recette · T003

L’[inventaire REST des champs](fixtures/champs-installes.csv) relève les noms, libellés, types, identifiants d’installation et identifiants universels des 33 champs de Person, 29 de Company et 28 de Campagne sectorielle. People expose notamment `city`, `campaignStatus`, `prospectingUnsubscribed` et `sectorPersonSource`. Companies expose `activitySector`, `address`, `sectorLinkedinUid` et `sectorCompanySource`.

Le catalogue compilé du composant installé a été comparé propriété par propriété au [schéma du service](../../src/enrich/apify-leads-finder-input.schema.json). Ses 20 définitions correspondent, valeurs de listes comprises. Les groupes du formulaire sont Recherche (2), Contact (5), Localisation (4) et Entreprise (9).

Le SDK 2.26.0 construit les composants frontaux, les pages, les widgets, la commande de sélection et la fonction logique. Dans l’installation, la page autonome et le widget de fiche référencent des composants frontaux. L’historique utilise le client REST et ouvre le panneau avec l’identifiant de la campagne. La fonction `launchSectorCampaign` expose la route POST authentifiée `/recherche-par-secteur/lancer`. Le relevé couvre les métadonnées et le code installé. Les mesures visuelles au clavier et aux largeurs de 360 et 960 px relèvent de la recette d’interface.

### Résultats des deux reprises · SC-001

Chaque essai utilise une campagne indépendante avec quatre lignes admissibles, quatre domaines distincts et un e-mail par domaine. La panne injectée est la perte de la réponse du POST de la troisième entreprise. Le déclencheur de l’interruption historique ELECTRICAL demeure inconnu.

| Essai | Résultat observé | Trace horodatée |
|---|---|---|
| Confirmation tardive | Le même run vérifie deux fois la troisième entreprise. À la troisième lecture, son UUID est confirmé. L’importateur rattache le troisième contact, puis traite la quatrième ligne une fois. L’appel Leads Finder et l’appel Email Verifier précèdent la boucle. | [Événements, nœuds et identifiants](preuves/late.json) |
| Arrêt du run et du worker | Le premier processus worker s’arrête après deux cycles. Le nouveau processus reprend sur la SQLite conservée. La génération 2 commence au vérificateur et suspend au troisième cycle. L’ancien jeton reçoit 403. La génération 3 entre directement à la vérification et clôture avec quatre contacts et quatre entreprises. | [Générations, décisions, reprise et compteurs](preuves/restart.json) |

Pour reproduire les deux essais de service avec des fournisseurs simulés, depuis la racine du dépôt :

```bash
preuves=$(mktemp -d)
ENRICH_TEST_EVIDENCE="$preuves" .venv/bin/python -m pytest -q \
  'tests/integration/test_campaign_graph.py::test_sector_graph_in_zeroshot[late]' \
  'tests/integration/test_campaign_graph.py::test_sector_graph_in_zeroshot[restart]'
```

Les champs `actorsBefore` et `actorsAfter` enregistrent les appels au double Apify. Les événements `create` indiquent l’UUID réservé et le rattachement. Les événements `verification` donnent le compteur persistant et le reste à traiter. Les horodatages des événements de service sont en secondes Unix, ceux des exécutions Zeroshot en millisecondes.

Sur un nouveau workspace Twenty 2.26, configurer le workflow standard avant le premier import. Charger les variables de l’environnement de recette. Lorsque le workflow est actif, fournir dans `TWENTY_WORKFLOW_MEMBER_TOKEN` un jeton de session d’un membre autorisé à gérer les workflows.

```bash
.venv/bin/python -m enrich.company_workflow
```

La commande cible l’UUID du workflow livré par Twenty pour ce workspace. Elle ajoute la condition « entreprise vide » au déclencheur existant et publie la version via l’API Twenty. Les filtres de provenance restent en vigueur. Une seconde exécution vérifie la condition. En présence d’un brouillon utilisateur, ajouter la condition dans ce brouillon depuis l’éditeur de workflow avant de le publier.

Pour rejouer la seconde preuve avec un workspace Twenty de recette, installer le module dans ce workspace et configurer sa fonction de reprise pour joindre le service temporaire sur le port de l’essai. Définir `ENRICH_TEST_TWENTY_CONFIG` comme le chemin d’un fichier JSON privé contenant `base` (URL de Twenty), `ws` (UUID du workspace), `member` (UUID userWorkspace du membre autorisé), `token` (jeton de session de ce membre), `host` et `port` (adresse d’écoute du service joignable depuis Twenty), et `secret` (secret partagé de la fonction). Exécuter ensuite le test `[restart]` ci-dessus. Il crée une campagne et quatre paires personne–entreprise dans ce workspace.

Le test monte le composant React de la fiche dans Happy DOM, lit la campagne suspendue dans Twenty, active deux fois le bouton et compte les requêtes émises. Il rejoue ensuite la requête via la fonction installée et relit dans le CRM chaque personne et son entreprise.

Dans la trace de redémarrage livrée, la fiche suspendue de Twenty 2.26.0 reçoit deux activations et émet un POST. La fonction installée répond 202, puis 200 au rejeu pour la même génération 3. Après clôture, une seconde lecture REST confirme les quatre couples d’UUID personne–entreprise (`twenty_links_reread`). Le scénario de confirmation tardive utilise un CRM simulé. Les deux essais utilisent des doubles Apify.

### Rattachements des entreprises sans nom

Sur un workspace neuf, le workflow standard « Create company when adding a new person » se déclenche sur la création ou le changement d’e-mail. Sa recherche ramène les domaines au domaine enregistrable et choisit la première entreprise correspondante. L’étape de mise à jour réécrit ensuite le lien fourni par l’import. Les quatre exécutions Twenty du lot témoin permettent de comparer les UUID reçus, choisis et écrits.

| Essai avec quatre entreprises sans nom et un domaine d’e-mail commun | À la création | Après 90 secondes |
|---|---:|---:|
| Workflow standard d’origine, instance isolée | 4 liens corrects | 1 sur 4 |
| Workflow limité aux personnes sans entreprise, même instance | 4 liens corrects | 4 sur 4 |
| Contexte Lab, workflow standard absent | 4 liens corrects | 4 sur 4 |

Sur l’instance isolée, aucun des quatre contacts déjà rattachés n’a lancé le workflow corrigé. Un cinquième contact créé sans entreprise a déclenché une exécution et reçu l’entreprise attendue. Les trois liens erronés du lot témoin ont ensuite été rétablis à partir des UUID du test, puis relus. Sur Contexte Lab, la troisième fiche a également été ouverte dans Browsentic et les huit fiches synthétiques ont été retirées après vérification. Les UUID, les relectures et les résultats d’exécution figurent dans la [preuve de rattachement](preuves/rattachements.json).

### Recette de clôture de la phase 3

Le [test des interruptions](../../tests/integration/test_campaign_graph.py) repart d’une nouvelle campagne SQLite de quatre adresses pour chaque essai. Il appelle l’importateur et le vérificateur utilisés par le graphe. Le CRM y est simulé pour contrôler précisément le moment des réponses.

| Incident injecté sur la troisième ligne | Résultat contrôlé |
|---|---|
| Confirmation perdue | Deux décisions de revérification bloquent la quatrième ligne. Une confirmation au troisième cycle permet le rattachement et la clôture. |
| Absence confirmée deux fois, puis deuxième interruption | Les trois tentatives de création de l’entreprise ont le même UUID et le même corps. Les quatre contacts sont finalement créés. |
| Autre UUID | Une fiche concordante fournit l’UUID du rattachement. Des indices contradictoires suspendent la campagne et bloquent la ligne suivante jusqu’à résolution. |
| Refus définitif de l’entreprise | Le bilan désigne la troisième ligne, l’entreprise et le contact concerné. Le quatrième contact est créé. |
| CRM indisponible | Le troisième cycle suspend avec le motif, l’opération et deux contacts restants. Deux reprises explicites successives conservent les créations acquises. Le rejeu de chaque commande renvoie 200 et chaque ancien jeton est rejeté. |
| Contact ajouté manuellement pendant l’arrêt | Après réouverture du journal, l’adresse compte comme préexistante. Le lot clôture avec trois créations et un préexistant. |

Les [tests du journal et du CRM](../../tests/unit/test_import_contacts.py) vérifient aussi une panne dès la première lecture, une pagination incomplète et l’apparition d’un contact manuel entre les deux observations d’absence et la réémission. Les [tests de file](../../tests/unit/test_queue.py) rouvrent un ancien schéma SQLite. Si les verdicts indispensables manquent, le lot reste suspendu avec un nombre restant inconnu. Le [test de la commande HTTP](../../tests/integration/test_launch_api.py) vérifie deux appels concurrents sur le même lot.

Les traces Zeroshot et la preuve Twenty du tableau SC-001 ci-dessus documentent les exécutions sur le runtime installé. La recette automatisée courante utilise les doubles Apify et CRM. Les lectures de contrôle sur People et Companies dans Contexte Lab ont confirmé que les deux routes renvoient un indicateur de page suivante et un curseur.

Validation du 12 décembre 2026 · 103 cas pytest distincts réussis sur les passages complémentaires, dont trois parcours sur Zeroshot 17.6.1. Vitest compte 16 réussites et un scénario réservé au workspace Twenty isolé, dont la preuve est conservée ci-dessus. Le build SDK a compilé neuf fichiers et le manifeste expose la route POST authentifiée de reprise.

### Phase 4 · Saisie et lancement · 12 décembre 2026

Recette dans Chromium sur une installation Twenty 2.26.0 isolée. Le module installé a utilisé son authentification, ses fonctions de lancement et les fiches réelles du CRM. Un service local de recette a simulé l’admission en file, la réponse incertaine puis le refus définitif.

| Contrôle | 360 px utiles | 960 px utiles |
|---|---|---|
| R1 | Parcours au clavier, une colonne. [Formulaire](preuves/us6/twenty-form-360.png) et [sélecteur](preuves/us6/twenty-selecteur-360.png). | Parcours à la souris, deux colonnes. [Formulaire](preuves/us6/twenty-form-960.png) et [sélecteur](preuves/us6/twenty-selecteur-960.png). |
| Relecture | [Fiche à 360 px](preuves/us6/twenty-fiche-360.png) | [Fiche à 960 px](preuves/us6/twenty-fiche-960.png) |
| R8 | Marge interne sous les actions de 16 px et débordement horizontal de 0 px. | Marge interne sous les actions de 16 px et débordement horizontal de 0 px. |

Les deux largeurs ont été mesurées sur le contenu du module. Les mesures R8 couvrent le formulaire initial, le sélecteur ouvert, les bornes inversées et le maximum corrigé. Les sept couples de couleurs de texte vérifiés dans le formulaire ont un contraste compris entre 6,03:1 et 14,45:1.

À chaque largeur, la fiche a restitué le nom saisi, 100 contacts, Casablanca et Rabat, les secteurs inclus `construction` et `computer software`, le secteur exclu `internet` et les bornes 10M et 25M. Le retrait de `real estate` et l’erreur préalable sur 10M/5M ont conservé les autres valeurs. Dans l’espace isolé du nouvel essai, le CRM contient une seule ligne pour « Recette secteurs étroite · contrôle » et une seule pour « Recette secteurs large · contrôle » après double activation. « Rejeu US6 » compte également une seule fiche après la réponse incertaine et la nouvelle tentative. « Refus US6 » affiche le motif du refus au lancement et permet de revenir à l’historique.

**Comparaison avant et après correctif.** Dans Chrome 154.0.8037.92, le test échoue sur Twenty 2.26.0 d’origine dès l’ouverture du sélecteur. Le bouton `company_industry` conserve le focus. Avec le moteur corrigé, le même test passe à 360 et 960 px de largeur utile. [Test Playwright](../../apps/twenty/tests/browser/campaign-focus.mjs) · [Correctif et procédure](../../apps/twenty/patches/README.md)

| Vérification sur le moteur corrigé | Résultat aux deux largeurs |
|---|---|
| Ouverture et navigation | La recherche reçoit le focus. Tab atteint la première case, les flèches déplacent le focus et Maj+Tab revient à la recherche. Échap et « Fermer » rendent le focus au déclencheur. Un groupe sans recherche rouvre sur sa valeur sélectionnée. |
| Retrait au clavier | Six sélections conservées à la fermeture. Après expansion et retrait de la cinquième, le focus passe à « Retirer management consulting ». Après le dernier retrait, il revient au déclencheur. |
| Première erreur | Les volumes vide, nul, négatif et décimal ciblent le champ volume. Une fois le volume corrigé, 10M/5M cible le maximum. Les deux villes restent saisies et le navigateur observe zéro requête de lancement pendant ces essais. |
| Relecture et double activation | Une seule ligne CRM par essai R1. Les valeurs de la fiche correspondent au formulaire, dans leur ordre et dans leurs groupes. Les captures ci-dessus proviennent de cette exécution. |

Le parcours de refus et de rejeu a également été rejoué sur l’instance corrigée. Le refus affiche son motif. Après une réponse incertaine, la nouvelle tentative ouvre la fiche et le comptage donne une ligne pour « Rejeu US6 ».

L’image de recette locale `enrich-test/twenty:2.26.0-focus-recette` contient les modules de focus compilés et intégrés au fichier de rendu de l’image officielle. Son fichier de rendu a la même empreinte SHA-256 que celui servi pendant les tests, `b298a353468cbad50d1cfc9ab292669e1eac1c1f4aeb0ae0dfa4e988b9dc11ef`. La reconstruction intégrale du frontend depuis les sources a été interrompue après la validation ciblée.

Validation automatisée · Vitest compte 26 réussites et un test d’intégration de reprise réservé à son environnement. Les 12 tests Python de contrat passent. Le build SDK valide TypeScript et produit 11 fichiers.

## Phases 6 et 7 · Bilan et navigation

La recette SC-003 utilise 50 contacts reçus, 30 avec e-mail, 12 valides et 9 créations. Les cartes affichent respectivement 24 % des reçus exploitables, 18 % des reçus importés et 40 % d’e-mails valides parmi les contacts avec e-mail. Le test de composant vérifie séparément chaque ligne de légende, les six verdicts, la virgule décimale, la base nulle et les mesures en attente. Le test de projection couvre les écritures incertaines, le reste à traiter, les refus et la conservation des identifiants confirmés.

Pour rejouer SC-004 dans un espace de recette, préparer deux campagnes closes nommées « Témoin vide » et « Témoin rempli » avec ces deux jeux de mesures. Installer le module et le [correctif de focus pour Twenty 2.26.0](../../apps/twenty/patches/README.md). Renseigner `TWENTY_TEST_FORM_URL` avec l’URL de la page de liste et `TWENTY_TEST_STORAGE_STATE` avec une session Playwright authentifiée. Le [test navigateur](../../apps/twenty/tests/browser/campaign-history.mjs) ouvre les deux fiches, lit leurs bilans et vérifie le retour au bouton de la campagne d’origine avec Tab et Maj+Tab.

```sh
(cd apps/twenty && node tests/browser/campaign-history.mjs)
```

La recette utilise un workspace Twenty 2.26.0 isolé. Les champs préexistants City, Activity Sector et Désinscrit de la prospection y ont été reproduits pour installer les vues People et Companies. Le panneau par défaut mesure 399 px utiles. Pour contrôler les deux dispositions du bilan, la recette règle aussi la largeur du panneau de test avant le chargement et mesure le composant rendu.

| Largeur utile | Bilan vide | Bilan rempli |
|---|---|---|
| 360 px | [Capture](preuves/us4/bilan-vide-360.png) | [Capture](preuves/us4/bilan-rempli-360.png) |
| 399 px, panneau par défaut | [Capture](preuves/us4/panneau-vide.png) | [Capture](preuves/us4/panneau-rempli.png) |
| 960 px | [Capture](preuves/us4/bilan-vide-960.png) | [Capture](preuves/us4/bilan-rempli-960.png) |

Les quatre retours depuis la fiche ou le bilan ont rendu le focus à la campagne d’origine. Les deux campagnes présentent trois cartes empilées à 360 px et une première carte pleine largeur suivie de deux cartes côte à côte à 960 px. Les mesures du composant et des légendes montrent zéro débordement horizontal dans les quatre cas. Validation locale du 12 décembre 2026 · 113 tests Python réussis, 33 tests Vitest réussis, un test de reprise réservé à sa configuration dédiée et build SDK réussi (21 fichiers).

## Phase 8 · Retrait Kerix sur Contexte Lab

Le 12 décembre 2026, les 3 dossiers ont été supprimés sans archive selon la [décision du responsable](contracts/twenty.md#inventaire-de-retrait-kerix--12-décembre-2026). Le paquet de déploiement dans Enrich-v2 et la route dédiée du proxy de recette ont été retirés. Le service historique et son journal SQLite de recette sont conservés.

Le SDK Twenty a redéployé les 21 fichiers de Recherche par secteur. La requête authentifiée `getPageLayout` pour l’ancien lien `/page/99f99147-5e01-4ec5-b064-49f8157e7270` renvoie « Page layout … not found ». Dans le navigateur, Twenty redirige cet ancien lien vers `/not-found` et affiche « Page non trouvée ». La même requête de métadonnées retrouve la page Recherche par secteur. Le catalogue REST des objets et champs ne contient plus de référence Kerix. Les métadonnées comptent zéro commande et zéro entrée de navigation Kerix. Les campagnes Prospects et ELECTRICAL ont été relues par REST, puis chaque lien de création a été suivi jusqu’à People et Companies. Les quatre triplets d’identifiants sont identiques avant la suppression, après la désinstallation et après le redéploiement.

## Phase 9 · Panneau de résultats et actions

La recette navigateur du 12 décembre 2026 a utilisé un workspace Twenty 2.26.0 isolé et le moteur de focus décrit plus haut. Le panneau par défaut mesure 399 px utiles. Dans R3, quatre allers-retours au clavier depuis les fiches et bilans des deux campagnes ont rendu le focus à la ligne d’origine. Dans R4, le contact du bilan rempli ouvre sa fiche People. Les nombres et les libellés restent lisibles en niveaux de gris. Les 12 valides représentent 24 % des 50 reçus et 40 % des 30 contacts avec e-mail. Les 9 créations représentent 18 % des reçus.

| Largeur utile | Bilan | Marge sous le contenu | Débordement horizontal | Libellés tronqués |
|---|---|---:|---:|---:|
| 360 px | Vide | 16 px | 0 px | 0 |
| 360 px | Rempli | 16 px | 0 px | 0 |
| 960 px | Vide | 16 px | 0 px | 0 |
| 960 px | Rempli | 16 px | 0 px | 0 |

Dans R5, deux activations au clavier sur l’admission incertaine ont produit un POST au service FastAPI, une réponse 202 et l’état « En attente ». Sur l’import suspendu, la fiche a affiché le motif, l’opération et le contact restant. Deux activations ont produit un POST de reprise, une réponse 202 et le message « Reprise de l’import admise ». Cette recette cible l’action du panneau. La [trace du worker](preuves/restart.json) documente la clôture du lot et la relecture des liens après reprise.

Le formulaire a également été rejoué à 360 et 960 px sur cette instance. Les deux passages au clavier ont validé le focus, le retrait des sélections et la correction des erreurs.

Le widget Bilan utilise le mode vertical. Sur l’installation préexistante, le SDK 2.26.0 a conservé le mode GRID de l’ancien onglet au premier redéploiement. Une migration ciblée a passé cet onglet en VERTICAL_LIST en conservant son identifiant, puis la version des métadonnées et le cache Twenty ont été actualisés. Une installation neuve applique directement le mode du manifeste.

Pour rejouer les mesures avec les témoins et les variables de session décrits en phases 6 et 7, lancer `node tests/browser/campaign-results.mjs` depuis `apps/twenty`. Le [test navigateur](../../apps/twenty/tests/browser/campaign-results.mjs) mesure le contenu rendu à chaque largeur. Validation locale du module · 38 tests Vitest réussis, un test réservé à sa configuration d’intégration et build SDK réussi (21 fichiers).

## Phases 10 et 11 · Colonnes source et recette transversale

Le test `tests/unit/test_crm_source_columns.py` compare les 36 colonnes aux 29 lignes du fichier Leads Finder, avant qualification. Les deux vues natives s’appellent « Apify ». Le libellé visible est la clé source exacte. Le nom API est construit avec le préfixe `apify` suivi des mots de la clé en PascalCase. Par exemple, `company_annual_revenue_clean` correspond à `apifyCompanyAnnualRevenueClean`. Le SDK attend une définition de champ par fichier. Les [champs People](../../apps/twenty/src/objects/apify/person) et [champs Companies](../../apps/twenty/src/objects/apify/company) portent les identifiants universels utilisés par les vues.

Les colonnes source utilisent le type texte pour conserver la casse de l’e-mail, les espaces, les codes postaux et la représentation des montants. Le nombre source est affiché en décimal. Le JSON historique conserve les types reçus. À la création, le mapping alimente aussi les champs métier, dont l’e-mail de rapprochement, le domaine, City et Activity Sector. Une fiche réutilisée conserve ses cellules. Pour les anciennes fiches, « Prévisualiser le rattrapage » retrouve les valeurs démontrables dans les données conservées. Seule l’application explicite écrit les propositions encore valides.

### Lot brut et quatre témoins de ville

Le [relevé de recette](preuves/us8.json) contient les attentes fixées avant l’import, les résultats par rang, les identifiants des deux campagnes partageant l’entreprise et les colonnes installées. Les verdicts sont ceux d’un double déterministe. Les rangs 1, 2, 3 et 6 reçoivent `ok`, le rang 4 `invalid`, le rang 5 `catch_all` et le rang 8 `unknown`. Les 22 autres lignes sont exclues avant vérification. Les quatre lignes admissibles donnent trois créations People et une réutilisation. La fiche du rang 2 garde son entreprise initiale et Rabat. Les rangs 3 et 6 pointent vers la même entreprise. Les identifiants avant et après permettent également de vérifier qu’aucune ligne exclue n’a créé de contact.

Sur les quatre témoins distincts du guide, la relecture après import donne Casablanca, Rabat, vide et vide. Le rattrapage explicite donne Casablanca, Rabat, Casablanca et vide. Le rejeu effectue zéro modification. La recette a révélé que, sur Twenty 2.26.0, juxtaposer l’identifiant et la condition de vacuité dans le filtre GraphQL pouvait modifier une fiche voisine. Le service combine désormais les prédicats dans un groupe `and` explicite. La relecture vérifie la conservation de la fiche voisine et celle de Rabat après une saisie concurrente.

Le champ métier Companies `phones` est présent sur Contexte Lab. Un workspace neuf peut en être dépourvu. En cas de refus explicite de ce champ par Twenty, l’import conserve le téléphone source et réémet la création avec le même identifiant. La recette des cellules a reproduit le champ métier de Contexte Lab dans le workspace isolé.

### Reprise, extensions Twenty et retrait Kerix

Le graphe contient cinq nœuds script, avec un importateur et un vérificateur de reprise. La [trace de confirmation tardive](preuves/phase11/late.json) montre le retour au même importateur. La [trace de redémarrage](preuves/phase11/restart.json) couvre la révocation du jeton, la suspension au troisième cycle et la reprise depuis la fiche Twenty installée. Deux activations ont produit un POST. Le lot clôture avec quatre créations People, quatre créations Companies et zéro ligne restante. Les deux appels au double Apify sont identiques avant et après la reprise.

Le build SDK 2.26.0 produit 21 fichiers. Le manifeste déclare quatre vues, deux pages, six composants frontaux, quatre commandes et quatre fonctions HTTP. Sur Contexte Lab, la relecture de l’ancien identifiant de page Kerix renvoie « not found ». L’inventaire retrouve zéro champ, commande et entrée de navigation Kerix. Les quatre triplets campagne–contact–entreprise ont la même empreinte que le relevé de phase 8 après redéploiement.

### Navigation et mesures

Chromium a vérifié l’ordre des 14 et 22 libellés rendus. Dans les deux vues « Suivi de prospection », le filtre sur « Campagne d’origine » a retrouvé la campagne du lot brut par son nom. Sa relation a ouvert la fiche. Les deux contacts de campagnes différentes renvoient au même identifiant Companies et l’entreprise conserve sa campagne de création.

Le formulaire a accepté Casablanca et Rabat, le retrait d’un secteur sous filtre et la correction de 10M/5M en 10M/25M. Le comptage dans le workspace a retrouvé une seule campagne pour chaque double activation et une seule campagne après le rejeu de l’admission incertaine. Le refus définitif a affiché son motif. Pour les retours au clavier depuis le panneau, la recette a installé le correctif complet de focus des titres et de retour à la ligne d’origine décrit en phase 7. Le moteur compilé utilisé en recette porte l’empreinte SHA-256 `e84c5541b0365c9f38ffa5c5c1ad4a56dff349d4ea498941589abaf6c8855205`.

Les tests des bilans vide et rempli ont mesuré 16 px de marge basse, zéro débordement et zéro légende tronquée aux deux largeurs utiles. Le lot de référence affiche 24 %, 40 % et 18 % sur les bases spécifiées. Les captures de cette exécution et les deux traces Zeroshot figurent dans le [dossier de recette transversale](preuves/phase11/).

Le panneau a admis « Réessayer le lancement » et « Reprendre l’import » avec un POST par action après double activation. Le clic sur un contact créé depuis le bilan a ouvert sa fiche People. La suite finale compte 145 tests pytest réussis, avec un avertissement de dépréciation Starlette. Les six suites Vitest comptent 38 réussites autonomes. Le cas Vitest conditionnel SC-001 a été exécuté avec le workspace installé par le test de redémarrage.

Depuis les commandes épinglées des fiches People et Companies, Chromium a ouvert la prévisualisation puis appliqué le rattrapage sur chaque fiche témoin. Depuis People, la saisie d’un essai a affiché « Essai enregistré. ». Les contrôles d’idempotence et de conservation du dernier succès figurent dans le [relevé par fiche](preuves/us8.json).
