# Phase 3 · Pilotage de la prospection · 16 décembre 2026

## Vérification du MVP

La recette de file dans `tests/integration/prospection/test_journee.py` utilise 100 fiches sélectionnées dans un même lot. Les 20 dernières reprennent les clés des 20 premières. Les contrôles ont produit 80 prises en charge autorisées, 20 blocages pour doublon et 100 reports confirmés. Les 80 retours injectés comprennent un refus qui consomme une place. Sur un plafond de 100, le solde relu après redémarrage est de 20. Le test bloque volontairement le premier report et vérifie que la file reste arrêtée.

Les essais indépendants couvrent deux réveils concurrents, une sélection périmée, le retrait avant engagement et après engagement, une désinscription pendant l’attente, la pagination, le changement de jour, le plafond nul, une preuve absente ou discordante, les exclusions et les domaines. Une place en cours de confirmation ne se décompte qu’une fois. Une écriture directe dans la fiche ne crée aucune génération dans le journal.

## Passage Zeroshot isolé

Le [relevé de simulation](pilotage-simulation.json) correspond à une fiche distincte. Le graphe de pilotage lit le journal et le plan, choisit, réserve puis confirme la prise en charge. Le graphe individuel prépare un message, puis le fournisseur simulé confirme une unique soumission. Le pilotage relit le journal, synchronise, confirme et libère le parcours. La sélection conserve sa date et sa génération. L’acceptation ne prouve aucune livraison.

Le lanceur de recette enchaîne les trois passages dans Bubblewrap. Les réponses des rôles sont prédéfinies. La recette du lot injecte ses retours directement et ne mesure pas les agents sur 100 fiches. T078 et T079 restent à valider séparément.

## Choix de fonctionnement

- Les jours ISO vont de 1 pour lundi à 7 pour dimanche. Chaque plage est locale, avec début inclus et fin exclue. Un plan incomplet ou un plafond nul désactive la file.
- Les anciennes fiches sans statut correspondent à « Non sélectionné ». La version de sélection est indépendante du dernier essai sectoriel. La commande globale affiche 50 personnes à la fois. Les compteurs de personnes sont limités aux fiches autorisées de cette page. Le solde du plan est global.
- Le plan versionné est conservé dans le journal et copié dans Twenty par la fonction serveur. Les choix et retraits sont journalisés avant la projection conditionnelle. Une réponse perdue se vérifie par relecture de l’opération.
- Les contrôles CRM et Thunderbird utilisent des doubles. Aucune activation sur une instance réelle, migration de données, écriture externe ou transmission de message. L’intégration réelle exige de vérifier les droits, l’application atomique des filtres de mutation et l’absence de contournement des retraits.

## Reproduction

Depuis la racine, choisir un dossier de traces inexistant.

```bash
.venv/bin/python -m pytest -q tests/unit/prospection tests/integration/prospection specs/003-prospection-ia/evaluation/test_score.py tests/unit/test_worker.py tests/unit/test_queue.py tests/unit/test_verify.py
bash evaluation/prospection/run.sh --collecte /tmp/recette-pilotage
.venv/bin/python -m evaluation.prospection.preuve_pilotage /tmp/recette-pilotage
cd apps/twenty
npm test -- --maxWorkers=2
npm run build
```
