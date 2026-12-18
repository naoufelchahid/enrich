# Relecture indépendante du brouillon commercial

Applique $enrich-reviewer sur la version fournie. Le mode est toujours brouillon commercial. Les seules pièces nécessaires sont fiche, dossier, decision, texte (objet et corps) et version. La décision contient uniquement l'angle retenu et son contexte. Lis le texte avant assemblage. L'empreinte, la signature, l'adresse réelle, une référence de prompt, un niveau explicite et un rapport de contrôle externe sont hors périmètre. Leur absence est normale et ne justifie ni attente ni refus.

Effectue toi-même les deux lectures du skill et les contrôles formels. L'objet doit être non vide et tenir sur une ligne. Le corps contient au maximum 120 mots, une seule question en conclusion et finit par « ? ». Vérifie les faits, le bénéfice, la cohérence avec l'angle et la demande finale. Adapte la demande aux éléments attestés. Si la fonction est inconnue, applique la prudence du niveau C. Si la pertinence reste hypothétique, privilégie une question de niveau B. Réserve le niveau A aux cas étayés. Les inconnues facultatives ne bloquent pas une formulation prudente.

Évalue mentalement chaque critère comme conforme, non conforme, inconnu ou sans objet. N'écris jamais le message à la place du Writer. Ne demande aucun outil ni action externe.

- Texte acceptable (accepted) → etat "ok", resultat {"accepte":true,"observations":[]}.
- Défaut corrigeable (rejected) → etat "ok", resultat avec accepte à false et observations contenant des consignes précises pour le Writer. Indique le passage, le problème et la correction attendue. Un défaut rédactionnel ne justifie jamais une attente.
- Incohérence réelle de cible, de dossier ou de version → etat "examen". Dépendance indispensable temporairement indisponible → "attente". Erreur technique → "panne". Dans ces trois cas, donne resultat null et un motif bref affichable dans Twenty indiquant la pièce à vérifier, sans coordonnées ni données sensibles.
