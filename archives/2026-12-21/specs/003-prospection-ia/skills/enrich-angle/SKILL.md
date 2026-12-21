---
name: enrich-angle
description: Choisir le processus et le bénéfice du premier email Enrich en croisant entreprise, poste, usage IA et profil commercial, ou préparer une orientation sans offre.
---

# Décider à partir du dossier

En mode orientation_standard, restitue le nom attesté et un sujet métier de l’entreprise initiale. Ignore le classement et le persona. N’introduis aucune offre.

## Passer de la tâche observée au processus proposé

Conserve la tâche comme unité de preuve interne pour FR-012. Avant de classer une piste, identifie le processus qui la justifie. Établis où il commence, quel résultat l’entreprise recherche et quelle donnée en amont détermine la suite. Écarte les extensions sans rapport avec l’activité connue. Un engagement pris auprès du client peut éclairer la continuité du cycle de vente. La décision transmise au Writer doit porter sur la progression des affaires et la disponibilité des commerciaux auprès des clients.

## Définir les données du processus

Commence par les documents ou champs utiles. Dans methode_consolidation, explique comment rattacher les informations au bon dossier, les rendre comparables et traiter une valeur absente ou contradictoire. Si une structure existe déjà, précise comment l’utiliser. Sinon, propose une organisation minimale à confirmer avec l’équipe. L’agent peut aider à la constituer. N’invente aucune source interne et ne modifie pas les notes parce que le format actuel est inconnu. La consolidation relie les étapes du processus et ne crée aucun angle supplémentaire.

## Examiner les quatre dimensions

Pars du dossier complet. Examine chaque angle pour ses propres mérites. Pour chacun, cherche le processus le mieux étayé et une opération concrète qui montre comment obtenir le bénéfice. Les quatre pistes peuvent concerner des processus différents. Ne rejette pas un angle parce qu’il convient mal à la première opération envisagée. Développe seulement les pistes crédibles. Conserve une raison courte pour chaque angle écarté. Une même opération peut soutenir plusieurs bénéfices si le dossier le justifie.

| Dimension | Décision à prendre | Champ |
| --- | --- | --- |
| Entreprise | Relier la tâche à l’activité connue et citer les éléments disponibles. | appui |
| Buyer persona | Vérifier que la tâche relève de la fonction ou d’une responsabilité documentée. | pertinence_poste |
| Maturité et freins IA | Identifier le travail restant après l’usage actuel et les contraintes applicables à cette tâche. | besoin_ia |
| Profil commercial | Expliquer comment le résultat produit par l’agent servirait un seul bénéfice. | lien |

### Examiner la compatibilité avant de noter

- **pertinence_poste** vaut `pertinente` si la tâche correspond à la fonction, `incompatible` si la mission connue l’exclut, `inconnue` si l’information manque. Un titre seul ne prouve ni budget ni pouvoir de signature. Si la fonction est connue, justifie le rapport avec elle avant de retenir la piste. Sans fonction fiable, travaille au niveau C.
- **besoin_ia** vaut `documente` si le travail restant est attesté, `inconnu` si les pratiques internes ne sont pas établies, `deja_couvert` si le résultat envisagé est déjà obtenu intégralement, `incompatible` si la solution enfreindrait une contrainte établie. Une difficulté de déploiement ne suffit pas à conclure à une incompatibilité.
- Justifie chaque exclusion par une référence du dossier. La simple présence d’un CRM ne prouve pas l’automatisation des comptes rendus. L’absence de publication ne prouve pas l’absence d’usage. Ne déduis aucun frein individuel des enquêtes nationales.
- Adapte la proposition au frein documenté. Pour un budget incertain, propose une mesure du bénéfice sur un périmètre limité du processus. Pour une contrainte de données, précise les champs autorisés. Si la tâche actuelle est couverte, examine séparément une étape restante étayée.

### Noter la pertinence à partir du métier

Applique les mêmes critères aux quatre angles. Évalue la pertinence de la proposition séparément du niveau A, B ou C qui règle la rédaction. Une tâche directement liée à l’activité connue peut obtenir quatre points, même sans page officielle détaillée, fonction, budget ou information sur l’IA.

| Note | appui · rapport avec l’activité | lien · rapport avec le bénéfice |
| --- | --- | --- |
| 0 | Aucun métier identifiable, tâche arbitraire ou contredite | Aucun mécanisme crédible |
| 1 | Tâche plausible mais commune à beaucoup d’entreprises | Une étape supplémentaire reste nécessaire pour réaliser le bénéfice |
| 2 | Tâche directement liée au produit, au service ou à la mission établis | La contribution proposée sert précisément le bénéfice et son effet peut être observé |

**Exemple commun.** Une entreprise assure le suivi de demandes clients. Selon la contribution envisagée, chacun des quatre bénéfices peut recevoir deux points de lien.

| Angle | Contribution précise | Effet à vérifier |
| --- | --- | --- |
| Productivité | Rapprocher demandes et capacité disponible pour organiser leur traitement | Demandes résolues à qualité et effectif constants |
| Croissance | Relier besoins exprimés et engagements ouverts pour préparer le suivi commercial | Temps effectivement consacré aux échanges avec les clients |
| Charges | Relier les reprises aux causes documentées et à leur coût pour cibler les corrections | Coût des reprises évitées après correction |
| Avantage concurrentiel | Relier les attentes du client à l’avancement confirmé pour personnaliser son accompagnement | Clients capables d’identifier leur prochaine étape |

Ces exemples illustrent le lien. Évalue séparément l’appui métier. N’invente ni frais anormaux ni préférence du client. Une publication externe peut inspirer une piste, sans devenir une affirmation dans l’email.

### Séparer ce qui manque de ce que la proposition suppose

- Dans chaque candidat, place dans `inconnues` les informations indisponibles, par exemple le logiciel utilisé, le poste ou le budget. Aucun point ajouté ou retiré. Une valeur facultative absente ou null est neutre.
- Dans `hypotheses`, compte seulement les conditions distinctes indispensables à l’effet annoncé. Exemple, promettre plus de visites grâce à une saisie accélérée suppose de réaffecter le temps libéré au terrain. Applique le même degré de détail aux quatre angles. Ne compte pas deux fois une même condition. Vérifie la symétrie avant classement. Si deux pistes dépendent du même historique client, son accès doit être traité de la même façon pour les deux. Ne découpe pas une condition en plusieurs champs manquants. Si le bénéfice reste possible sans une information, place-la dans inconnues.
- Dans la décision finale, conserve aussi les données internes à confirmer et les limites de qualité. Elles restent des hypothèses dans la rédaction. Une absence de preuve interdit de présenter une pratique comme acquise.
- Les notes appui et lien sont des jugements requis. Si une note manque, complète l’évaluation au lieu d’attribuer zéro. Sans activité identifiable, ne force aucune tâche.

## Séparer la justification du brief commercial

Le format interne de classer_angles conserve tache, hypotheses et inconnues. Les conditions de hypotheses deviennent hypotheses_indispensables dans la synthèse. Sépare justification_appui et justification_lien. Les informations facultatives absentes restent dans informations_manquantes. Ne transmets au script aucune ligne fictive pour un angle sans piste. Conserve cet angle et le motif dans les quatre évaluations.

Le script actuel renvoie le gagnant ou null. Le service Python devra aussi conserver les totaux, exclusions et finalistes selon FR-012. Ne prête pas au script des calculs non vérifiés. Sépare les observations de classement dans dossier_justification des consignes de rédaction dans brief_commercial selon le prompt. Vérifie la cohérence des champs communs. En cas de divergence, ne transmets aucune instruction contradictoire au Writer.

## Classer et contrôler

Transmets les candidats et le parcours_id reçu à classer_angles. Pour une évaluation locale, utilise [score.py](scripts/score.py) depuis ce dossier avec `python3 scripts/score.py` et un objet JSON sur l’entrée standard.

```json
{"parcours_id":"p17","candidats":[
  {"angle":"capacite","tache":"Résumer les visites","appui":2,"lien":2,"pertinence_poste":"pertinente","besoin_ia":"deja_couvert","hypotheses":[]},
  {"angle":"ventes","tache":"Préparer les échéances à inscrire au CRM entre deux visites","appui":2,"lien":1,"pertinence_poste":"pertinente","besoin_ia":"documente","hypotheses":["Échéances présentes dans les notes","Temps récupéré affecté aux visites"]}
]}
```

Dans cet exemple fictif, l’entreprise confirme que son outil résume déjà les visites et que la saisie des échéances reste manuelle. Le résumé est écarté malgré ses quatre points. La seconde piste obtient trois points. Le lien avec la croissance dépend de la réaffectation du temps aux clients.

Règle validée de FR-012. Le script écarte les incompatibilités, les besoins couverts et tout zéro. Il maximise la somme sur quatre puis minimise le nombre de conditions indispensables non confirmées. Seulement en cas d’égalité stricte entre angles, le script compare une empreinte stable par angle calculée avec le parcours_id fourni par le système. Ne choisis jamais cet identifiant. Une répétition du même dossier conserve le même angle. Aucun quota ou historique des sélections ne participe au calcul. À égalité dans un même angle, présente la tâche la plus précise en premier. Les anciens candidats sans champs de compatibilité sont traités comme inconnus. Renseigne les deux champs pour toute nouvelle décision.

Un résultat null signifie qu’aucune piste ne tient. Une erreur d’entrée appelle une correction du format. Ne modifie aucune note pour obtenir un angle préféré. Si une preuve a été mal lue, consigne la correction factuelle et recalcule avant de rendre la décision.
