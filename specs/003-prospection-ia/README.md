# Prospection en mode brouillon

Dans Twenty, choisissez une campagne et cochez les contacts. En mode Auto, la taille affichée est indicative. La décision tient compte de la fonction et des faits recueillis. Un choix manuel impose l’axe à tous les contacts de la même entreprise. Le choix du modèle reste individuel.

| Taille indicative | Axe | Modèles |
| --- | --- | --- |
| 1 à 49 personnes | Formation à l’usage expert de l’IA et feuille de route | P1 à P5 |
| 50 à 249 | Maturité et transformation digitale | M1 à M5 |
| 250 et plus | Shadow IA et adoption collective | G1 à G5 |

Sans effectif exploitable ni choix manuel, la [recherche d’effectif](brouillons/effectif.md) complète la recherche habituelle. Une taille encore indéterminée nécessite une vérification. La répartition des modèles n’est soumise à aucun quota de diversité.

## Comparer et activer les mails figés

Ouvrir le [comparateur local](http://127.0.0.1:18747/). Pour le redémarrer depuis la racine du dépôt, utiliser `.venv/bin/python -m enrich.prospection.comparateur_sectoriel`. Le service écoute uniquement sur la machine locale.

1. Choisir le secteur, l’axe et le modèle. Les trois colonnes présentent le même objet, la même accroche, la même offre et la même invitation. Seul le deuxième paragraphe varie.
2. Choisir les versions complètes à conserver. Les choix provisoires restent dans le navigateur. Prévoir plusieurs choix par secteur et par axe pour permettre une seconde proposition. Le secteur transversal offre des variantes de repli.
3. Ouvrir **Ma sélection**, relire les choix et cliquer sur **Activer la sélection**. Cette action remplace la liste active lorsque la campagne est arrêtée. Elle ne lance aucun parcours.

L’activation écrit les identifiants et l’empreinte du catalogue dans `selection-active.json` du répertoire de données Enrich. Une modification des textes impose une nouvelle validation. Sans fichier actif, le parcours initial reste en place. Une sélection active sans combinaison adaptée donne lieu à un examen humain.

Le [décideur](brouillons/decision_fixe.md) choisit parmi les combinaisons autorisées. Chaque identifiant associe un secteur, un [modèle](selection/modeles.txt) et une variante de [paragraphe sectoriel](selection/secteurs.txt). Les secteurs correspondent à trois groupes de trois lignes par bloc, dans l’ordre formation, transformation et Shadow IA. Le Writer assemble les textes à l’identique et personnalise la salutation selon les données vérifiées. Cette étape utilise un script, sans appel à un modèle. Humanizer intervient lors de la préparation des textes uniquement. Après un refus du [Reviewer](brouillons/reviewer_fixe.md), le décideur reçoit le motif et choisit une autre combinaison. Les choix déjà refusés sont exclus pour ce contact. Trois essais maximum.

## Parcours initial avant activation

Les cinq agents reçoivent les [règles communes](brouillons/commun.md), leur consigne et un schéma de réponse. Les deux premières lectures se font en parallèle.

| Agent | Modèle et effort | Travail |
| --- | --- | --- |
| [Recherche](brouillons/recherche.md) | GPT‑6.2 Sol low | Jusqu’à trois faits avec source et date via TinyFish. Le secteur déclaré peut servir de repli. |
| [Identification](brouillons/identification.md) | GPT‑6.2 Sol low | Vérification LinkedIn de l’identité, de la fonction et de la civilité. |
| [Décision](brouillons/decision.md) | GPT‑6.3 Astra medium | Choix de l’axe puis d’un [modèle](brouillons/patterns/) à partir des indications courtes. Choix indépendant d’une des cinq lignes directrices de cet axe, formulation d’une intention sectorielle et justification. |
| [Writer](brouillons/writer.md) | GPT‑6.2 Sol medium | Un objet de 3 à 8 mots et un paragraphe de 15 à 22 mots à partir de l’axe, du code modèle, du secteur, de la ligne directrice, de l’intention et des blocs du modèle choisi. Les faits bruts restent chez le décideur. [Humanizer adapté](brouillons/skills/humanizer/SKILL.md) intervient ici. |
| [Reviewer](brouillons/reviewer.md) | GPT‑6.3 Astra medium | Lecture du message assemblé, contrôle du fil conducteur, de l’objet et de la portée générale du paragraphe 2. Toute allusion à un fait spécifique de l’entreprise dans ce paragraphe ou dans l’objet est refusée. Deux corrections possibles avant examen humain. |

L’assemblage reprend tels quels les paragraphes 1, 3 et 4. La salutation utilise la civilité uniquement si elle figure avec le nom complet dans la source. À défaut, le nom complet suffit. Si le nom est incomplet, la formule devient « Bonjour, ». La signature est ajoutée séparément.

Le graphe individuel se termine après validation. Le service de dépôt applique les horaires et l’intervalle de la campagne. Il prépare les brouillons sans envoi. Dans Twenty, dépliez le code du modèle après traitement pour consulter la justification. Les anciens dépôts sans décision enregistrée conservent leur affichage antérieur.

## Lire le résultat dans ZeroShot

Un parcours terminé avec succès peut prendre deux directions. La sortie `brouillon_valide` autorise le retour au pilotage pour dépôt. Les sorties `examen_humain_collecte`, `examen_humain_decision` et `examen_humain_redaction` écartent le contact sans dépôt. Le motif reste disponible dans Twenty. Le prochain contact suit l’intervalle prévu.

Après une page LinkedIn en erreur, vide ou hors délai, le connecteur réessaie après 30 puis 60 secondes. Après trois essais infructueux, la fiche passe en examen humain sans bloquer la suivante. Le délai de campagne reste applicable.

Une panne, une dépendance indisponible ou une réponse invalide reste une erreur technique. La campagne se met alors en pause pour vérification.

## Maintenance

Chaque fichier de modèle contient cinq blocs séparés par une ligne vide, dans l’ordre suivant.

1. Indication pour la décision
2. Objet suggéré
3. Accroche
4. Offre
5. Invitation

Les [ressources](../../src/enrich/prospection/ressources_brouillons.py) sont lues dans Git au commit courant au moment de construire le [graphe de brouillons](../../src/enrich/prospection/graphes_brouillons.py). Une modification locale des consignes doit donc être commitée avant vérification. Les graphes de base sont adaptés à l’exécution.

Pour vérifier hors campagne, exécuter `python -m pytest -q tests/unit/prospection tests/integration/prospection` dans l’environnement du projet. Dans `apps/twenty`, exécuter `npm test` et `node_modules/.bin/tsc --noEmit`.

[Documentation historique](../../archives/2026-12-21/) · Point de restauration avant migration `7bbea12`.
