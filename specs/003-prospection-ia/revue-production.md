# Prospection · Revue du 21 décembre 2026

**Décision recommandée** — poursuivre la recette en brouillons et différer les envois réels. L’écran de prospection déployé crée des brouillons sans destinataire. Son graphe ne comporte aucun Sender. La validation dans cet écran ne vaut que pour un brouillon.

## Ce que l’essai a établi

À 17 h 27, la campagne ELECTRICAL compte 20 contacts. Le journal recense 8 dépôts, 6 examens humains, 2 exclusions et 4 contacts encore en file. Le seuil quotidien de 8 est atteint. Le prochain créneau commence le 22 décembre à 8 h, heure de Casablanca, sous réserve de disponibilité des services. Le dossier Thunderbird contient un seul message lors du contrôle. Les sept dépôts antérieurs à la reprise ne sont plus visibles. La raison de leur absence est inconnue.

Sur les 9 contacts à traiter après la reprise, 5 ont été examinés. Les contrôles ont abouti à un brouillon sur 5, soit 20 %. L’échantillon ne permet pas de prévoir le taux futur.

| Entreprise | Search | Fetch | Issue observée |
| --- | ---: | ---: | --- |
| Marcont Structures | 0 | 0 | Profil LinkedIn inaccessible après trois tentatives |
| Groupelec | — | — | Adresse déjà contactée, arrêt avant les agents |
| Nabsmec | 2 | 2 | Employeur LinkedIn différent de la fiche |
| Imacab | 3 | 0 | Effectif insuffisamment étayé |
| Sohaper | 1 | 1 | Brouillon P1-B-B à 16 h 53, sans destinataire |

DeepEval a observé un appel direct de recherche ou de lecture dans 3 des 4 parcours individuels. Les appels de quota ont fourni de l’historique pour Marcont. Cette source peut être ancienne. Le score mesure l’usage d’outils, sans certifier la fraîcheur des sources ni la réussite de l’identification. Une seule variante déposée ne permet pas de juger la diversité du routage.

## Chemin de traitement

1. Twenty détermine les fiches accessibles et la campagne. Le serveur vérifie la sélection, les doublons dans le lot, la version du plan et les droits. L’opérateur choisit les jours, la plage, le plafond et l’intervalle.
2. Le minuteur vérifie le plan environ toutes les 20 secondes. Une seule fiche passe à la fois. Les cinq minutes minimales du plan actuel commencent après la fin du précédent dossier, refus inclus. Le plafond compte les dépôts du jour toutes campagnes confondues.
3. Le service vérifie la fiche et son empreinte, l’import, les oppositions et réservations, puis les antécédents dans les dossiers Envoyés. Une exclusion retire la fiche de la file. Une panne technique suspend le traitement.
4. ZeroShot lance le pilotage puis la prospection individuelle. Recherche TinyFish et identification LinkedIn travaillent en parallèle avec GPT-6.2 Sol low. Une identité contradictoire ou une taille indéterminée peuvent conduire à un examen sans rédaction.
5. GPT-6.3 Astra medium choisit une combinaison dans la sélection active. Les 35 variantes se répartissent entre formation (11), transformation digitale (12) et adoption collective (12). En mode Auto, la taille guide le choix. Un segment manuel impose un axe pour toute l’entreprise. Aucun quota de diversité ne s’applique.
6. Un script assemble la salutation, l’accroche, l’accompagnement et l’invitation. Les trois paragraphes et l’objet sont fixes. Le Reviewer Astra medium examine le texte. Un refus remet le décideur au travail sur une autre combinaison, dans la limite de trois essais.
7. Après acceptation, le service refait les contrôles externes, verrouille le dépôt, ajoute la signature et demande à Thunderbird de sauvegarder sans destinataire. Le nouveau contrôle compare les identifiants avant et après sauvegarde parmi les 200 derniers messages du dossier, avec objet, expéditeur, destinataire et copie. Une seule nouvelle correspondance est attendue. Le contrôle porte sur les en-têtes et ne garantit pas la conservation ultérieure du message.
8. Si le résultat reste incertain, vérifier le dossier et le journal avant toute reprise. Ne pas relancer le même dépôt à l’aveugle. Le verrou empêche un deuxième essai automatique. La réconciliation du verrou reste une opération technique.

## Décider dans Twenty

Dans **Prospection → À vérifier → Examiner**, vérifier d’abord le motif et l’entreprise.

| Situation | Action | Effet |
| --- | --- | --- |
| Identité ou recherche à vérifier | Corriger la fiche si nécessaire puis choisir **Reprogrammer les contrôles** | Retour en fin de file pour un parcours complet |
| Taille non étayée | Relancer la recherche ou, à l’arrêt, choisir un segment pour l’entreprise, enregistrer le plan et recocher la fiche redevenue disponible | Permet de reprendre sans inventer un effectif |
| Versions rejetées après les trois essais | Déplier la version, lire le motif, choisir **Approuver la version** puis confirmer le nom | Texte choisi conservé sans réécriture, soumis aux contrôles avant dépôt |
| Erreur de forme, texte périmé ou ancien refus sans versions complètes | Reprogrammer les contrôles | Reprise complète. Les versions précédentes sont remplacées |
| Opposition, adresse déjà contactée ou dépôt incertain | Aucun contournement par la revue | Traiter la cause en dehors de la file de rédaction |

Une confirmation place le contact en fin de file. Un plan arrêté reste arrêté. Si une fiche est en cours de traitement, attendre sa fin. Si le plan a changé, actualiser avant de décider. Une version approuvée doit toujours correspondre à la fiche, à la sélection de textes active et à l’axe imposé. Les anciens refus ne permettent pas de reconstituer un texte absent.

## Conditions proposées avant envoi réel

- **Recette du nouveau contrôle** — observer un prochain dépôt autonome, rapprocher son objet, sa salutation, sa signature et son horodatage dans Thunderbird. Vérifier l’absence de doublon après actualisation.
- **Recette humaine** — sur des données de test, faire reprogrammer une fiche corrigée et approuver une version éditoriale refusée. Vérifier le texte exact et la trace de chaque décision. Tester aussi le retrait d’une variante et le changement de la fiche.
- **Qualité des sources** — réserver les outils de quota au budget. Demander des sources consultées pendant le parcours ou une réponse vide lorsque les données manquent. Conserver la liberté de recherche et le contrôle DeepEval hors du chemin bloquant. Cette évolution des consignes reste proposée.
- **Circuit réel** — définir comment la sélection à trois paragraphes est reliée au journal d’envoi. Le circuit existant exige une référence de validation associée à la cible, au message, au profil et à la révision. Un brouillon approuvé ne fournit pas cette référence.
- **Pilote contrôlé** — avant tout prospect réel, valider sur destinataires internes autorisés le destinataire, l’expéditeur, les oppositions, les limites, la preuve de prise en charge, le rapprochement après panne et l’arrêt d’urgence. Obtenir une décision explicite pour l’envoi réel.

## Où vérifier

- État du plan et dépôts dans `~/.local/share/enrich-v3/queue.sqlite`, table `campagnes_brouillons`. La table `decisions_brouillons` est créée à la première confirmation humaine. Elle conserve le compte, le contact, la date UTC, le motif initial et, le cas échéant, la combinaison et l’empreinte de l’objet et du corps.
- Sélection dans `~/.local/share/enrich-v3/selection-active.json`. Rapports DeepEval dans `~/.local/share/enrich-v3/tool-correctness/rapports/`. Traces ZeroShot dans `~/.local/state/zeroshot/runs/`. Ces répertoires contiennent des données à accès restreint.
- Les tests automatisés couvrent les commandes, la cadence, les droits, les refus, la péremption et la perte de confirmation. L’ouverture du panneau de revue a été contrôlée dans Twenty. Aucune décision n’a été prise sur une fiche réelle pendant la revue.
