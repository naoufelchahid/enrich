# Guide de validation · Recherche par secteur

## Préparer l'environnement

Ces commandes ciblent les fichiers et points d'entrée à livrer pendant l'implémentation. Prévoir Python 3.12, Node et npm compatibles avec le SDK de l'instance Twenty, Zeroshot 17.6.1 sur Linux et un espace Twenty de test. Depuis la racine du projet, installer le service et ses dépendances de test.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
zeroshot --version
```

L'implémentation doit fournir une configuration de test pour les trois intégrations simulées et documenter les paramètres du workspace Twenty, du compte autorisé, de la connexion serveur, de la SQLite persistante, du volume d’archives et des deux délais configurables et du plafond de l’intervalle entre vérifications de réconciliation. Le délai de confirmation du démarrage est de cinq minutes par défaut et celui d’exécution de deux heures par défaut. Pour la recette avec Twenty, démarrer l'API et le worker avec la même configuration et le même stockage, dans deux terminaux. Configurer le projet Twenty avec le SDK validé pour cette instance, puis installer le module dans l'espace de test avec la CLI locale du projet.

Après l’installation, exécuter `.venv/bin/python -m enrich.company_workflow` avec les variables du workspace pour protéger les entreprises déjà attribuées à l’import. La [procédure de recette des rattachements](../002-correctifs-recette-sectorielle/quickstart.md#résultats-des-deux-reprises--sc-001) précise les droits requis.


```bash
python -m uvicorn enrich.api:create_app --factory
python -m enrich.worker
```

```bash
cd apps/twenty
npm ci
npx twenty dev
```

Utiliser les fournisseurs Apify simulés pour la recette et des données fictives pour les rapports de test. Le [contrat Twenty](contracts/twenty.md) et le [contrat de lancement](contracts/lancement.md) définissent les droits et les échanges à vérifier. Hors développement local, configurer l’URL d’admission en HTTPS dans la fonction Twenty et terminer TLS au proxy, qui transmet à FastAPI sur l’interface locale.

## Exécuter pytest

```bash
python -m pytest tests/unit -q
python -m pytest tests/integration -q
```

Pour chaque comportement Python, créer d'abord le test et constater l'échec attendu, puis implémenter le comportement et relancer la suite après refactorisation. La suite unitaire s'exécute sans réseau ni clés. Prévoir des fixtures SQLite et fichier temporaires, une horloge contrôlée et des clients simulés. La suite d'intégration exerce la chaîne complète avec des réponses déterministes.

| Couverture pytest | Résultat attendu |
|---|---|
| Admission et reprise | Même identifiant et mêmes critères donnent une campagne et une exécution. Un conflit de critères retourne `409` et préserve la campagne déjà admise, ses critères et son run. Un refus confirmé avant admission ne crée aucun travail. Simuler un appel qui n’atteint jamais le service, puis une réponse perdue après admission. Dans les deux cas, Twenty ouvre la fiche « Admission à confirmer » et la relance depuis cette fiche réutilise l’UUID et les critères. Vérifier une seule admission et un seul run par soumission. |
| File et délai | Deux campagnes s'exécutent dans l'ordre même si la première échoue. Après expiration du délai de confirmation du démarrage, le worker ne soumet plus pour cette campagne et vérifie par clé l’absence de run ou son arrêt avant de reprendre la file. Tester un démarrage tardif et une confirmation indisponible pendant plusieurs vérifications, y compris après redémarrage. Vérifier l’indication de réconciliation, le maintien des campagnes suivantes en attente et la reprise FIFO après confirmation. Le délai d’exécution part du démarrage effectif confirmé. Après expiration, seules les écritures déjà engagées peuvent être rapprochées avant clôture. Une réponse après clôture laisse le bilan intact. |
| Archive, filtrage et purge | Le JSON contient toutes les lignes reçues. E-mails absents, nuls ou blancs sont écartés sans substitution. Le nettoyage du run conserve l’archive et sa référence. La purge à 30 jours retire le fichier, préserve la date d’archivage et met à jour l’état de conservation. La fiche, les compteurs et les liens restent consultables. |
| Verdicts et qualité | Rapprochement par adresse à travers un ordre différent. Seul le verdict exact `ok` est importable. Verdict absent, ambigu, vide ou `catch_all` avec `subresult = "ok"` reste hors import. Un échec global bloque l'import. Zéro adresse court-circuite l'appel externe. |
| Import et rejeu | Deux personnes de la même entreprise partagent sa fiche. Avec deux lignes admissibles partageant une nouvelle adresse et une troisième correspondant à un contact préexistant, vérifier une création, un doublon de lot et un contact déjà présent. La fiche préexistante conserve ses valeurs et sa relation. Après résultat incertain, refus partiel et reprise, les créations confirmées restent uniques et leurs liens accessibles. Un jeton absent, révoqué ou rattaché à un ancien run ne permet aucune écriture, même après le démarrage de la campagne suivante. |
| Métriques | Sur 10 lignes reçues dont 8 vérifiées et 4 `ok` dont 3 avec LinkedIn, afficher 4/10 (40 %), 4/8 (50 %) et 3/4 (75 %). Comparer aussi chaque taux de couverture et les compteurs d'import. Une campagne vide donne des compteurs à zéro et des taux « Non calculable ». |

## Vérifier dans Twenty

1. Avec le compte habilité, ouvrir « Recherche par secteur » sur un historique vide. Au clavier, ouvrir le formulaire, vérifier les 100 contacts par défaut, tester un volume invalide et des revenus inversés, puis lancer une campagne nommée avec un secteur et une localisation. Vérifier l'ouverture de la fiche en moins de trois minutes lors du premier essai.
2. Faire un double clic sur le lancement, puis lancer une seconde campagne pendant le traitement. La première soumission crée une seule fiche et un seul run. La seconde affiche « En attente » et démarre automatiquement à la fin de la première.
3. Avec un fournisseur simulé, confirmer un import avec création, fiche préexistante et refus partiel. Réouvrir le module et comparer les liens, le bilan et l'étape d'échec des cas bloquants. Une session sans les droits requis ne peut ni ouvrir une fiche directement ni lancer une campagne.
4. Raccourcir séparément chacun des deux délais. Vérifier l’échec d’un démarrage non confirmé et la reprise FIFO après réconciliation de la soumission. Pour une expiration d’exécution, simuler une confirmation d’écriture engagée avant révocation, puis un appel de l’ancien run et une réponse après clôture. Vérifier l’échec final avec les seules écritures confirmées et le démarrage automatique de la suivante après arrêt du graphe et clôture du bilan.
5. Depuis la fonction serveur Twenty de l’espace de test hors développement local, lancer une campagne via l’URL HTTPS avec validation du certificat. Vérifier que l’admission n’est pas exposée en HTTP clair et qu’elle est atteinte via le proxy HTTPS. Contrôler la configuration sans enregistrer le secret de service.

## Recette de compatibilité du 11 décembre 2026

Le remote local enrich répond sur le port 3005. Le serveur et le worker utilisent l’image twentycrm/twenty:v2.26.0. Le verrou npm du projet épingle twenty-sdk 2.26.0. La clé de recette peut lire les métadonnées via GET /rest/metadata/objects et les collections people et companies. Person expose id, name, emails et linkedinLink. Company expose notamment id, name, domainName et linkedinLink.

Deux POST concurrents portant le même UUID fourni ont renvoyé un 201 et un 400 pour chacune des collections people, companies et campagneEntreprises (objet personnalisé de recette). Une relecture GET par cet UUID a renvoyé 200 et l’ID demandé dans chaque cas. Les trois fiches de sonde ont ensuite été supprimées via l’API. Pour retrouver une création dont le reçu manque, persister l’UUID avant le POST et contrôler l’identité métier après relecture. Pour la Campagne, les deux appelants utilisent l’UUID de soumission, puis relisent la même fiche et vérifient son attribution et ses critères. Le test de concurrence porte sur l’API Core avec la clé de recette.

La réponse 400 au doublon coexiste avec la création réussie du premier appel. Elle ne prouve donc pas l’échec de cet appel. Aucun reçu terminal de non-création pour une requête perdue n’a été établi.

Une application de sonde distincte a passé le contrôle de types, la compilation et la synchronisation sur enrich (cinq fichiers, six entrées de manifeste dont composant frontal, page autonome, widget et fonction). GET /s/phase1-probe sans authentification a renvoyé « Missing authentication token ». Avec la clé API, l’exécution a renvoyé 403. L’exécution via le CLI a également rencontré une erreur d’authentification GraphQL. Le contrôleur déployé vérifie l’espace du jeton et transmet userWorkspaceId lorsque le demandeur correspond à un membre. Pour terminer T002, exercer le composant et la fonction dans une session membre, vérifier les droits effectifs d’accès direct et de création et rejouer la concurrence depuis deux appels de cette fonction.

## Recette locale de la phase 3

Exécuter `python -m pytest tests/unit tests/integration -q`. Le test du lanceur utilise Zeroshot 17.6.1 et un workspace temporaire. Ses quatre scripts lisent les critères de test et échangent une référence de fichier de travail, une référence d’archive et des compteurs. La recette attend un seul run pour deux soumissions de la même clé. En service, placer le fichier de bindings `runtime.json` à côté du graphe désigné par `ENRICH_GRAPH_PATH`.

La file et les projections survivent au redémarrage du worker. Le service attribue une version croissante à chaque projection. L’écriture vers Twenty filtre par UUID et version afin qu’un ancien refus livré après admission ne remplace pas le nouvel état. Après expiration, une recherche Zeroshot vide reste indéterminée. Le worker conserve le créneau et la prochaine date de vérification en SQLite.

Le rôle Twenty « Recherche par secteur » est destiné au membre habilité. Vérifier les autorisations effectives des autres rôles de l’espace, notamment ceux qui donnent un accès global aux objets.

Sur Contexte Lab, le 11 décembre 2026, la fonction de sonde a d’abord renvoyé 403 depuis la page Twenty. Après activation de LOGIC_FUNCTION_TYPE=LOCAL dans la configuration persistante de l’instance et redémarrage du serveur et du worker, le même bouton a reçu une réponse de la fonction avec userWorkspaceId présent. Le champ workspaceId est absent de l’événement HTTP. Le serveur Twenty valide l’espace en amont de l’appel et émet pour l’exécution un jeton d’application lié à l’espace et au membre. Le composant frontal de cette instance ne fournit pas crypto.randomUUID(). L’UUID de soumission doit être préparé côté fonction puis conservé par le formulaire avant le premier appel de création.

Le formulaire installé dans Contexte Lab ouvre la fiche de campagne. La commande « Suivi » permet de relire le statut et de rejouer une admission indéterminée. Trois incidents ont été injectés sur le service de recette depuis le formulaire : requête interrompue avant admission, réponse retardée au-delà du délai après admission et réponse 503 du proxy après admission. Chaque fiche a affiché « Admission à confirmer » et proposé le rejeu. Un refus confirmé a affiché « Échec au lancement » immédiatement. Avant publication, la fiche rouverte indiquait « Admission à confirmer ». Après publication, elle indiquait l’échec à l’étape lancement, sans run. Dans un autre essai, le rejeu admis a conservé son état terminal après livraison du refus obsolète.

La concurrence depuis la fonction membre a été vérifiée. Le contrôle du second membre est consigné ci-dessous. Le temps de prise en main par un nouvel utilisateur reste à mesurer.

Après les trois rejeux, la relecture de Twenty a confirmé trois fiches terminées. SQLite contenait une admission par fiche, avec trois identifiants de run distincts. Le graphe de recette utilisait des données synthétiques. Pour raccorder un service durable, renseigner ENRICH_ADMISSION_URL et ENRICH_SERVICE_SECRET dans les variables de l’application Twenty.

T002 a été validée sur Contexte Lab avec une session membre isolée. Avec un rôle sans permission sur Campagne, la liste, la lecture directe d’une fiche existante et la création ont toutes reçu HTTP 400 et le code Twenty PERMISSION_DENIED. La clé habilitée a relu cette même fiche avec HTTP 200. Les accès temporaires et les fiches de contrôle ont été retirés. Le rôle standard Member possède des droits globaux de lecture et de modification dans cet espace.

### Recette de l’import (phase 4)

Lancer le worker avec le même environnement Python que le service FastAPI. Le lanceur configure les connexions locales de chaque script depuis cet environnement. Le nœud d’import appelle `ENRICH_INTERNAL_URL` (par défaut `http://127.0.0.1:8000`) et lit son jeton dans le fichier privé de la réservation. Après clôture, le worker retire les connexions du run et son répertoire de travail. Le registre du volume d’archives continue de résoudre l’UUID de campagne.

La recette dans Contexte Lab a vérifié les champs source JSON de Person et Company et le champ texte de l’identifiant LinkedIn d’entreprise. Deux créations synthétiques avec UUID fourni ont été relues par ID et par clé métier, puis supprimées. Une valeur de relation invalide envoyée dans la requête initiale a produit un refus de validation HTTP 400. Après perte de la réponse initiale, un GET vide garde l’écriture en réconciliation.

### Recette de l’historique et de la conservation (phase 5)

Dans « Recherche par secteur », sélectionner le nom d’une campagne pour ouvrir son bilan. La commande « Suivi » donne également accès au détail depuis la fiche Twenty. La date distingue les campagnes homonymes. La fiche présente les métriques confirmées, la couverture des champs, les verdicts, le bilan d’import et les contacts créés.

Le worker examine le registre des archives dès son démarrage, puis toutes les minutes. À 30 jours, il supprime le JSON brut et projette « Purgée » sur la fiche en conservant la date d’archivage. Les tests emploient une horloge contrôlée pour reproduire l’échéance et les interruptions entre la publication, la suppression et la projection.

Dans Contexte Lab, la recette par API a vérifié cinq campagnes synthétiques (en cours, terminée avec résultats, terminée vide, import partiel et en échec). Les fiches relues après purge conservaient leurs critères, leurs compteurs et les références des contacts confirmés. Les campagnes et le contact de recette ont ensuite été supprimés. Les tests des composants couvrent la réouverture, les taux de 40 %, 50 % et 75 %, le dénominateur nul, la navigation vers le contact et la sélection entre deux campagnes homonymes.

### Recette transversale du 11 décembre 2026 (phase 6)

Sur le remote local `enrich` de Contexte Lab, les suites `tests/unit/` et `tests/integration/` ont passé 72 tests. Vitest a passé 13 tests et TypeScript a terminé sans erreur. Zeroshot 17.6.1 a renvoyé `{"valid":true}` avec le graphe de livraison et son runtime. La composition vérifiée est collecte → normalisation → qualité → importation, avec quatre scripts, un essai par étape et les checkpoints du workspace désactivés.

| Périmètre | Résultat et portée |
|---|---|
| FR-001, FR-002 | Le SDK a compilé l’application et comparé le manifeste à l’installation. Le plan indique uniquement deux attributs de permission de suppression affichés de `null` à `null` sur un même objet. Dans Chromium isolé, les composants React de livraison ont été parcourus avec Tab, Maj+Tab, Entrée et Espace. Le contrôle a vérifié le focus visible, le volume initial de 100, le nom, le choix du Maroc et du secteur construction, le lancement, l’ouverture du détail et l’activation du contact confirmé. La navigation SDK et les réponses au formulaire étaient simulées pour ce test. |
| FR-003, FR-009 | Les suites couvrent admission, concurrence, rejeu, FIFO, deux échéances, arrêt et reprise. Une sonde HTTP depuis le conteneur Twenty vers FastAPI temporaire a reçu 401 avec un secret incorrect, 202 à la première admission et 200 au rejeu. Une admission a été enregistrée et sa projection « En attente » relue dans Twenty. La fiche temporaire a été supprimée. |
| FR-004 à FR-006, SC-002 | Les jeux synthétiques couvrent l’archive complète et sa purge à 30 jours, le filtrage de l’e-mail principal, les verdicts multiples ou absents et le lot vide. Seul le verdict exact `ok` atteint l’import. |
| FR-007, FR-008, SC-003 | Les tests avec Zeroshot local et CRM simulé vérifient la première ligne admissible, les contacts préexistants, le partage d’entreprise, le refus individuel, la réponse perdue et la réconciliation après redémarrage. |
| FR-009, FR-010, SC-004 | Les tests d’historique et de rendu vérifient les états, la réouverture, les taux 4/10, 4/8 et 3/4, les dénominateurs nuls et les liens confirmés après purge. |
| FR-011 | La clé de recette a pu lire la collection dans Twenty. Les permissions installées des deux rôles de l’application et le test de refus d’un compte ou espace étranger ont été contrôlés. Le test avec un second membre est décrit dans la recette T002 ci-dessus. |
| SC-001 | Le parcours clavier automatisé a pris 7 secondes avec les services simulés. L’utilisateur a confirmé ne pas avoir encore effectué son premier essai sans aide. La mesure utilisateur du seuil de trois minutes reste ouverte. |

Le secret de service est déclaré secret par l’application installée. Le contrôle des six fichiers des composants livrés, sources et sourcemaps comprises, a vérifié l’absence de la clé de recette Twenty et des variables serveur de connexion à Apify et au service. Sur la configuration trouvée au début de la recette, la fonction installée répondait HTTP 503 avec le code `unconfigured` à la préparation du lancement. La sonde HTTP ci-dessus utilisait une instance FastAPI et un secret temporaires. La cible est en développement local ; le trajet HTTPS avec terminaison TLS au proxy reste à exercer lors d’une installation hors développement local.

### Raccordement durable dans Contexte Lab (11 décembre 2026)

La fonction installée appelle désormais `http://172.19.0.1:18732/v1/campaigns` sur la passerelle du réseau Docker local de Twenty. Les variables de l’application et le fichier privé `.env` du service contiennent les identifiants nécessaires. FastAPI et le worker partagent le stockage `~/.local/share/enrich-v3`. Le gestionnaire systemd utilisateur démarre au boot avec la persistance de session activée (`Linger=yes`).

Depuis un terminal du compte naoufel, contrôler les services avec `systemctl --user status enrich-v3-api enrich-v3-worker`. Consulter leurs journaux avec `journalctl --user -u enrich-v3-api -u enrich-v3-worker`. Après modification du fichier privé de configuration, recharger les valeurs avec `systemctl --user restart enrich-v3-api enrich-v3-worker` lorsque la file est au repos. Si le réseau Docker change de passerelle, mettre à jour l’adresse d’écoute du service API, l’URL d’admission de la fonction et l’URL interne du worker.

La session membre a lancé une campagne synthétique depuis le formulaire Twenty. L’API permanente l’a admise. Après redémarrage des deux services, le rejeu a renvoyé HTTP 200 et le même UUID. Le worker a projeté « En attente » sur la fiche. La campagne de recette a ensuite été retirée pendant que le traitement de la file était suspendu. La lecture du compte Apify a renvoyé HTTP 200 ; aucun acteur Apify n’a été lancé pendant ce contrôle. Les deux services sont activés et en cours d’exécution. La mesure du premier essai utilisateur (SC-001) reste ouverte.
