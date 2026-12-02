<!--
Sync Impact Report
Version : aucune constitution adoptée → 1.0.0 (première adoption)
Principes modifiés : aucun; cinq principes initiaux définis.
Sections ajoutées : Architecture technique; Flux de développement.
Sections supprimées : aucune.
TODO : date de ratification initiale à confirmer.
-->

# Constitution du projet Enrich — Mailing

## Principes fondamentaux

### I. Twenty CRM comme interface graphique
Twenty CRM MUST être l’interface graphique principale du produit. Toute capacité destinée
à l’utilisateur MUST être accessible depuis Twenty ou depuis un module qui y est intégré.
Cette règle garde les opérations de mailing dans l’environnement de travail du CRM.

### II. Intégrations encapsulées en modules
Chaque intégration configurée ou demandée par un utilisateur MUST être implémentée sous la
forme d’un module ajouté à Twenty CRM. Un module MUST isoler les responsabilités propres à
l’intégration et exposer à l’utilisateur ses paramètres et son état depuis Twenty. Cette
frontière permet d’ajouter ou de faire évoluer une intégration sans mêler son comportement
à celui des autres.

### III. Workflows en graphes LangGraph
Les workflows exécutés en arrière-plan MUST être organisés comme des graphes LangGraph.
Leurs étapes et leurs transitions MUST être explicites dans le graphe afin que le flux
d’exécution puisse être compris, maintenu et validé étape par étape.

### IV. Développement des agents avec Codex Server App
Lorsqu’une fonctionnalité nécessite un agent, son développement MUST être réalisé en
invoquant l’application Codex Server. Les décisions prises pour l’agent et son comportement
doivent rester vérifiables dans le code et dans ses tests.

### V. TDD obligatoire
Tout développement ou toute correction MUST suivre le cycle TDD : écrire un test qui échoue,
implémenter le changement minimal qui le fait réussir, puis refactoriser en conservant les
tests verts. Aucun changement de code applicatif ne peut précéder le test qui décrit le
comportement attendu. Cette règle rend les régressions détectables et le comportement
attendu explicite.

## Architecture technique

Twenty CRM constitue la couche d’interaction graphique; ses modules portent les intégrations
utilisateur. LangGraph porte l’orchestration des workflows en arrière-plan. Les frontières
entre module, CRM et graphe MUST rester explicites afin que chaque partie puisse être
développée et vérifiée séparément.

## Flux de développement

Chaque changement MUST être accompagné des tests TDD correspondants. Les tests MUST couvrir
le comportement modifié et, lorsque le changement touche un contrat entre modules, CRM ou
graphe, vérifier aussi cette frontière. Une revue de changement MUST confirmer le respect des
principes de cette constitution et la réussite des validations concernées avant intégration.

## Gouvernance

Cette constitution prévaut sur les pratiques contradictoires du dépôt. Toute modification
doit être apportée à ce fichier, inclure sa justification et préciser son impact sur les
principes et les décisions d’architecture concernés. Toute évolution de l’architecture
relevant de plusieurs composants doit être consignée dans un ADR sous `docs/adr/`.

La version suit le versionnement sémantique : MAJOR pour une modification incompatible ou
la suppression d’une règle, MINOR pour l’ajout ou l’élargissement substantiel d’une règle,
PATCH pour une clarification sans changement de portée. Les revues et les changements
intégrés MUST vérifier la conformité à cette constitution. En cas de conflit, le changement
doit résoudre explicitement l’écart ou amender la constitution avant son intégration.

**Version** : 1.0.0 | **Ratifiée** : TODO(RATIFICATION_DATE): date initiale inconnue |
**Dernière modification** : 2026-11-30
