# Revue transversale du 16 décembre 2026

**Les deux arbitrages sont validés et intégrés à la [spécification](spec.md).** Le consultant a validé le dossier complet le 16 décembre 2026.

## 1. Adresse valide dès l’inscription dans Twenty

Chaque contact possède déjà un email valide. FR-004 conserve la réservation et les contrôles avant recherche. FR-010 permet de corriger cette adresse sur preuve autorisée. Tout changement impose une nouvelle réservation et une vérification positive de la nouvelle adresse. La boîte standard de FR-024 reste réservée à la demande d’orientation après départ confirmé.

## 2. Décompte quotidien des soumissions

Toute soumission au fournisseur consomme une place, y compris un refus lié au destinataire, à l’expéditeur ou de cause indéterminée. Une réponse tardive ne modifie pas le nombre de places consommées par une tentative incertaine devenue refusée. Seule la certitude d’un arrêt avant transmission libère la place.

Les scénarios 8 et 9 du premier parcours et SC-001 couvrent ces décisions. SC-003 couvre la correction de l’adresse.

## Points vérifiés et limites

| Parcours | Référence | Vérification attendue |
| --- | --- | --- |
| Sélection et réservation | FR-001 à FR-005, SC-001 | Contrôler les doublons entre campagnes et confirmer le report Twenty avant de passer au suivant. |
| Recherche et Persona | FR-006 à FR-010, SC-003 et SC-004 | Justifier chaque correction séparément. Le site officiel couvre les cinq champs entreprise. Le site ou le profil personnel vérifié peuvent justifier les trois champs personnels. |
| Décision et rédaction | FR-011 à FR-016, SC-002 | Distinguer la tâche qui justifie le score du processus présenté au dirigeant. Vérifier les quatre angles aux trois niveaux, avec deux lecteurs métier. |
| Départ et reprise | FR-017 à FR-023, SC-005 et SC-006 | Distinguer corrections de format, corrections rédactionnelles et pannes avant engagement. Après une transmission possible, rapprocher la tentative initiale. |
| Orientation | FR-024, SC-007 | Désactiver le classement commercial. Vérifier la boîte standard exacte et suspendre pour examen humain en cas de catch_all. |
| Invitation | FR-025, SC-008 | Simuler une identification alors que l’analyse du poste reste en attente. Vérifier la limite atteinte sans rattrapage. L’intégration reste désactivée tant que sa compatibilité et le déclenchement précoce ne sont pas démontrés. |

## Dossier à relire

- [Guidance et feuille de validation](architecture-guidance.md), [amendements intégrés](amendements-spec.md) et [champs des résultats](champs-resultats-agents.md).
- [Profil commercial](profil-commercial-v1.md) et [contexte marocain](adoption-ia-maroc.md). Les exemples révisés illustrent des processus transversaux. Aucune donnée sectorielle ne constitue une preuve sur un prospect.
- [Contrat commun](prompts/commun.md) et [scénarios DeepEval](evaluation/cas-deepeval.json). Identifier chaque scénario par le couple rôle et identifiant.

| Rôle | Prompt | Skill | Scénarios |
| --- | --- | --- | ---: |
| Chercheur | [Recherche](prompts/recherche.md) | [Recherche](skills/enrich-recherche/SKILL.md) | 25 |
| Buyer Persona | [Persona](prompts/persona.md) | [Persona](skills/enrich-persona/SKILL.md) | 27 |
| Décideur | [Angle](prompts/angle.md) | [Classement](skills/enrich-angle/SKILL.md) | 34 |
| Writer | [Rédaction](prompts/writer.md) | [Rédaction](skills/enrich-writer/SKILL.md) | 42 |
| Reviewer | [Relecture](prompts/reviewer.md) | [Relecture](skills/enrich-reviewer/SKILL.md) | 37 |
| Sender | [Départ](prompts/sender.md) | [Départ](skills/enrich-sender/SKILL.md) | 29 |

Les 20 tests du prototype de classement passent. Les 24 permutations de l’exemple du décideur donnent le même angle « Optimisation des charges » après adaptation des champs au prototype. Le prototype renvoie le gagnant seul. Le contrat complet exige aussi les évaluations, les finalistes et la justification. Les [194 scénarios révisés](evaluation/revue-cas-deepeval.md) sont des données de recette. Les agents et les intégrations restent à tester.

Le [prompt de planification](prompts/plan-apres-validation.md) est validé. Le lancement exige une instruction distincte.
