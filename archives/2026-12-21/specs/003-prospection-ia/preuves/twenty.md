# Twenty

Moteur déclaré et SDK déclaré et installé en 2.26.0, application privée. La commande person-attempt.ts utilise RECORD_SELECTION sur Personne. recordSendAttempt.ts vérifie le membre et relit un seul ID. Son PATCH filtre id et sectorAttemptVersion (NULL ou égalité), contrôle updatePeople et retente cinq fois avant 409. Une relecture après succès et un filtre sur le statut restent à ajouter au nouveau flux. Aucune atomicité du lot démontrée. Vérifier chaque droit et chaque résultat, conserver les échecs partiels et tester les sélections multiples sur une instance qualifiée en US1.
