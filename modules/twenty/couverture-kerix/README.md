# Couverture Kerix

Le module cible le serveur de recette `twentycrm/twenty:v2.26.0`. Le SDK de développement `twenty-sdk@2.26.0` fournit le CLI `twenty` et dépend de `twenty-client-sdk@2.26.0`, la version embarquée par ce serveur. [Distribution officielle du SDK](https://registry.npmjs.org/twenty-sdk/2.26.0)

## Compiler et tester

Utiliser Node.js 24 à partir de 24.5 et Corepack. Depuis ce répertoire, exécuter les commandes suivantes. Corepack sélectionne Yarn 4.13.0 déclaré dans `package.json`.

```sh
corepack yarn install --immutable
corepack yarn build
corepack yarn test
```

La compilation contrôle les types et génère le manifeste Twenty dans `.twenty/output/manifest.json`. Le test vérifie la déclaration de l’application et son identifiant stable. Ces commandes s’exécutent sans compte Twenty.
