# Modèle de données · Recherche par secteur

## Campagne

Objet personnalisé Twenty, identifié par un UUID stable proposé lors de la soumission. L'objet est visible dans l'historique du compte autorisé. Il contient le nom issu de `file_name`, les critères effectifs, les horodatages de création, de démarrage et de fin, l'état, l'identifiant Zeroshot, l'étape en échec, les compteurs et les liens vers les personnes créées. `Campagne.date d’archivage` et `Campagne.état de conservation` référencent l’archive. Avant publication, la date est absente et l’état indique qu’aucune archive n’a été publiée. À publication, la date est renseignée et l’état devient « Conservée ». Après purge, la date est préservée et l’état devient « Purgée ». Le chemin reste côté serveur.

La file SQLite persistante porte l'état d'exécution de référence et le projette dans Twenty. Elle conserve une demande par couple espace de travail et campagne, une empreinte canonique des critères, l'ordre d'acceptation, la clé de soumission Zeroshot, le dernier instantané confirmé et les mises à jour Twenty restant à publier. `Campagne.échéance de démarrage` est fixée dès la réservation, avant la soumission, et reprise à l’identique après redémarrage. `Campagne.échéance` est calculée à partir du démarrage effectif confirmé. `Campagne.empreinte du jeton d’import` est propre à la réservation et `Campagne.autorisation d’import` n’est active qu’après confirmation du run. L’expiration, puis la clôture de l’exécution, la rendent inutilisable. La reprise republie les instantanés de façon idempotente et réconcilie les soumissions dont la réponse a été perdue.

| État visible | Entrée dans l'état |
|---|---|
| Admission à confirmer | Fiche Twenty créée avec UUID et critères effectifs conservés. L’admission reste indéterminée et la même soumission peut être rejouée depuis la fiche. |
| En attente | Admission durable par le service et attribution d’un rang FIFO. La fiche indique si le créneau est retenu par une réconciliation. |
| En cours | Démarrage confirmé du graphe. Le service enregistre l'ID et calcule l'échéance à partir de ce démarrage. |
| Terminée | Import achevé sans refus, y compris avec zéro ligne importable. |
| Terminée avec erreurs d'import | Import achevé avec des refus individuels connus. |
| En échec | Refus de lancement, erreur bloquante d'une étape, interruption ou dépassement du délai. Les dernières écritures confirmées sont conservées. |

Quand le service confirme un refus avant admission, la fiche ouverte affiche immédiatement « Échec au lancement ». Si l’utilisateur rouvre la fiche avant la publication de ce refus et que le dernier état enregistré dans Twenty est « Admission à confirmer », la fiche affiche cet état et permet de rejouer la demande avec le même UUID et les mêmes critères. Dès que le service publie le refus, Twenty enregistre « En échec » avec l’étape « lancement » et affiche « Échec au lancement », y compris après réouverture. Si le service admet entre-temps un rejeu, l’état de cette admission prévaut sur le refus antérieur, même si celui-ci est livré en dernier.

Le service réserve une seule place d’exécution avant la soumission du graphe. Une expiration révoque l’autorisation d’écrire et fixe l’état d’échec. Pendant la réconciliation, la fiche affiche « En échec — réconciliation en cours ». La réservation persistante conserve `Campagne.motif de réconciliation` et `Campagne.prochaine vérification`, un horodatage repris après redémarrage. Le motif d’attente affiché sur les campagnes en attente est dérivé de cette réservation. Jusqu’à la clôture de la réconciliation, les compteurs et les liens peuvent intégrer les seules écritures engagées avant révocation. `Campagne.date de clôture du bilan` reste absente pendant la réconciliation et est renseignée lorsque le service fige le bilan. Après clôture, l’état, les compteurs et les liens sont définitifs. L’état de conservation de l’archive suit son propre cycle.

## Archive brute et lignes de recherche

- **Archive** — Un document JSON contenant toutes les lignes du dataset Apify dans leur ordre de réception, avec leurs valeurs, avant transformation. Le chemin est `campagne payloads/<uuid>/<nom-assaini>.json`. `Archive.archive_id` reprend l’UUID de campagne. Cette référence est résolue dans le registre persistant, hors des artefacts temporaires. Le service fixe l'expiration à 30 jours après publication atomique et purge à échéance, y compris après un échec et après un redémarrage. Les compteurs et liens sont indépendants de ce fichier.
- **Ligne de recherche** — Identifiée par son rang source dans la SQLite temporaire de l'exécution. Elle conserve la ligne d'origine et, après validation, l'adresse principale normalisée pour rapprochement. Le champ `email` est l’adresse principale source. Le jeu de travail exclut à l’étape 2 les lignes dont ce champ est absent, nul ou blanc. Le filtrage préserve le document d'archive.
- **Verdict** — Rattaché par adresse principale normalisée, indépendamment de l'ordre du dataset de vérification. Conserve `quality`, `result`, `resultcode`, `subresult`, `free`, `role`, `didyoumean` et `error` avant le filtrage d'import. Pour une même adresse principale normalisée, conserver les huit champs de chaque réponse reçue avant filtrage. Appliquer FR-006 une fois par adresse et compter le verdict obtenu une fois par ligne source, avant dédoublonnage CRM. Le jeu importable contient les seules lignes avec `result = "ok"`.
- **Écriture d'import** — Journal durable par campagne et clé de contact ou d'entreprise, avec état de l'opération et ID CRM confirmé. Distingue doublon de lot, fiche préexistante, création confirmée, refus et résultat incertain. Une tentative incertaine est rapprochée du CRM avant toute relance de la création.

## Personne et entreprise

Chaque personne importée a un e-mail principal normalisé, un identifiant Twenty et éventuellement une relation vers une entreprise. L'import cherche d'abord les personnes existantes. Les champs facultatifs absents restent vides. L'entreprise est recherchée par domaine normalisé puis par identifiant LinkedIn d'entreprise. Sans identifiant exploitable, la personne est créée sans entreprise. Les champs et la relation sont détaillés dans le [contrat Twenty](contracts/twenty.md).

## Compteurs persistants

Pour la couverture, un champ renseigné est une valeur présente, non nulle et, pour une chaîne, non blanche. Utiliser les valeurs reçues avant tout filtre. Compter les résultats de qualité par ligne et les créations par fiche CRM confirmée.

| Indicateur | Numérateur | Dénominateur |
|---|---|---|
| Bons contacts | Lignes avec verdict `ok` | Toutes les lignes reçues |
| Validation des e-mails | Lignes avec verdict `ok` | Lignes soumises à vérification |
| Bons contacts avec LinkedIn | Lignes `ok` avec LinkedIn renseigné | Lignes `ok` |
| Couverture par champ | Lignes avec champ renseigné pour `email`, `linkedin`, `job_title` ou `company_domain` | Toutes les lignes reçues |
| Créations avec LinkedIn | Personnes créées avec LinkedIn | Personnes créées |

La fiche affiche numérateur et dénominateur avec chaque taux. Si le dénominateur est nul, le taux affiche « Non calculable ». Les volumes comprennent les e-mails absents, les six catégories de verdict (`ok`, `catch_all`, `unknown`, `invalid`, autres, non vérifiés), les doublons de lot, les contacts préexistants, les refus d'import et les créations de personnes et d'entreprises.
