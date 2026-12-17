# Modèle de données du correctif

| Entité | Identité et données | Invariants |
|---|---|---|
| Campagne et lot qualifié | Workspace, UUID campagne, rang de file existant, critères soumis, date de démarrage initial, référence au jeu qualifié, compteurs et état projeté | Une campagne conserve son rang et sa date de démarrage effective pendant les reprises. Le rang de ligne dans `leads.sqlite` ordonne le lot. La première occurrence de chaque adresse normalisée admissible porte le résultat. |
| Tentative de reprise | Campagne, numéro de génération, clé de soumission stable pour cette génération, identifiant de run, jeton révocable, échéance, nombre de vérifications et prochaine vérification | Réserver une seule tentative active par transaction. Après perte de réponse du lanceur, retrouver le run par sa clé. Refuser les écritures d’une génération périmée. |
| Écriture CRM | Rang de campagne et clé d’opération existante, type d’objet, identité métier, rang source, UUID réservé, corps initial, UUID effectivement lié, issue et motif | Une intention précède chaque POST. Distinguer création attribuée à la campagne, préexistant, refus et incertitude. Les compteurs et les liens résultent du journal soldé. |
| Personne et entreprise | Personne identifiée par e-mail normalisé, entreprise par domaine ou UID LinkedIn. Relation native, champs source, champs métier et relation vers la campagne de création | Préserver les valeurs et le rattachement d’une fiche préexistante. L’origine prouvée reste stable si une autre campagne retrouve la même fiche. |
| Suivi d’envoi | Identifiant de personne, référence et horodatage de l’essai, résultat, dernier succès, désinscription | Dédupliquer les événements et les ordonner par date effective. Le dernier essai pilote le statut, le dernier succès pilote la date. |
| Sélection de formulaire | Champ, sens, valeurs ordonnées et texte de recherche local | Sérialiser seulement les valeurs retenues avec les clés du catalogue actuel. Recherche, ouverture et expansion des étiquettes sont locales au champ. |

## Transitions et compatibilité

Chaque passage entre importation et vérification dans un run actif conserve la génération, le jeton et le lot qualifié. Un cycle qui laisse la même opération incertaine incrémente une seule fois le nombre de vérifications et persiste la prochaine échéance. La résolution termine cet épisode. Une nouvelle opération incertaine ou une reprise explicite acceptée après suspension ouvre un épisode à zéro. Un redémarrage conserve le budget de l’épisode en cours.

Après perte du run, confirmer son arrêt, révoquer son jeton puis réserver atomiquement une nouvelle génération pour entrer à la vérification dans le même graphe. Un redémarrage du worker retrouve d’abord le run actif par sa clé. Au troisième cycle infructueux, suspendre avec motif, opération et reste à traiter. Libérer le créneau après arrêt sûr et conserver le lot. Une commande explicite rejoint la file partagée. Clôturer quand chaque adresse admissible a une issue connue, avec résultat partiel en présence de refus. Publier chaque transition par la projection existante.

Pour les journaux antérieurs, conserver issues et identifiants. Reconstituer le corps manquant depuis la première ligne qualifiée correspondante et les relations confirmées. Si la preuve, les verdicts ou les données nécessaires manquent, exposer le motif et le périmètre récupérable. Un compteur historique indisponible reste indéterminé. Réserver le nettoyage terminal aux campagnes closes. Maintenir séparément la politique d’expiration de l’archive brute.
