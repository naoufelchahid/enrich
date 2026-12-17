# Focus des contrôles distants dans Twenty 2.26.0

Le correctif concerne `twenty-front-component-renderer`. Un appel à `focus()` sur une référence de titre h1, de bouton, de champ, de liste ou de zone de texte transmet une demande avec la mise à jour de cet élément. Le moteur consomme la demande après le montage du contrôle. Il utilise sa référence DOM locale et vérifie que le contrôle est connecté et actif.

Le bouton de campagne portant l’attribut `data-twenty-panel-origin` et un identifiant stable récupère le focus à la fin de la fermeture du panneau natif.

## Construire le frontend

Appliquer [le correctif](twenty-2.26.0-control-focus.patch) dans un checkout du dépôt `twentyhq/twenty` au commit `b4102946f40b5545cdc371fa7e1a04172d6da5bd`, révision publiée pour le SDK 2.26.0. Les commandes suivantes se lancent depuis le dépôt Enrich, avec `TWENTY_SRC` défini sur le checkout Twenty.

```sh
git -C "$TWENTY_SRC" apply --check "$PWD/apps/twenty/patches/twenty-2.26.0-control-focus.patch"
git -C "$TWENTY_SRC" apply "$PWD/apps/twenty/patches/twenty-2.26.0-control-focus.patch"
docker build --target twenty-front-build -t twenty-front:2.26.0-control-focus \
  -f "$TWENTY_SRC/packages/twenty-docker/twenty/Dockerfile" "$TWENTY_SRC"
```

Le frontend compilé se trouve dans `/app/packages/twenty-front/build/`. Pour une image serveur dérivée de `twentycrm/twenty:v2.26.0`, copier le contenu de ce dossier dans `/app/packages/twenty-server/dist/front/`.

## Rejouer la recette clavier

Depuis `apps/twenty`, lancer `npm ci`. Renseigner `TWENTY_TEST_FORM_URL` avec l’URL de la page « Recherche par secteur » d’un espace de recette et `TWENTY_TEST_STORAGE_STATE` avec le chemin privé d’un état de session Playwright authentifié sur cette instance. `CHROMIUM_EXECUTABLE_PATH` peut désigner un Chromium installé.

```sh
node tests/browser/campaign-focus.mjs
```

Le test effectue les parcours à 360 et 960 px de largeur de formulaire. Il vérifie le focus de recherche, les flèches, Maj+Tab, Échap, la fermeture explicite, les retraits et les erreurs de volume et de revenu. Il contrôle la conservation des villes et compte les requêtes de lancement pendant les soumissions invalides.
