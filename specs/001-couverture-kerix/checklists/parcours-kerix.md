# Revue des exigences du parcours Kerix au worker

**Objet** — Déterminer si deux lecteurs peuvent déduire la même décision pour une entreprise à chaque étape de la campagne.  
**Création** — 3 décembre 2026.  
**Usage** — Revue de niveau standard avant le découpage en tâches. Le relecteur coche un point lorsque les documents cités répondent à la question et consigne tout écart sous son identifiant.  
**Documents de référence** — [Spécification](../spec.md), [plan](../plan.md), [modèle de données](../data-model.md) et [guide de recette](../quickstart.md).

## Complétude de la cible et des preuves

- [ ] CHK001 La spécification définit-elle la référence qui identifie une entreprise et le moment où la population devient définitive, même si une fiche figure sur deux pages ou si la pagination est interrompue ? [Complétude · Spec §FR-001]
- [ ] CHK002 Les exigences précisent-elles quelles preuves permettent de confirmer le site officiel et quels motifs distinguent un homonyme non résolu, une recherche achevée sans site et un incident encore reprenable ? [Clarté · Spec §FR-002, SC-003]
- [ ] CHK003 Les règles de rattachement précisent-elles le sort d’un résultat fournisseur extérieur à la rubrique et les preuves nécessaires pour attribuer un candidat à une entreprise déjà présente ? [Couverture · Spec §FR-001, FR-003, FR-012]

## Clarté du classement et des verdicts

- [ ] CHK004 Les critères du classement relient-ils le rôle au sujet du brief, à la fonction actuelle et à une source, y compris lorsque le pouvoir de décision reste incertain ? [Clarté · Spec §FR-004]
- [ ] CHK005 Le lecteur peut-il identifier la preuve supplémentaire requise pour passer d’une adresse trouvée à une candidature qualifiée, puis à une adresse vérifiée et à une admission ? [Clarté · Spec §FR-005, FR-012]
- [ ] CHK006 Les exigences permettent-elles de déterminer quelle adresse unique proposer au dernier passage selon le premier verdict sur A et la disponibilité d’une autre adresse qualifiée B ? [Couverture des variantes · Spec §FR-006, FR-009, SC-004, SC-005]
- [ ] CHK007 La notion de « second avis indépendant » précise-t-elle comment établir l’identité du moteur effectif et quelle décision prendre si deux acteurs utilisent le même moteur ou si le moteur reste inconnu ? [Clarté · Spec §FR-009, SC-005]
- [ ] CHK008 Les critères d’admission précisent-ils ce qui constitue une preuve propre à la boîte d’un domaine catch-all et le traitement de deux verdicts explicites contradictoires ? [Ambiguïté · Spec §Cas limites et décisions sur les verdicts, SC-005]
- [ ] CHK009 Les règles couvrent-elles les deux cas qui peuvent prêter à confusion dans Twenty : une boîte générique déclarée délivrable et une personne nommée par une source officielle sans profil LinkedIn ? [Cohérence · Spec §FR-012, FR-014, SC-006]

## Cohérence des dépenses et des reprises

- [ ] CHK010 L’unité de décompte des trois recherches et des deux vérifications est-elle explicite pour chaque entreprise, y compris pour le premier passage, la SERP distincte et un lot fractionné ? [Mesurabilité · Spec §FR-009, FR-011, SC-007]
- [ ] CHK011 Les conditions d’entrée de chaque recherche indiquent-elles la suite prévue lorsqu’une entreprise possède déjà une adresse qualifiée en réserve, manque d’URL de profil ou ne fournit aucune entrée exploitable ? [Complétude · Spec §FR-003, FR-006 à FR-008, FR-011]
- [ ] CHK012 Les documents fixent-ils le même moment d’arrêt des dépenses pour un décideur et un repli vérifiés, y compris quand l’écriture dans Twenty est encore en attente ? [Cohérence · Spec §FR-010 à FR-013, SC-004]
- [ ] CHK013 En cas de réponse perdue au démarrage, les exigences définissent-elles les éléments permettant de rattacher une exécution au lot, de conclure à l’absence de démarrage ou de maintenir le dossier en incident ? [Reprise · Spec §FR-013, SC-007]
- [ ] CHK014 Les règles de reprise précisent-elles comment compter un passage déjà réservé lorsque deux reprises se chevauchent ou que seule une partie des résultats a été lue ? [Mesurabilité · Spec §FR-011, FR-013, SC-007]
- [ ] CHK015 Les exigences définissent-elles les conséquences d’une ligne fournisseur absente, dupliquée ou inexploitable pour l’entreprise concernée et pour les autres entreprises du lot ? [Couverture des exceptions · Spec §FR-011, FR-013, SC-007]

## Mesurabilité du bilan dans Twenty

- [ ] CHK016 Le cas des 100 entreprises permet-il de déduire les cinq effectifs exclusifs (32, 13, 10, 25, 20) et le taux de 45 %, même si une entreprise dispose de plusieurs contacts ou adresses ? [Mesurabilité · Spec §FR-014, FR-015, SC-001]
- [ ] CHK017 La règle du repère de 50 % donne-t-elle une décision univoque pour une campagne au-dessus du repère avec des dossiers éligibles et une campagne terminée en dessous ? [Clarté · Spec §FR-015, SC-002]
- [ ] CHK018 La définition des cinq listes garantit-elle que chacune correspond à sa part pour la même campagne et la même version du bilan, avec dernier passage, motif et prochaine action par entreprise ? [Cohérence · Spec §FR-014, FR-015, SC-001]
- [ ] CHK019 Le contrat de bilan précise-t-il ce que signifie le taux pendant la collecte, après le gel d’une rubrique vide et pendant une synchronisation en attente ? [Cas limites · Spec §FR-013 à FR-015 · Contrat du module Twenty]
- [ ] CHK020 Lors d’un réimport, les exigences indiquent-elles quelles preuves autorisent la réutilisation d’une fiche existante et quelle suite donner à une collision d’identité ou à une création CRM dont la réponse a été perdue ? [Reprise · Spec §FR-012, FR-013, SC-006, SC-007]

## Couverture du brouillon et de l’expédition

- [ ] CHK021 Les conditions d’entrée en préparation identifient-elles un seul destinataire admis, sa fiche Twenty et les preuves de son employeur actuel, y compris pour une identité historique ou sans LinkedIn ? [Cohérence · Spec §FR-012, FR-016, FR-020, SC-006]
- [ ] CHK022 La recherche métier précise-t-elle les sources autorisées et distingue-t-elle les issues d’une recherche désactivée, d’éléments insuffisants et d’un navigateur indisponible ? [Couverture des exceptions · Spec §FR-016, SC-008]
- [ ] CHK023 Les responsabilités du rédacteur, du relecteur et du contrôle des preuves sont-elles assez précises pour déterminer le sort d’un brouillon jugé favorablement qui cite une preuve invalide ? [Clarté · Spec §FR-017 à FR-019, SC-008]
- [ ] CHK024 Le plafond de trois versions et le lien entre texte, verdict et version approuvée permettent-ils de déterminer ce qui est conservé et ce qui peut être remis au worker après la dernière correction ? [Mesurabilité · Spec §FR-018 à FR-020, SC-008]
- [ ] CHK025 Les exigences distinguent-elles les suites autorisées hors créneau, après une transmission incertaine et après une transmission confirmée dont la synchronisation CRM a échoué ? [Reprise · Spec §FR-020, SC-008]

## Dépendances et conditions d’intégration

- [ ] CHK026 Les documents distinguent-ils les fournisseurs illustratifs de la maquette des capacités exigées en production, notamment les rôles natifs inspectables et l’indépendance du second moteur ? [Dépendances · Spec §FR-004, FR-009 et Prérequis d’intégration]
- [ ] CHK027 La condition de bascule est-elle cohérente entre spécification, plan et ADR proposé, compte tenu du retrait du principe III et de la mention de LangGraph encore présente dans la constitution ? [Cohérence · Spec §Prérequis d’intégration · Plan §Contrôle de la constitution]

## Notes de revue

Pour un point ouvert, consigner l’identifiant CHK, le passage ambigu ou manquant et la décision attendue. Une coche atteste la qualité de l’exigence examinée. La commande `$speckit-implement` lit ces états et en laisse la modification au relecteur.

[Contrat des lots](../contracts/lots-et-classement.md) · [Contrat du module Twenty](../contracts/module-twenty.md) · [Contrat de remise au worker](../contracts/admission-worker.md) · [ADR proposé](../../../docs/adr/0001-orchestration-couverture-kerix.md)
