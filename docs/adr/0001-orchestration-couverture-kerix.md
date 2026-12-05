# ADR 0001 — Orchestration de la couverture Kerix et des brouillons

**Statut** Proposé le 3 décembre 2026. La décision d’intégration reste ouverte.

**Contexte.** La fonctionnalité demande des agents natifs Zeroshot et des transitions inspectables. Le principe III a été retiré de la constitution. Sa section « Architecture technique » attribue toujours les workflows en arrière-plan à LangGraph. Le service actuel appelle le graphe LangGraph pour préparer les brouillons. [Constitution](../../.specify/memory/constitution.md) · [Spécification](../../specs/001-couverture-kerix/spec.md)

**Décision soumise à adoption.** Confier les deux graphes des campagnes Kerix à Zeroshot. Le module Twenty porte les paramètres et l’état. Le service Python conserve les règles métier, les adaptateurs et le journal SQLite. Le worker garde la décision d’expédition. Maintenir le parcours LangGraph des campagnes historiques pendant la transition.

**Autres options.** Conserver uniquement LangGraph couvrirait le flux actuel mais laisserait insatisfaite l’inspection des agents natifs dans l’éditeur demandé. Exécuter les deux orchestrateurs sur la même campagne imposerait de coordonner leurs dépenses et leurs remises au worker.

**Conditions et conséquences.** Avant toute intégration du nouveau moteur, aligner le texte architectural avec ce périmètre et faire statuer sur cet ADR. La recette doit établir le respect des contrats aux trois frontières, la reprise d’une campagne et la compatibilité des journaux existants. L’activation associe une campagne à une version de graphe. En cas de retrait, suspendre ses nouveaux passages, rapprocher les soumissions incertaines et conserver les résultats, admissions et reçus pour reprise. [Plan](../../specs/001-couverture-kerix/plan.md)
