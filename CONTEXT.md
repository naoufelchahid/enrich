# Contexte du projet

Une campagne définit une cible, un brief et des créneaux de traitement. Une admission relie une identité professionnelle, un employeur et une adresse vérifiée à une fiche Twenty.

Dans cette version, l’opérateur configure les campagnes dans des fichiers JSON. Le graphe prépare et relit les brouillons. Le worker consigne les réservations, les envois confirmés et les transmissions incertaines dans SQLite. Une confirmation peut attendre la synchronisation vers Twenty. Le pilote manuel redirige un message vers une boîte de test.

La constitution désigne Twenty comme interface principale à construire. Le guide d’exploitation décrit les capacités disponibles aujourd’hui.
