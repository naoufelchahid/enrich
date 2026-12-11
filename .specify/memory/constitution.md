<!--
Sync Impact Report
- Version : modèle initial sans version → 1.0.0 (première ratification)
- Principes définis :
  - I. Interface intégrée à Twenty
  - II. Exécution dans des graphes Zeroshot
  - III. TDD pour les scripts Python
  - IV. Évaluation des agents avec DeepEval
  - V. Code compartimenté et extensible
- Sections renseignées : Contrats d’intégration, Flux de développement et de revue, Governance
- Sections supprimées : aucune
- Éléments différés : aucun
-->

# Enrich-v3 Constitution

## Core Principles

### I. Interface intégrée à Twenty
Enrich-v3 est un projet de prospection par e-mail adossé au CRM Twenty. Toute interface utilisateur
DOIT être développée sous forme de module Twenty. Les modules DOIVENT suivre la documentation
officielle et les bonnes pratiques de Twenty applicables à la version du CRM utilisée.

### II. Exécution dans des graphes Zeroshot
La logique d’exécution de la prospection DOIT être orchestrée par des graphes Zeroshot. Chaque
nœud d’exécution DOIT avoir une seule responsabilité et exécuter exclusivement un script ou un
agent. Chaque agent Codex DOIT être déclaré comme nœud agent natif de Zeroshot. Un nœud qui
combine un script et un agent est interdit. Un nœud Python qui invoque Codex via Codex App Server
est interdit, y compris lorsqu’il passe par un intermédiaire.

### III. TDD pour les scripts Python
Tout nouveau script Python et toute modification de son comportement DOIVENT suivre le cycle
rouge, vert, refactorisation avec pytest ou un outil équivalent. Le test du comportement attendu
DOIT d’abord échouer. L’implémentation DOIT ensuite le faire passer, puis les tests DOIVENT
rester au vert après toute refactorisation.

### IV. Évaluation des agents avec DeepEval
Le comportement des agents Codex DOIT être évalué avec DeepEval. Chaque ajout d’agent ou
modification de son comportement DOIT inclure des cas DeepEval couvrant le comportement attendu,
avec des critères de réussite explicites. L’utilisation de pytest ou d’un outil de test
équivalent pour évaluer un agent est interdite.

### V. Code compartimenté et extensible
Le code DOIT être organisé en modules aux responsabilités définies. Les modules DOIVENT
communiquer via des interfaces explicites et s’appuyer sur les contrats existants lorsqu’ils
couvrent le besoin. Une nouvelle fonctionnalité DOIT pouvoir se composer avec les fonctionnalités
existantes tout en préservant leurs comportements hors du périmètre du changement.

## Contrats d’intégration

La configuration du graphe DOIT rendre explicites les entrées et sorties échangées entre les
nœuds script et les nœuds agent. Les modules Twenty DOIVENT utiliser les points d’extension
documentés pour leur intégration au CRM.

## Flux de développement et de revue

Le plan de chaque fonctionnalité DOIT identifier les modules et les nœuds touchés ainsi que les
contrats modifiés. La revue DOIT vérifier la conformité des modules Twenty, le type des nœuds
Zeroshot et les résultats des tests Python et des évaluations DeepEval applicables au changement.

## Governance

La constitution fait autorité pour les spécifications, les plans et les revues du projet. Tout
amendement DOIT décrire les règles modifiées, leur justification et leur impact sur les travaux
en cours. Le responsable du projet DOIT approuver l’amendement avant son adoption. Chaque revue
DOIT vérifier les principes applicables et demander la correction des écarts avant intégration.

Le versionnage suit SemVer. Une suppression ou redéfinition incompatible d’une règle entraîne une
version majeure. L’ajout d’un principe ou d’une section, ou une extension substantielle des
règles, entraîne une version mineure. Une clarification sans changement de fond entraîne une
version corrective. Chaque amendement DOIT mettre à jour la version et la date de dernière
modification en conservant la date de ratification initiale.

**Version**: 1.0.0 | **Ratified**: 2026-12-10 | **Last Amended**: 2026-12-10
