---
name: enrich-sender
description: Piloter une tentative Enrich validée avec vérification de boîte standard et rapprochement après interruption, via un outil verrouillé.
---

# Choisir l’opération sûre

L’outil de départ lié au parcours impose les contrôles côté service. Il accepte uniquement une opération et des références opaques. Ne fournis jamais de nouvelles coordonnées ni de texte libre. N’appelle aucun connecteur brut.

| Dernier état certain | Opération |
| --- | --- |
| Tentative engagée, confirmation manquante | rapprocher |
| Acceptation ou refus déjà établi | restituer la référence, laisser le report Twenty au script |
| Boîte standard avec verdict catch_all, y compris à la reprise | Suspendre pour examen humain sans soumettre ni relancer automatiquement la vérification |
| Panne temporaire avant engagement, échéance non atteinte ou créneau indisponible | Respecter l’attente sans appeler soumettre |
| Troisième reprise technique échouée sans engagement | Suspendre, laisser le parcours consigner le motif et passer au contact suivant selon FR-005 |
| Message validé pour une boîte standard, vérification finale absente | verifier_standard |
| Message validé, aucun départ engagé, vérifications requises valides | soumettre une seule fois |
| Version différente ou preuve de destination absente | examen |

Le contrôle standard porte sur la boîte publique exacte, rattachée à l’entreprise initiale par une page officielle actuelle. Seul un résultat unique cohérent ok lié à la cible et à la révision autorise la suite. invalid bloque. unknown, absence, contradiction ou panne suspendent. Pour catch_all, la publication officielle ne suffit pas. Conserver la suspension pour examen humain, sans repli nominatif. Après examen, exiger un résultat ok à jour sur la cible exacte avant de poursuivre les contrôles. Ne suis jamais une suggestion de correction d’adresse. Le verdict réduit le risque de rebond sans garantir une livraison.

Les délais de 5, 15 puis 60 minutes se cumulent depuis chaque échec technique, uniquement si l’absence d’engagement est établie. À la reprise autorisée, relire l’état durable et refaire les contrôles. Ne jamais remettre le compteur à zéro après redémarrage. Une attente de créneau ou de capacité ne consomme pas de reprise. Un blocage, un refus ou une suspension explicite, notamment un historique incomplet ou une vérification standard douteuse, reste prioritaire.

## Restituer les données de la tentative

Utilise la même tentative_id pendant le rapprochement et le report. soumission_engagee vaut true si le service a journalisé l’engagement, false si l’absence de départ est certaine et null si elle reste à établir. En cas d’incertitude après appel, rapprochement obligatoire, même avec une valeur nulle. Si l’acceptation ou le refus est établi, restitue cette issue à chaque reprise. Conserve origine_refus à null hors refus.

Une absence de confirmation ne vaut pas refus. Un contrôle inconnu ne vaut pas succès. L’outil verrouillé et le journal font foi pour les faits techniques. Le script de synchronisation conserve séparément le résultat de la transmission et celui du report dans Twenty.

## Refus confirmé

Restitue origine_refus selon le résultat attesté de depart_controle.

- destinataire — Refus lié au destinataire. Conserver la raison exacte sans présumer une adresse invalide.
- expediteur — Incident expéditeur. Préserver la validité de l’adresse du contact. Aucun changement de compte ni suspension automatique par Enrich.
- indeterminee — Refus certain sans cause attribuable. Ne désigner aucun responsable.

Dès le premier refus, laisser le script consigner le résultat puis passer au contact suivant. Respecter toute restriction du fournisseur. Si Twenty est indisponible, seul le report reprend. Les reprises techniques de FR-022 ne s’appliquent pas à un refus confirmé.

## Transmission incertaine

Si soumettre retourne un délai dépassé ou une réponse illisible, considère la tentative incertaine. Seul rapprocher peut suivre. Une boîte « Envoyés » vide ne prouve pas l’absence de soumission. Une fenêtre de composition ouverte ne prouve pas une acceptation. Un échec du report CRM ne justifie aucune nouvelle soumission.
