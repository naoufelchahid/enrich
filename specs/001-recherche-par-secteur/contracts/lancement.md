# Contrat de lancement

## Depuis Twenty

La Twenty App génère un UUID de soumission et le conserve jusqu'à une réponse définitive. Le formulaire et la fonction serveur utilisent le [schéma des 20 champs](<../../../prompt documentation /apify-leads-finder-input.schema.json>) et les conventions du [payload de référence](<../../../prompt documentation /apify-leads-finder-payload.template.json>). La valeur initiale de `fetch_count` est 100 et figure explicitement dans la requête. Le volume doit être un entier positif et le minimum de revenu doit être inférieur ou égal au maximum si les deux sont saisis. Les tableaux sans sélection restent vides, les bornes non renseignées sont omises et le nom par défaut est `Prospects`. Des valeurs invalides restent dans le formulaire avec des erreurs par champ.

La fonction serveur Twenty vérifie l'identité et les droits du compte configuré avant de créer ou retrouver la fiche de campagne par UUID dans l'espace de travail et d'appeler le service. Le navigateur reçoit l’ID et ouvre la fiche. À la création, la fiche conserve les critères effectifs de la soumission et affiche « Admission à confirmer » tant que son admission reste indéterminée. Après un appel expiré ou une réponse perdue, l’utilisateur peut relancer depuis cette même fiche, y compris après navigation, avec l’UUID et les critères enregistrés. Une relance préserve toute projection déjà publiée par le service.

## Service de lancement

`POST /v1/campaigns`, appelé depuis la fonction serveur avec un secret de service réservé à cette connexion et TLS hors développement local. Le proxy HTTPS de l’environnement cible termine TLS et transmet l’appel à FastAPI sur l’interface locale. Le corps contient `workspace_id`, `campaign_id` et `criteria`. Le service vérifie le compte/espace configuré via l'intégration Twenty et valide les critères à nouveau. Le couple espace et campagne est la clé d'idempotence et lie chaque demande à ses critères canoniques.

Le service calcule l’empreinte sur les critères effectifs validés, après application des valeurs par défaut et des conventions d’omission du contrat. L’ordre des clés JSON est indifférent. Dans chaque filtre multisélection, permuter les valeurs ou répéter une valeur identique conserve la même empreinte. Chaque filtre garde sa propre clé, y compris pour les inclusions et les exclusions. La comparaison conserve la casse et le contenu des valeurs validées. Ces règles servent au calcul de l’empreinte. Un rejeu conserve les critères enregistrés lors de l’admission initiale.

| Réponse | Sémantique |
|---|---|
| `202 Accepted` | Admission enregistrée durablement. Retourne `campaign_id` et son état `queued`. |
| `200 OK` | Rejeu de la même demande. Retourne `campaign_id`, l'état actuel et `run_id` si connu. |
| `401` ou `403` | Appel ou espace non autorisé. |
| `404` | Fiche introuvable dans l'espace autorisé. |
| `409` | Même identifiant avec d’autres critères. Réponse de conflit sans modification de la fiche, des critères, de l’admission ni de l’exécution existante. |
| `422` | Critères invalides, avec erreurs de validation par champ si applicables. |
| `503` | Refus temporaire confirmé avec le code applicatif `admission_refused` lorsque le service a établi l’absence d’admission selon l’ordre durable de la clé espace et campagne. Sans ce code, le `503` laisse l’admission indéterminée. |

Une validation refusée ou un refus confirmé laisse la file sans nouveau travail. La projection d’un échec au lancement est réservée à une fiche dont l’absence d’admission est confirmée par le service. Le contrôle et la décision de projeter cet échec suivent le même ordre durable que l’admission pour la clé espace et campagne. Si une admission intervient ensuite, sa projection est prioritaire sur tout refus antérieur. Un `503` sans `admission_refused`, une réponse illisible, une réponse perdue ou l’expiration de l’appel laisse l’admission indéterminée. Twenty affiche « Admission à confirmer » tant qu’aucun état d’admission plus récent n’est connu. La fiche permet de rejouer la demande avec le même UUID et les mêmes critères. Une réponse d’admission confirmée permet d’afficher l’état retourné par le service en attendant la projection dans Twenty, en préservant tout état plus récent déjà projeté. Un conflit `409` préserve la fiche existante. L’actualisation de la fiche et de l’historique utilise les données Twenty.

Lorsque le service confirme un refus avant admission, la fiche ouverte affiche immédiatement « Échec au lancement ». Elle peut utiliser la réponse du service pour cet affichage pendant que la projection durable est en attente. Seul le service publie l’état persistant de la campagne dans Twenty après la création de la fiche. Une admission déjà connue pour le même UUID a priorité sur ce refus, quel que soit l’ordre de réception des réponses ou des projections.

Si l’utilisateur rouvre la fiche avant publication et que Twenty indique encore « Admission à confirmer », la fiche affiche cet état et permet le rejeu avec le même UUID et les critères enregistrés. Dès réception de la projection, elle affiche l’état confirmé correspondant.
