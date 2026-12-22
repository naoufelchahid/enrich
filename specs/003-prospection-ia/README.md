# Prospection en mode brouillon

[Revue de production et mode opératoire de validation humaine](revue-production.md)

Dans Twenty, choisissez une campagne et cochez les contacts. En mode Auto, la taille affichée est indicative. La décision tient compte de la fonction et des faits recueillis. Un choix manuel impose l’axe à tous les contacts de la même entreprise. Le choix du modèle reste individuel.

| Taille indicative | Axe | Modèles |
| --- | --- | --- |
| 1 à 49 personnes | Formation et mise en pratique de l’IA | P1 à P4 |
| 50 à 249 | Maturité et transformation digitale | M1 à M5 |
| 250 et plus | Shadow IA et adoption collective | G1 à G5 |

Sans effectif exploitable ni choix manuel, la [recherche d’effectif](brouillons/effectif.md) complète la recherche habituelle. Si la taille reste indéterminée, le décideur reçoit une taille nulle et choisit la variante selon la fonction, le secteur et les faits disponibles. La répartition des modèles n’est soumise à aucun quota de diversité.

## Comparer et activer les mails figés

Ouvrir le [comparateur local](http://127.0.0.1:18747/). Pour le redémarrer depuis la racine du dépôt, utiliser `.venv/bin/python -m enrich.prospection.comparateur_sectoriel`. Le service écoute uniquement sur la machine locale.

1. Choisir l’axe et le modèle. **Comparer les accroches** présente trois ouvertures pour une même offre. **Comparer les offres** fait varier le deuxième paragraphe pour une même accroche. Les boutons A, B et C changent le paragraphe commun.
2. Choisir les mails complets à conserver. Les choix provisoires restent dans le navigateur. Les anciens choix sectoriels servent uniquement de repères. Prévoir plusieurs choix par axe pour permettre une nouvelle proposition.
3. Dans **Ma sélection**, relire puis **Activer la sélection**. La campagne doit être arrêtée. Cette action ne lance aucun traitement.

Les 14 modèles offrent chacun neuf combinaisons. Le code `P1-B-C` désigne le modèle P1, l’accroche B et l’offre C. L’objet et l’invitation restent propres au modèle. La sélection active est enregistrée dans `selection-active.json` dans le répertoire de données Enrich. Une modification des textes nécessite une nouvelle validation. Sans sélection valide, le traitement est suspendu avant les appels aux agents. Un axe imposé sans combinaison disponible conduit à un examen humain.

## Parcours d’un contact

Les lectures se font en parallèle. Les agents reçoivent les [règles communes](brouillons/commun.md) et les consignes de leur rôle.

| Étape | Exécution | Travail |
| --- | --- | --- |
| [Recherche](brouillons/recherche.md) | GPT‑6.2 Sol low | Recherche de faits et vérification de l’effectif si nécessaire. |
| [Identification](brouillons/identification.md) | GPT‑6.2 Sol low | Vérification LinkedIn du contact, de la fonction et de la civilité. |
| [Décision](brouillons/decision.md) | GPT‑6.3 Astra medium | Choix parmi les combinaisons activées. Le secteur et les faits orientent uniquement la sélection. |
| [Writer](../../src/enrich/prospection/graphes_brouillons.py) | Script | Salutation puis exactement trois paragraphes figés, dans l’ordre accroche, accompagnement et invitation. |
| [Reviewer](brouillons/reviewer.md) | GPT‑6.3 Astra medium | Vérification du fil conducteur. Un refus renvoie au décideur en excluant les versions refusées, jusqu’à trois essais. |

La civilité exige une preuve avec le nom complet. Sans preuve, le nom complet suffit. Sans nom complet, la salutation devient « Bonjour, ». La signature est ajoutée séparément au dépôt. Les anciens brouillons restent inchangés.

## Lire le résultat dans ZeroShot

Un parcours terminé avec succès peut prendre deux directions. La sortie `brouillon_valide` autorise le retour au pilotage pour dépôt. Les sorties `examen_humain_collecte`, `examen_humain_decision` et `examen_humain_redaction` écartent le contact sans dépôt. Le motif reste disponible dans Twenty. Le prochain contact suit l’intervalle prévu.

Après une page LinkedIn en erreur, vide ou hors délai, le connecteur réessaie après 30 puis 60 secondes. Après trois essais infructueux, la fiche passe en examen humain sans bloquer la suivante. Le délai de campagne reste applicable.

Une panne, une dépendance indisponible ou une réponse invalide reste une erreur technique. La campagne se met alors en pause pour vérification.

## Maintenance

Les [modèles](selection/modeles.txt) sont séparés par une ligne vide. Chaque bloc comprend un en-tête (code, titre et repères courts pour le décideur), un objet, trois accroches, trois offres et une invitation. Les textes retirés sont [archivés](../../archives/2026-12-21/avant-trois-paragraphes/).

Les [ressources](../../src/enrich/prospection/ressources_brouillons.py) sont lues dans Git au commit courant au moment de construire le [graphe de brouillons](../../src/enrich/prospection/graphes_brouillons.py). Une modification locale des consignes doit donc être commitée avant vérification. Les graphes de base sont adaptés à l’exécution.

Pour vérifier hors campagne, exécuter `python -m pytest -q tests/unit/prospection tests/integration/prospection` dans l’environnement du projet. Dans `apps/twenty`, exécuter `npm test` et `node_modules/.bin/tsc --noEmit`.

[Documentation historique](../../archives/2026-12-21/) · Point de restauration avant migration `7bbea12`.
