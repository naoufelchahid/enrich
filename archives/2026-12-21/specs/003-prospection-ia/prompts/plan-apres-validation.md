Prépare uniquement les phases 0 et 1 de la prospection IA pour les PME marocaines.
Avant toute génération, confirme que la cible effective est
specs/003-prospection-ia et que la spécification est son fichier spec.md.
En cas de divergence, signale les chemins résolus et arrête la génération.

Sources et décisions

Depuis la racine du dépôt, lis .specify/memory/constitution.md. Dans le dossier
cible, lis spec.md, architecture-guidance.md, profil-commercial-v1.md,
champs-resultats-agents.md, prompts/commun.md, les six prompts de rôle et leurs
six SKILL.md. Consulte la bibliothèque de requêtes du chercheur, le prototype
skills/enrich-angle/scripts/score.py, evaluation/test_score.py,
evaluation/cas-deepeval.json et evaluation/revue-cas-deepeval.md.

La constitution et spec.md font autorité. Utilise amendements-spec.md et
revue-transversale.md pour vérifier les arbitrages. Si une décision validée
contredit la spécification ou en est absente, cite les passages concernés et
demande un arbitrage avant de figer la conception. Préserve les sources validées.

Phase 0 — Vérifier la faisabilité

Cartographie les éléments réutilisables de Twenty, Zeroshot et Python.
Dans research.md, relie chaque décision à une preuve du dépôt ou à une
documentation applicable à la version utilisée. Distingue ce qui est vérifié,
ce qui reste à démontrer et les conséquences d’une capacité indisponible.
Justifie toute divergence avec une orientation de la guidance.

Vérifie en particulier la reprise après interruption, l’isolation des outils,
la régulation TinyFish, la vérification des boîtes génériques, la couverture
de l’historique Thunderbird, la soumission unique et le rapprochement après
une réponse perdue. Vérifie si le graphe peut recevoir un signal d’identité
avant la fin de l’analyse Persona. Selon FR-025, l’invitation sans note est
indépendante de l’email et du poste actuel. Si la limite est atteinte, passer
sans rattrapage. Garder l’action désactivée tant que l’intégration est incompatible.

Phase 1 — Décrire les contrats et les parcours

Conserve le module de prospection dans Twenty, les deux graphes Zeroshot,
une seule personne active et la recherche entreprise en parallèle du Buyer
Persona. Distingue les nœuds agents natifs des nœuds scripts. Aucun script
Python ne lance Codex. Décris la consolidation des preuves avant écriture
dans Twenty, la persistance SQLite et les responsabilités du service verrouillé
depart_controle, du Sender et du script de synchronisation.

Décris les modèles Pydantic des six entrées, des six sorties et de la fiche
consolidée du Sender. Précise les transitions, les preuves attendues, les
champs inconnus et les actions permises après chaque arrêt. Couvre notamment
le changement d’adresse validée, l’orientation FR-024, le refus après
transmission décompté une seule fois et l’incertitude sans nouvelle soumission.
Sépare les deux corrections de format, les deux corrections rédactionnelles
et les trois reprises techniques avant engagement.

Dans plan.md, relie FR-001 à FR-025 et SC-001 à SC-008 aux composants,
contrats et vérifications. Prévois le TDD avec pytest pour les scripts,
DeepEval pour les six agents et la double lecture métier de SC-002. Pour
les 194 scénarios, utilise le couple rôle et identifiant. Sépare le dossier
fourni à l’agent, les réponses simulées des outils et les attentes privées.
Prévois le contrôle des traces et la comparaison des notes à données
facultatives variables. Signale les cas incomplets et les écarts de couverture.

Livrables et limites

Produis plan.md, research.md, data-model.md, contracts/ et quickstart.md.
Contrôle la conformité à la constitution avant et après la conception.
Utilise uniquement des données fictives et des connecteurs simulés pour
les scénarios. Aucun envoi, aucune écriture CRM, aucun changement de réglage.
Termine par la branche, les chemins produits, les limites et les éventuels
blocages. Arrête-toi après la phase 1, sans générer tasks.md ni implémenter.
```
