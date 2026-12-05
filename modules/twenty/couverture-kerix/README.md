# Couverture Kerix

Le module cible le serveur de recette `twentycrm/twenty:v2.26.0`. Le SDK de développement `twenty-sdk@2.26.0` fournit le CLI `twenty` et dépend de `twenty-client-sdk@2.26.0`, la version embarquée par ce serveur. [Distribution officielle du SDK](https://registry.npmjs.org/twenty-sdk/2.26.0)

## Compiler et tester

Utiliser Node.js 24 à partir de 24.5 et Corepack. Depuis ce répertoire, exécuter les commandes suivantes. Corepack sélectionne Yarn 4.13.0 déclaré dans `package.json`.

```sh
corepack yarn install --immutable
corepack yarn build
corepack yarn test
```

La compilation contrôle les types et génère le manifeste Twenty dans `.twenty/output/manifest.json`. Les tests couvrent la déclaration de l’application, les commandes, le transport et le rendu de la collecte. Ces commandes s’exécutent sans compte Twenty.

## Raccorder la collecte

Préparer un fichier JSON côté service qui associe chaque identifiant de campagne à son workspace Twenty. Utiliser l’identifiant du workspace, avec une clé de campagne unique dans le journal SQLite partagé.

```json
{
  "kerix-ateliers-meknes": {
    "mode": "kerix",
    "workspace": "00000000-0000-4000-8000-000000000001"
  }
}
```

Depuis la racine du dépôt, démarrer l’adaptateur après avoir configuré `ENRICH_LECTEUR_KERIX_URL` et `APIFY_TOKEN` dans son environnement. Renseigner l’origine HTTPS du serveur Twenty qui reçoit les requêtes `/metadata`. Remplacer l’origine et les chemins de cet exemple par les valeurs de recette.

```sh
.venv/bin/python -B -m prospection.service_twenty /var/lib/enrich/journal.sqlite \
  /etc/enrich/campagnes-kerix.json --origine-twenty https://crm.example --port 8081
```

Configurer le proxy HTTPS pour transmettre `POST /kerix` et `OPTIONS /kerix` à `127.0.0.1:8081`, avec les en-têtes `Authorization` et `Origin`. Régler le délai du proxy selon la durée de collecte attendue. L’adaptateur accepte l’origine du serveur configuré et l’origine opaque `null` du composant Twenty. Les requêtes utilisent un jeton Bearer sans cookies. L’adaptateur demande à Twenty le workspace courant et l’appartenance de l’utilisateur, puis compare ce workspace à celui de la campagne avant d’ouvrir SQLite. Il ouvre une connexion par requête pour que la lecture puisse suivre un lancement en cours. [API Twenty](https://docs.twenty.com/developers/extend/api) · [Composants Twenty](https://docs.twenty.com/developers/extend/apps/layout/front-components)

Dans le workspace de recette, associer `URL_SERVICE_KERIX` à l’URL HTTPS complète de `/kerix`. La commande globale **Campagne Kerix** ouvre la vue. Saisir l’identifiant de la campagne configurée, sa rubrique, son brief et ses réglages, puis lancer la collecte. **Actualiser la collecte** recharge la progression, les paramètres et les lignes de la cible. **Relancer la collecte** réutilise les réglages enregistrés, y compris ceux des campagnes déjà présentes dans le journal. Changer de rubrique demande une nouvelle campagne.

Le lecteur de pages Kerix reçoit `rubrique` et `curseur` en paramètres de requête et renvoie `fiches` et `suivante` selon le contrat de collecte. La résolution SERP utilise `APIFY_TOKEN` et le rôle Codex Server App de T014. Les tests injectent les fournisseurs contrôlés dans l’application WSGI, avec un journal SQLite temporaire.

Si le journal contient une pagination antérieure à l’enregistrement du brief, la lecture affiche la rubrique et la progression ou la cible figée. La rubrique est verrouillée et l’opérateur peut compléter le brief et les réglages avant de lancer la suite. Une relance après un changement de version du rôle SERP réévalue les preuves conservées sans soumettre de nouveau la recherche correspondante.

Depuis la racine, avec Python et les dépendances de `prospection/requirements.txt`, rejouer la pagination, les domaines et la commande du service.

```sh
.venv/bin/python -B -m unittest prospection.tests.test_instantane_kerix prospection.tests.test_domaines_kerix prospection.tests.test_collecte_service_kerix -q
```
