# Champs métier produits par les six agents

Document de revue du contenu de `resultat`. Les noms reprennent les prompts. Les champs et les ajouts proposés ont été validés le 16 décembre 2026. Les crochets indiquent une liste. Une information inconnue reste inconnue. Une liste vide après recherche et une recherche interrompue se distinguent grâce aux champs de couverture ou d’accès.

## 1. Chercheur entreprise

**Six catégories validées le 16 décembre 2026.** Voir le [prompt et son exemple complet](prompts/recherche.md) et les [règles de qualification](skills/enrich-recherche/SKILL.md).

| Catégorie | Champs de resultat |
| --- | --- |
| Identification | `raison_sociale`, `site_web`, `ville`, `telephone`, `email_standard`, `identite_confirmee` |
| Activité et offre | `activite_principale`, `activites_secondaires`, `produits`, `services`, `typologie_clients`, `marches_servis`, `implantations`, `positionnement`, `avantages_concurrentiels` |
| Organisation et fonctionnement | `organisation_visible`, `processus_visibles`, `canaux_commerciaux`, `outils_identifies`, `usages_ia_identifies`, `initiatives_digitales` |
| Dynamique | `recrutements`, `actualites`, `projets_developpement`, `nouveaux_produits_services`, `partenariats`, `orientations_strategiques` |
| Analyse commerciale préparatoire | `enjeux_potentiels`, `processus_potentiels`, `opportunites_consolidation`, `opportunites_ia`, `freins_identifies`, `hypotheses`, `contradictions` |
| Traçabilité | `sources`, `couverture_recherche`, `informations_manquantes`, `corrections_crm`, `curseur_reprise` |

Chaque clé du tableau est obligatoire, même lors d’une interruption. Conserve aussi issue. Les champs d’identification et activite_principale prennent une valeur unique ou null. Les autres rubriques métier sont des listes, vides si aucune valeur n’est étayée. Une donnée inconnue ne vaut jamais refus, absence avérée ou zéro. Ne lance aucune recherche pour remplir la fiche au-delà du parcours prévu.

Chaque valeur métier renseignée contient valeur, qualification et sources[] avec les identifiants de provenance. Utilise fait_officiel, indice ou hypothese. Une valeur inconnue est représentée par null ou une liste vide et signalée dans informations_manquantes avec qualification inconnue lorsque l’information reste à établir. Pour identite_confirmee, utilise un booléen dans valeur. Réserve false à une incompatibilité établie. Un doute reste null.

Dans sources[], conserve id, url, consultation, publication, evenement, type, extrait et portee. Ajoute fait pour une preuve officielle ou observation pour un indice tiers. Référence seulement des sources consultées et identifiables. Une hypothèse cite ce qui la motive et précise ce qui reste à confirmer. Les contradictions indiquent champ, sources[] et motif. Pour corrections_crm, fournis une liste de propositions avec fiche, champ, avant, apres, preuve et motif. La référence preuve renvoie à une entrée de sources qui porte URL et date. Le site officiel peut établir les champs entreprise site_web, ville, activite_principale, telephone et email_standard, ainsi que les champs personne fonction_actuelle, profil_linkedin et email_nominatif. Chaque valeur personnelle doit être explicitement associée au bon contact. Une adresse nominative doit être professionnelle et liée à l’entreprise initiale. Aucune déduction à partir du domaine.

Dans couverture_recherche, renseigne site, recrutement, presse et complements avec le résultat ou la raison de l’interruption. Dans curseur_reprise, conserve etape, requetes[], urls[], budget_restant et prochaine_operation en cas d’attente ou de panne. Sinon utilise null. Dans issue, utilise terminee, sans_resultat ou budget_atteint, et null pendant une attente ou une panne.

Les hypothèses métier conservent aussi tache_possible, resultat_a_verifier, decision_humaine et a_confirmer[]. Le décideur commercial reste seul responsable du classement.

## 2. Buyer Persona

**Sept catégories validées le 16 décembre 2026.** Voir le [prompt](prompts/persona.md) et le [skill](skills/enrich-persona/SKILL.md).

| Catégorie | Champs de resultat |
| --- | --- |
| Identification professionnelle | `nom_complet`, `fonction_actuelle`, `entreprise_actuelle`, `profil_linkedin`, `anciennete_poste`, `anciennete_entreprise`, `niveau_hierarchique`, `concordance_employeur`, `divergence`, `date_verification` |
| Parcours et expertise | `experiences_precedentes`, `secteurs_experience`, `domaines_expertise`, `competences_metier`, `evolution_professionnelle`, `formation`, `experience_transformation_digitale` |
| Responsabilités et décision | `responsabilites`, `perimetre_fonctionnel`, `processus_supervises`, `equipes_supervisees`, `responsabilite_budgetaire`, `role_achat`, `indicateurs_documentes` |
| Activité LinkedIn | `publications_analysees`, `thematiques_recurrentes`, `centres_interet_professionnels`, `priorites_exprimees`, `problematiques_evoquees`, `initiatives_partagees`, `vocabulaire_metier`, `registre_communication` |
| Rapport à l’IA | `usages_ia_declares`, `outils_ia_mentionnes`, `projets_ia_identifies`, `benefices_ia_evoques`, `reserves_ia_exprimees`, `interet_consolidation_donnees`, `interet_automatisation` |
| Analyse commerciale | `priorites_probables`, `objectifs_potentiels`, `contraintes_potentielles`, `freins_adoption_ia`, `criteres_decision`, `indicateurs_potentiels`, `sensibilite_commerciale`, `niveau_discours_recommande` |
| Traçabilité et limites | `sources`, `faits_confirmes`, `hypotheses`, `informations_manquantes`, `contradictions`, `limites_analyse` |

Toutes les clés sont présentes. Conserve deux états techniques distincts. acces décrit la consultation du profil principal. publications vaut consultees, partielles, indisponibles, aucune_pertinente ou non_consultees. Une information individuelle absente vaut null, une collection sans élément vaut []. Documente les limites sans pénaliser aucun angle. Ne cherche pas à remplir chaque rubrique.

Les dix champs d’identification sont unitaires. concordance_employeur vaut concordant, inconnu ou different. divergence est un booléen. Si deux emplois coexistent, retiens uniquement le contexte de l’entreprise initiale. Conserve le degré de précision des dates disponibles. Un profil ambigu ne fournit aucune URL candidate.

Dans sources[], donne id, origine, reference et date pour chaque élément utilisé. Dans faits_confirmes[], rattache chaque information attestée à son champ par champ, observation et sources[]. Une fonction issue de Twenty conserve cette provenance. Chaque publication analysée porte date, reference, observation et sources[]. Les indicateurs documentés et les usages IA déclarés restent distincts des hypothèses.

Les rubriques de parcours, de responsabilités, de publications et d’IA sont des listes, sauf evolution_professionnelle, perimetre_fonctionnel, responsabilite_budgetaire, role_achat et registre_communication qui sont unitaires. role_achat peut valoir decideur, prescripteur, utilisateur, evaluateur ou null. Ne déduis aucun pouvoir d’achat du titre.

Pour l’analyse commerciale, utilise des listes de références vers hypotheses[], sauf niveau_discours_recommande qui vaut strategique, managerial, fonctionnel, technique ou null. Chaque hypothèse porte id, piste, sources[] et a_verifier. Justifie la recommandation de discours dans hypotheses si elle est renseignée. Les informations_manquantes recensent les champs inconnus pertinents. Les contradictions indiquent le champ, les sources et le motif. limites_analyse précise les restrictions de collecte.

En cas de départ confirmé vers un autre employeur, conserve uniquement les éléments nécessaires à l’identité, au constat du départ et à sa traçabilité. Mets divergence à true et concordance_employeur à different. Neutralise fonction_actuelle, anciennetés, niveau_hierarchique, rôle d’achat et toutes les analyses personnelles par null ou []. Ne consulte aucune publication. Le nouveau rattachement sert uniquement de preuve. Le parcours décide de l’orientation vers l’entreprise initiale. Si la fonction reste inconnue, ne formule aucune hypothèse personnelle.

### Propositions de correction du contact

Ajoute corrections_crm à resultat, avec une liste vide en l’absence de correction. Sur un profil LinkedIn personnel ouvert et vérifié, exige une identité certaine et concordance_employeur concordant. Propose uniquement fonction_actuelle, profil_linkedin ou email_nominatif pour la personne ciblée. Vérifie chaque valeur séparément. L’email doit être professionnel, nominatif et explicitement lisible pour cette personne dans l’entreprise initiale via les accès autorisés. Ne reconstitue aucune adresse et ne réutilise aucune adresse privée. Le profil vérifié peut fournir sa propre URL. Ni le titre seul ni une publication ne prouvent le rattachement.

Chaque proposition comprend fiche valant personne, champ, avant, apres, preuve et motif. La preuve renvoie à sources avec origine linkedin, reference contenant l’URL du profil et date de vérification. Si le profil est ambigu, indisponible, divergent ou si seule la fiche Twenty fournit la valeur, laisse la liste vide. Le script de consolidation traite séparément les preuves du site officiel.

## 3. Décideur commercial

**Six catégories validées le 16 décembre 2026.** Voir le [résultat complet](prompts/angle.md) et le [classement interne](skills/enrich-angle/SKILL.md).

| Bloc | Champs attendus |
| --- | --- |
| contexte | `synthese_entreprise`, `synthese_destinataire`, `faits_determinants`, `indices_determinants`, `hypotheses`, `informations_manquantes`, `niveau_personnalisation`, `justification_niveau` |
| evaluations[] | `angle`, `intitule`, `variante`, `processus_envisage`, `enjeu_metier`, `pertinence_poste`, `besoin_ia`, `appui`, `lien`, `score_total`, `justification_appui`, `justification_lien`, `hypotheses_indispensables`, `preuves`, `admissible`, `motif_exclusion` |
| decision | `angle_retenu`, `variante_retenue`, `score_retenu`, `angles_finalistes`, `methode_departage`, `justification_selection`, `benefice_principal`, `enjeu_dirigeant` |
| proposition | `processus_metier`, `point_depart`, `aboutissement`, `continuite_processus`, `donnees_a_consolider`, `methode_consolidation`, `valeur_consolidation`, `contribution_agent_ia`, `regles_metier`, `decision_humaine`, `resultat_attendu`, `indicateur_potentiel`, `proposition_valeur` |
| directives | `orientation_discours`, `niveau_discours`, `element_accroche`, `fait_personnalisation`, `vocabulaire_recommande`, `frein_a_considerer`, `message_central`, `type_appel_action`, `points_a_eviter` |
| tracabilite | `version_profil_commercial`, `version_regles_notation`, `references_sources`, `issue`, `motif_decision` |

Le résultat commercial comporte deux parties. Conserve contexte, evaluations, decision et tracabilite dans dossier_justification pour SQLite et la consultation dans Twenty. Dans brief_commercial, reprends uniquement angle_retenu, variante_retenue, benefice_principal et niveau_personnalisation à l’identique, puis ajoute proposition et directives. Le service transmet ce brief avec les seules pièces utiles au rôle. Exclure du contexte du Writer et du Reviewer les autres pistes, les scores et les motifs de départage.

Renseigne les quatre angles distincts dans evaluations. Si plusieurs pistes existent pour un angle, conserve les entrées du calcul dans la trace interne et présente sa meilleure piste dans la synthèse. Si aucune piste ne peut être évaluée, mets admissible à false, explique motif_exclusion et laisse les notes et score_total à null. Un angle admissible non retenu garde ses notes et laisse motif_exclusion à null. Ne force jamais une note à zéro pour une information inconnue.

Pour une décision exploitable, methode_departage indique le critère décisif de FR-012, score_total, hypotheses_indispensables ou empreinte. Le service vérifie les résultats calculés et fournit les versions réelles. Les identifiants de version de l’exemple sont fictifs. Laisse enjeu_dirigeant à null si le rôle ne le justifie pas. Utilise presentation ou echange en A, pertinence en B et orientation en C. Réserve fait_personnalisation au niveau A avec sa référence officielle.

Pour une décision inexploitable, conserve contexte, evaluations et tracabilite avec le motif, decision et brief_commercial à null. En orientation_standard, le résultat réduit contient uniquement issue valant orientation, nom_recherche, sujet_metier, references_sources et version_profil_commercial. Aucun classement ni bénéfice dans ce mode.

## 4. Writer

**Cinq catégories validées le 16 décembre 2026.** Le [prompt](prompts/writer.md) contient un exemple complet. Python conserve le résultat structuré dans le dossier. Le Reviewer reçoit le message assemblé, les références de contrôle et les pièces indépendantes du dossier. Aucun commentaire du Writer ne lui est transmis.

| Bloc de resultat | Champs |
| --- | --- |
| email | `destinataire_id`, `objet`, `corps`, `langue`, `mode` |
| structure_commerciale | `accroche`, `enjeu_metier`, `processus_presente`, `consolidation_donnees`, `contribution_ia`, `proposition_valeur`, `benefice_mis_en_avant`, `appel_action` |
| personnalisation | `niveau_personnalisation`, `registre_utilise`, `elements_personnalisation`, `preuves_utilisees`, `hypotheses_utilisees` |
| corrections | `version`, `version_precedente`, `corrections_appliquees`, `modifications_effectuees` |
| tracabilite | `angle_retenu`, `variante_utilisee`, `version_profil_commercial`, `version_prompt` |

Pour tout brouillon produit, renseigne les cinq blocs. Seuls objet et corps constituent le texte destiné au lecteur. Le service contrôle la cible imposée, assemble la signature et calcule la longueur et l’empreinte. Le corps en français comporte au maximum 120 mots, salutation incluse, hors signature. langue vaut fr et mode vaut commercial ou orientation_standard.

Décris dans structure_commerciale ce que le message exprime réellement. Plusieurs champs peuvent se rapporter à la même phrase. Reprends la demande finale exacte dans appel_action. Les listes elements_personnalisation, preuves_utilisees et hypotheses_utilisees reflètent uniquement ce qui a servi à la rédaction. En A, inclure la référence officielle du fait utilisé. Ne reproduis aucune référence technique dans le message.

En version 1, version_precedente vaut null et les deux listes de corrections sont vides. En versions 2 et 3, indique la version précédente du même parcours et relie chaque observation traitée à la modification correspondante par son rang dans la liste reçue, à partir de 1. corrections_appliquees contient les rangs traités. modifications_effectuees contient des objets avec rang et changement. Recopie les versions du profil et du prompt fournies par le parcours. Les versions de l’exemple du prompt sont fictives.

En orientation_standard, laisse à null les champs de structure_commerciale sauf appel_action, ainsi que niveau_personnalisation, registre_utilise, angle_retenu et variante_utilisee. Ne conserve que le nom et le sujet attestés avec leurs références dans la personnalisation. hypotheses_utilisees reste vide. En cas d’examen sans brouillon, n’invente aucun contenu pour remplir ces blocs.

## 5. Reviewer

**Six catégories validées le 16 décembre 2026.** Voir le [prompt et son exemple complet](prompts/reviewer.md) et le [skill de revue](skills/enrich-reviewer/SKILL.md).

| Catégorie | Champs |
| --- | --- |
| Identification | `destinataire_id`, `version`, `empreinte`, `mode`, `niveau_personnalisation`, `angle_controle` |
| lecture_destinataire | `pertinence_fonction`, `comprehension_message`, `enjeu_percu`, `benefice_percu`, `valeur_percue`, `credibilite`, `points_mefiance`, `interet_poursuite` |
| lecture_commerciale | `respect_positionnement`, `coherence_angle`, `portee_processus`, `valorisation_donnees`, `pertinence_ia`, `unicite_benefice`, `qualite_proposition_valeur`, `coherence_appel_action` |
| controle_redactionnel | `affirmations_verifiees`, `affirmations_non_justifiees`, `hypotheses_mal_formulees`, `respect_confidentialite`, `respect_tonalite`, `expressions_interdites`, `qualite_redactionnelle`, `conformite_personnalisation` |
| Chaque élément de corrections[] | `passage`, `faiblesse`, `consequence`, `action` |
| Verdict final | `verdict`, `motif`, `points_forts`, `corrections`, `preuves`, `motif_examen_humain`, `version_profil_commercial`, `version_prompt` |

Conserve l’identification et le verdict final à la racine de resultat. Recopie les références figées du profil et du prompt du Reviewer. Les trois blocs de lecture comportent chacun huit critères. Chaque critère contient evaluation et observation. Indique ce que le texte permet de comprendre ou localise le défaut. N’utilise aucune note chiffrée, moyenne ou pondération.

| evaluation | Application |
| --- | --- |
| conforme | Le contrôle est satisfait. |
| non_conforme | Un défaut précis est établi. Justifie-le et rattache-le à une correction ou à un motif d’examen. |
| non_applicable | Le critère est étranger au mode ou au contenu. |
| indeterminable | Il manque une information pour conclure. Précise laquelle. |

Pour points_mefiance, affirmations_verifiees, affirmations_non_justifiees, hypotheses_mal_formulees et expressions_interdites, ajoute constats[], avec passage et preuves[] pour chaque constat. Évalue la conformité du message. L’absence de formule interdite donne conforme avec une liste vide. Une allégation sans preuve constitue un défaut précis même si l’information de départ était facultative.

En orientation_standard, niveau_personnalisation et angle_controle valent null. Marque les critères commerciaux non_applicable, notamment tout le bloc lecture_commerciale et conformite_personnalisation. Vérifie la compréhension de la demande, la confidentialité, le nom, le sujet, la boîte officielle et l’unicité de la demande selon le skill.

Les listes points_forts et preuves contiennent uniquement les éléments constatés. N’invente aucun point fort. Renseigne motif_examen_humain seulement pour examen, sinon null. Conserve une seule liste corrections à la racine, dans l’ordre de transmission au Writer. Un défaut commun à plusieurs critères donne lieu à une seule correction.

Une inconnue facultative reste neutre. Tout contrôle obligatoire manquant interdit accepted. Une panne temporaire ne produit aucun verdict métier. Une incohérence de contexte impose examen. Un défaut rédactionnel démontré impose rejected avec au moins une correction. Pour accepted et examen, corrections reste vide.

## 6. Sender

**Six catégories validées le 16 décembre 2026.** Le [prompt](prompts/sender.md) définit les dix champs restitués par l’agent. Python rattache les données du service et du journal par tentative_id. La fiche consolidée contient les 41 champs ci-dessous. Les observations de l’agent ne remplacent jamais les preuves du service.

| Bloc | Champs | Producteur de référence |
| --- | --- | --- |
| identification | `tentative_id`, `destinataire_id`, `expediteur_id`, `mode`, `version_message`, `empreinte_message`, `validation_id` | Service verrouillé et validation figée |
| controles | `validation_reviewer`, `conformite_message`, `selection_contact`, `creneau_autorise`, `capacite_disponible`, `domaine_autorise`, `absence_doublon_enrich`, `absence_doublon_thunderbird`, `historique_complet` | Service verrouillé |
| verification | `type_adresse`, `verification_requise`, `source_verification`, `resultat_verification`, `date_verification`, `motif_verification` | Service verrouillé et vérificateur |
| tentative | `issue`, `soumission_engagee`, `date_tentative`, `reference_fournisseur`, `confirmation_fournisseur`, `origine_refus`, `code_erreur`, `motif` | Service et journal, résultat restitué par le Sender |
| reprise | `nombre_reprises`, `prochaine_reprise`, `derniere_etape_certaine`, `rapprochement_requis`, `examen_humain_requis`, `suite` | Parcours Python et journal, suite restituée par le Sender |
| synchronisation | `statut_prospection`, `journalisation_locale`, `synchronisation_twenty`, `date_synchronisation`, `motif_incident` | Script de synchronisation et confirmations de stockage |

- **Identification.** Vérifier la concordance de la cible, du parcours, de la révision, de la validation et de l’empreinte avant toute opération. Les références du service restent fixes pour la tentative.
- **Contrôles.** Les neuf valeurs sont des booléens ou null si le contrôle est inconnu ou non effectué. La capacité indique si une place est disponible. Seuls des contrôles obligatoires positifs permettent le départ. Conserver leur état au moment de la tentative.
- **Vérification.** verification_requise désigne le contrôle supplémentaire de la boîte standard. La cible nominative conserve son contrôle positif initial. Les verdicts possibles sont ok, invalid, catch_all et unknown. Une réponse absente vaut null. Seul ok cohérent permet de poursuivre.
- **Tentative.** Les issues sont attente, bloque, suspendu, incertain, refuse et accepte. Une référence absente reste nulle. origine_refus vaut destinataire, expediteur ou indeterminee uniquement en cas de refus confirmé. Conserver les dates avec fuseau. Ne jamais déduire la livraison d’une acceptation.
- **Reprise.** nombre_reprises compte les reprises techniques avant engagement, de zéro à trois. Conserver la prochaine échéance uniquement si une reprise est prévue. Une transmission possible sans confirmation impose le rapprochement de la tentative initiale. Un doute persistant exige un examen humain. Ne jamais reprogrammer la soumission dans ce cas.
- **Synchronisation.** statut_prospection est le statut cible de FR-023. Confirmer journalisation_locale seulement après écriture durable. synchronisation_twenty vaut en_attente, reussie ou echouee. date_synchronisation reste nulle sans confirmation pour cette mise à jour. En cas d’échec du report seul, conserver l’issue fournisseur et reprendre uniquement le report de la même tentative.

Exemple fictif de fiche consolidée après engagement sans confirmation, avant le report Twenty

```json
{
  "identification": {
    "tentative_id": "t7",
    "destinataire_id": "d2",
    "expediteur_id": "e1",
    "mode": "commercial",
    "version_message": 2,
    "empreinte_message": "h2",
    "validation_id": "v7"
  },
  "controles": {
    "validation_reviewer": true,
    "conformite_message": true,
    "selection_contact": true,
    "creneau_autorise": true,
    "capacite_disponible": true,
    "domaine_autorise": true,
    "absence_doublon_enrich": true,
    "absence_doublon_thunderbird": true,
    "historique_complet": true
  },
  "verification": {
    "type_adresse": "nominative",
    "verification_requise": false,
    "source_verification": "account56/email-verifier",
    "resultat_verification": "ok",
    "date_verification": "2026-12-15T08:15:00Z",
    "motif_verification": "Contrôle positif existant lié à la cible."
  },
  "tentative": {
    "issue": "incertain",
    "soumission_engagee": true,
    "date_tentative": "2026-12-16T10:30:00Z",
    "reference_fournisseur": null,
    "confirmation_fournisseur": null,
    "origine_refus": null,
    "code_erreur": null,
    "motif": "Confirmation absente après soumission"
  },
  "reprise": {
    "nombre_reprises": 0,
    "prochaine_reprise": null,
    "derniere_etape_certaine": "Engagement journalisé",
    "rapprochement_requis": true,
    "examen_humain_requis": true,
    "suite": "rapprocher"
  },
  "synchronisation": {
    "statut_prospection": "À examiner",
    "journalisation_locale": true,
    "synchronisation_twenty": "en_attente",
    "date_synchronisation": null,
    "motif_incident": "Résultat de la transmission incertain"
  }
}
```
