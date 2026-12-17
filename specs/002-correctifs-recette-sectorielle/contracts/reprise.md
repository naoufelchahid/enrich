# Admission et reprise de l’import

Le lancement conserve `POST /v1/campaigns`, son UUID, ses critères et ses réponses de 001. Une admission incertaine rejoue la même demande. Un refus définitif affiche son motif et l’étape concernée.

**Commande proposée.** La fonction logique Twenty relaie `POST /v1/campaigns/{campaign_id}/resume-import` avec le workspace et la génération de suspension affichée. Vérifier côté serveur le secret du service, le compte autorisé, le workspace et l’existence de la campagne comme au lancement. Accepter uniquement un import suspendu avec jeu de travail exploitable. Réserver atomiquement sa prochaine tentative. Renvoyer l’identifiant de campagne, l’état courant et la génération. Première acceptation 202, rejeu déjà accepté 200, état incompatible 409, authentification ou droits invalides 401/403, campagne inaccessible dans le workspace 404. Une réponse perdue ou deux clics ne créent qu’une tentative.

## Exécution dans le graphe sectoriel

Après la fin d’une invocation d’`importation`, transmettre son issue ordinaire ou son interruption récupérable à `verification_import`. Le vérificateur reçoit la campagne, la génération active et la référence contrôlée au lot qualifié. Il consulte le journal durable et les preuves CRM une fois l’invocation terminée et ses écritures en vol prises en compte. Il retourne la décision, l’opération concernée, le motif, les compteurs et le reste à traiter.

Examiner en premier l’opération incertaine de plus petit rang source. Tant que son issue demeure incertaine, aucune écriture CRM ne démarre pour une ligne suivante. Chaque cycle qui laisse cette opération incertaine incrémente une seule fois le compteur de l’épisode. Un redémarrage conserve ce compteur.

- **Revérifier** après le premier ou le deuxième cycle infructueux, à la prochaine échéance persistée.
- **Suspendre** au troisième cycle infructueux. Conserver le lot et afficher le motif, l’opération bloquante et le reste à traiter. Une preuve historique indispensable manquante est signalée avec son périmètre récupérable.
- **Reprendre l’import** si des lignes restent à traiter et qu’aucune incertitude antérieure ne les bloque. Une confirmation au troisième cycle permet cette reprise. Si l’entreprise est retrouvée avec une identité concordante, le nœud `importation` traite le contact en attente avant de passer à la ligne suivante. Il réutilise la base qualifiée en ordre source, les clés `email:<adresse normalisée>` et les résultats journalisés. Lui seul déclenche les créations CRM.
- **Clôturer** si toutes les lignes admissibles ont une issue connue, en signalant les refus.

Dans le run vivant, une boucle conserve la génération. Après perte du run, le worker confirme son arrêt et révoque son jeton avant d’autoriser une nouvelle génération. Une reprise du service retrouve le run actif ou restaure le lot à la vérification dans le même `graph.json`. La commande Twenty acceptée entre elle aussi à la vérification. Les deux entrées évitent collecte, normalisation et qualification.

| Observation du vérificateur | Action avant de poursuivre |
|---|---|
| UUID réservé retrouvé avec identité concordante | Solder comme créé, conserver l’attribution et poursuivre le contact puis les lignes suivantes. |
| Autre UUID avec identité unique concordante | Rechercher sur tout le résultat paginé. Réutiliser comme préexistant si domaine et UID renseignés sont cohérents. Conserver l’UUID réservé distinct de l’UUID utilisé pour le lien. |
| Absence établie | Exiger deux lectures successives après la fin confirmée de l’invocation précédente et la résolution de toute écriture en vol susceptible de créer la fiche, par UUID et recherche exhaustive des clés disponibles, toutes réussies et concordantes sur l’absence. Autoriser le nœud importation à réémettre avec le même UUID et le corps conservé. Une réponse perdue laisse la même intention ouverte. |
| Contradiction, plusieurs candidats, lecture incomplète ou CRM indisponible | Garder l’intention ouverte. Trois cycles automatiques par épisode, puis suspension motivée. Une reprise explicite ouvre un nouvel épisode. |
| Refus définitif démontré | Journaliser rang, objet et motif. Imputer le refus au contact concerné et poursuivre les autres adresses. |

En cas d’arrêt du processus entre deux lignes, vérifier le reste du lot même si aucune intention n’est ouverte. Le bilan compte séparément les contacts créés, préexistants, refusés, incertains et non commencés, ainsi que les doublons de lot. Une intention entreprise en attente est affichée avec le contact bloqué. Les entreprises gardent leurs propres compteurs.
