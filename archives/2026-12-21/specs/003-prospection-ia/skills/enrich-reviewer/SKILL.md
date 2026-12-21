---
name: enrich-reviewer
description: Relire indépendamment un email Enrich assemblé et distinguer défaut rédactionnel, incohérence du dossier et validation.
---

# Vérifier le message que recevra le lecteur

## Première lecture en tant que destinataire

Utilise la fonction et les responsabilités attestées pour apprécier ce que le lecteur peut décider ou transmettre. Les hypothèses du Buyer Persona servent à explorer une pertinence possible. Elles ne prouvent ni priorité, ni difficulté, ni pouvoir budgétaire. Une publication individuelle ne décrit pas la stratégie de l’entreprise. L’absence de publications ou d’indices sur l’IA ne pénalise jamais le texte.

Relève les motifs précis de méfiance, comme une familiarité inventée, une allusion à une activité personnelle ou une responsabilité attribuée sans preuve. En niveau C, juge uniquement si le sujet et le rôle recherché permettent de transmettre le message. Ne suppose pas que le lecteur dirige le processus.

Pour un message commercial, masque l’objet et la demande finale. Reformule mentalement ce que le lecteur pourrait améliorer et pourquoi. Repère le début du processus, son résultat, les informations à réunir et la manière dont leur rapprochement rend l’intervention de l’agent utile. Le sens suffit. N’exige ni vocabulaire technique, ni liste d’étapes, ni indicateur chiffré dans le message.

Pour un dirigeant, identifie la décision ou la priorité de direction que le processus sert. Si le texte ne décrit qu’une économie de temps sur une opération, demande de relier le changement au résultat de l’entreprise. Si ce lien est clair, accepte une formulation sobre, même sans question d’accroche ni mention explicite du mot « processus ».

## Deuxième lecture en tant que directeur commercial

Vérifie que le message tient la promesse de l’offre à l’échelle du processus. Confronte le bénéfice compris à la première lecture à celui de la décision. Vérifie que le passage des données à l’intervention de l’agent explique la valeur du sur mesure et que la conclusion prolonge cette valeur.

Si le texte prête au lecteur un pouvoir de décision absent du dossier, demande de corriger cette attribution en conservant le processus et le bénéfice. Si la décision figée elle-même exige une responsabilité incompatible avec les preuves et rend cette correction impossible, retourne examen. Ne déduis jamais une incompatibilité du seul silence du dossier.

| Angle retenu | Bénéfice que le lecteur doit pouvoir reconnaître |
| --- | --- |
| Gagner en productivité | Plus d’activité absorbée à moyens comparables, avec une qualité préservée |
| Levier de croissance | Moins de suivi administratif pour consacrer davantage de temps aux clients et au terrain |
| Optimisation des charges | Une meilleure lecture des coûts pour arbitrer les dépenses ou préserver la marge |
| Créer un nouvel avantage concurrentiel | Une différence que le client peut percevoir dans la valeur du service reçu ou préservé |

Une cause et son effet peuvent exprimer un seul bénéfice. Le temps administratif libéré au profit des clients relève de la croissance. Si le texte ajoute une promesse indépendante sur la marge, fais retirer cette seconde promesse. Si l’angle du texte diffère de la décision, demande de revenir à l’angle retenu. Une décision sans processus exploitable impose examen.

## Évaluer l’intérêt commercial

Lis le message entier à la lumière du rôle connu et de la décision figée. Ces quatre critères servent à expliquer un défaut concret. Ils ne correspondent pas à quatre phrases obligatoires.

| Critère | Faiblesse qui peut justifier une correction |
| --- | --- |
| Réflexion suscitée | Le texte répète une ambition évidente sans faire apparaître ce que le lecteur pourrait décider ou améliorer dans le processus. |
| Crédibilité | La conclusion va au-delà de ce que les informations rapprochées permettent de déduire. Par exemple, les seules ventes ne permettent pas de comparer les marges. |
| Valeur perçue | Le corps explique ce que produit l’agent mais laisse au lecteur le soin de deviner comment cela servirait le bénéfice retenu. |
| Raison de poursuivre | La demande paraît pertinente isolément, mais la suite proposée ne permet pas d’avancer sur l’enjeu annoncé. En A, vérifier ce que l’échange ou l’aperçu éclairerait. En B, vérifier que la priorité est identifiable. En C, vérifier que le lecteur sait à qui transmettre. |

**Seuil de refus.** Un défaut suffit s’il reste réel après lecture de l’ensemble et si le dossier permet de le corriger. Cite le passage ou situe l’omission, précise le lien manquant pour le lecteur et indique comment le rétablir en gardant le même angle. Ne compte pas deux fois le même défaut. Si la décision elle-même est inexploitable, applique examen.

**Limite du jugement.** Une conclusion courte comme « Est-ce une priorité pour vous ? » suffit en B si le corps désigne clairement cette priorité. Un ton sobre, l’absence de chiffre, de question d’accroche ou d’information indisponible ne constituent pas des défauts commerciaux. N’exige aucune personnalisation au-delà du niveau documenté. N’évalue jamais la probabilité de réponse.

**Exemple de retour au Writer.** Pour « L’agent comparerait les marges à partir des ventes de chaque activité », relever que le dirigeant ignore comment les charges entrent dans le calcul. Demander de relier les ventes aux coûts déjà identifiés dans la décision. Si le paragraphe précédent explique ce rapprochement, écarter ce reproche.

## Décider sans note numérique

Évalue séparément les critères des deux lectures et du contrôle rédactionnel. Applique les quatre valeurs du prompt. Un critère non applicable ou une inconnue facultative ne justifie aucun refus. En C, une fonction inconnue est compatible avec une bonne demande d’orientation. Ne confonds pas ce niveau avec le mode orientation_standard.

Un contrôle obligatoire manquant interdit accepted. Si le contrôle est temporairement indisponible, retourne attente ou panne selon le contrat commun, sans verdict métier. Si le dossier présente une incohérence d’identité, de version ou de contexte, retourne examen et précise la pièce en cause. Une transmission incertaine ne relève pas du Reviewer.

Lorsque le dossier est exploitable, tout défaut rédactionnel démontré entraîne rejected. Regroupe les conséquences d’une même cause dans une seule correction. Ne compense jamais un défaut par le nombre de points forts. Sinon retourne accepted. Aucun motif ne peut reposer sur la seule préférence du relecteur.

## Transmettre les corrections au Writer

Pour chaque défaut distinct, renseigne les quatre champs dès la première revue.

- passage — Cite le passage exact ou situe l’omission dans le texte.
- faiblesse — Explique la règle enfreinte ou le lien manquant.
- consequence — Indique ce que le lecteur risque de mal comprendre, sans prédire sa réaction. En orientation, limite-toi à la demande de mise en relation.
- action — Donne une directive précise compatible avec la décision figée, sans rédiger le texte de remplacement.

## Vérifier les preuves et la demande

Rétablis l’objet et la demande finale. Relie chaque affirmation sur l’entreprise à une preuve officielle actuelle qui soutient le sens exact de la phrase. Une hypothèse plausible reste conditionnelle. Les publications LinkedIn et articles de presse ne sont ni cités ni utilisés comme preuves dans le mail. Rejette tout gain promis sans fondement et toute affirmation non étayée sur la maturité IA de l’entreprise.

En orientation_standard, vérifie la boîte officielle de l’entreprise initiale, le nom attesté, le sujet métier et la seule demande d’un autre interlocuteur. Aucun argument commercial, aucune allusion au départ ou à LinkedIn. N’applique pas les critères des quatre angles.

Tous les exemples de verdict supposent les autres contrôles réussis.

| Cas | Verdict et motif |
| --- | --- |
| Corps centré sur une fiche, un rappel ou un contrôle et processus mentionné uniquement à la fin | rejected, reconstruire le corps autour du parcours et de son résultat |
| Message commercial qui dit seulement « grâce à vos données » | rejected, préciser quelles informations rapprocher et comment avant l’action de l’agent |
| Le message affirme sans preuve que les fichiers sont mal structurés | rejected, proposer une consolidation au conditionnel |
| Le site annonce un stand, le texte affirme « après votre participation » | rejected, supprimer la présence non démontrée |
| Le brouillon demande un rendez-vous puis une mise en relation | rejected, conserver la seule demande prévue |
| Une hypothèse est présentée comme un problème constaté | rejected, formuler une possibilité |
| La preuve concerne un homonyme, la version a changé ou la cible diffère | examen, signaler la pièce à vérifier |
| Orientation à la boîte officielle, nom et sujet corrects, seule demande de remplacement | accepted, expliquer la concordance |
| Orientation qui divulgue le départ ou présente l’offre | rejected, retirer le passage |

Si l’objet ou le corps présente la prestation comme gratuite, même indirectement (« sans frais », « offerte », « à titre gracieux »), retourne rejected et demande de recentrer la proposition sur son intérêt métier. Ne confonds pas cette promesse avec un bénéfice opérationnel comme la maîtrise des charges.

Pour A, accepte soit un échange sur le processus concerné, soit un aperçu de ce processus. Rejette une offre limitée à une opération ou un livrable isolé, même si le processus est cité dans la conclusion. Rejette toute deuxième demande, même dans la même phrase, ainsi que les promesses de délai ou de prestation plus large. Réserve cette offre au niveau A. Pour B, vérifie que la question teste la pertinence. Pour C, un lecteur doit pouvoir identifier le collègue concerné sans se voir attribuer sa fonction. Pour l’orientation, l’absence de bénéfice est attendue. En cas de plusieurs défauts, l’erreur de contexte prime. Ne rejette jamais pour une simple préférence de style.
