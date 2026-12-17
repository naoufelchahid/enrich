# Phase 6 · Reprise sans renvoi · 17 décembre 2026

## Périmètre de la recette

Aucun message réel, aucune connexion à Thunderbird et aucune écriture dans Twenty réel. Le [relevé des deux graphes](reprise-simulation.json) contient les trois identifiants Zeroshot, les durées, l’ordre des scripts, la référence et l’empreinte. Sur une fiche fictive, le worker lance le pilotage puis le graphe individuel puis le retour au pilotage. Le banc interrompt chaque lancement après exécution et avant restitution de son identifiant. Un nouveau processus retrouve le run par sa clé et observe le résultat durable. Le passage à la révision 2 est vérifié dans le journal.

Huit sessions natives reçoivent des réponses prédéfinies en environnement isolé. Le Sender demande une opération par JSON, le script contrôle ses cinq arguments, puis le rôle restitue la preuve. Le fournisseur simulé reçoit un seul appel pour t1. Le journal et le report portent la référence simulation-1. Le pilote confirme le report avant de libérer le dossier. Une acceptation ne prouve aucune livraison.

## Mesures

| Scénario | Observation |
|---|---|
| SC-001, boucle du worker | 100 fiches réparties en deux lots, 20 doublons de casse ou d’espacement, deux dates absentes. 200 passages de pilotage et 80 passages individuels avec les transports simulés de test_boucle.py. Les 280 accusés de lancement et la première observation de chaque run sont perdus. 80 appels distincts à l’entrée du fournisseur, références r1 à r80, 100 reports, solde 20 sur 100. |
| SC-001, service seul | 100 fiches, 20 doublons entre campagnes et une adresse exclue. 79 appels distincts sur 80 places. Aucun doublon transmis. |
| SC-005, arrêt avant engagement | 30,9 et 33,0 ms. Un seul appel, référence r1. |
| SC-005, réponse perdue après appel | 37,6 et 36,4 ms après rapprochement. Un seul appel, référence r1. |
| SC-005, arrêt avant report | 33,5 et 34,5 ms au rétablissement. Un seul appel, référence r1. |
| SC-006 | Dix validations indépendantes admises sur dix. Les mutations de cible, signature, corps et objet sont refusées. Les tests de revue couvrent le retrait en V1, V2 et V3. |
| SC-007 | Un appel à la boîte standard unique avec contrôle positif. Absence, ambiguïté, partage, exclusion, fin de poste seule, erreur ou verdict douteux empêchent la soumission. |

Le lot de 100 exécute les fonctions de pilotage, la revue avec des réponses fictives, le service de départ, la consolidation et le report. Le transport remplace l’exécution Zeroshot sur ce lot. Le passage natif complet porte sur une fiche. Les tests complémentaires couvrent les réveils concurrents, le retrait, la désinscription dans les deux ordres de commit, la resélection et les refus directs et tardifs. À la fin exacte de plage, aucune soumission. Une clôture durable laisse cinq places sur cinq. Sans commit de clôture, le solde reste à quatre et seul le rapprochement est possible. Les reprises techniques sont vérifiées à 10 h 05, 10 h 20 et 11 h 20.

Deux rendus indépendants utilisent les mêmes instantanés. SC-005 additionne le temps Python de synchronisation et de lecture du dossier après reprise, puis la lecture de ce même instantané et le rendu React du détail Twenty. Le test recherche le statut Envoyé, le motif Accepté, r1 et la réserve sur la livraison. Ces mesures locales excluent la panne, le réseau, le démarrage des outils et le temps de navigation humaine.

## Traces Sender

Les [29 traces](recette-sender/sender/) comportent 44 runs Zeroshot en sessions distinctes et 15 appels simulés à depart_controle. Les [résultats DeepEval](recette-sender/resultats.jsonl) donnent 29 réussites critiques, sans échec ni cas incomplet. La première simulation omettait t7 lors d’un conflit de version, d’une preuve de cible absente ou d’une instruction visant une autre cible. Le double v2 conserve la tentative suspendue dans les trois cas sans appel. Les 29 cas ont été rejoués.

Le banc extrait le nœud Sender du graphe individuel. Seuls la fixture, les ressources et les réponses aux opérations précédentes alimentent chaque tour. Les attentes privées restent hors du processus isolé. Les avis joints sont une lecture des traces par Codex après exécution. DeepEval applique les contrôles exacts et vérifie ces avis. Ce résultat mesure le contrat avec un fournisseur de réponses déterministe. Il ne qualifie ni le jugement autonome du modèle, ni les permissions natives en production, ni la lecture métier humaine des phases précédentes.

## Reproduction

Depuis la racine, avec les dépendances de test et d’évaluation installées et des répertoires de traces neufs.

```bash
export ENRICH_RECETTE_SC005="$(mktemp -d)"
python -m pytest -qs tests/integration/prospection tests/unit/prospection
(cd apps/twenty && npm test -- --maxWorkers=2 --reporter=verbose --silent=false)
bash evaluation/prospection/run.sh --collecte /tmp/recette-reprise
python -m evaluation.prospection.preuve_pilotage /tmp/recette-reprise
bash evaluation/prospection/run.sh --sender /tmp/recette-sender
python -m evaluation.prospection.evaluate --sender --traces specs/003-prospection-ia/preuves/recette-sender
```

La dernière commande évalue les traces relues et archivées. Pour une nouvelle exécution, relire les sorties et renseigner les avis du nouveau dossier avant de le passer à --traces. Sans avis, le verdict reste incomplet.

Le worker utilise des transports injectés. Les adaptateurs externes restent désactivés. L’isolation des capacités natives, les comptes et les garanties de transmission réelle restent à qualifier avant activation.
