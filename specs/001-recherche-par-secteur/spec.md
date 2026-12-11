# Feature Specification: Recherche par secteur

**Feature Branch**: Aucune branche créée
**Created**: 2026-12-10
**Status**: Draft
**Input**: Créer « Recherche par secteur », une Twenty App de recherche de contacts, d’import dans le CRM et de suivi des campagnes.

## Clarifications

### Session 2026-12-10

- Q: Sous quelle forme intégrer « Recherche par secteur » à Twenty ? → A: Une Twenty App installable dans l’espace de travail Twenty.
- Q: Que doit afficher l’entrée « Recherche par secteur » dans la barre latérale de Twenty ? → A: La liste des campagnes, avec un bouton « Nouvelle campagne » qui ouvre le formulaire.
- Q: Qui doit pouvoir consulter une campagne créée par un autre utilisateur dans la Twenty App ? → A: La version initiale est destinée à un seul utilisateur. Son historique contient toutes ses campagnes et suit les droits de son compte Twenty.
- Q: Quel nombre de contacts le formulaire doit-il proposer par défaut pour une nouvelle campagne ? → A: 100 contacts, avec un nombre modifiable avant le lancement.
- Q: Quels indicateurs doivent mesurer la qualité d’une campagne et quels contacts doivent être importés ? → A: Afficher le taux de bons contacts, le taux de validation des e-mails, les bons contacts avec LinkedIn, la couverture des champs et le bilan d’import. Seuls les contacts dont le verdict est `result = "ok"` sont admissibles à l’import.
- Q: As-tu déjà un service que Twenty peut appeler pour démarrer un graphe Zeroshot ? → A: Inclure dans le projet un service qui reçoit la demande de Twenty et lance le graphe Zeroshot en arrière-plan.
- Q: Que doit faire le service si tu lances une deuxième campagne pendant que la première tourne ? → A: Mettre la deuxième campagne en attente et la démarrer automatiquement à la fin de la première.
- Q: Combien de temps veux-tu conserver le JSON brut reçu d’Apify pour chaque campagne ? → A: Le conserver 30 jours, puis le supprimer automatiquement.
- Q: Si un contact validé existe déjà dans Twenty avec le même e-mail, veux-tu que la campagne complète sa fiche ? → A: Compter le contact comme déjà présent et conserver sa fiche telle quelle.
- Q: Combien de temps une campagne peut-elle rester « En cours » avant que le service la marque en échec et passe à la suivante ? → A: Deux heures par défaut à compter du démarrage du graphe, avec un délai réglable dans la configuration du service.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Configurer et lancer une recherche (Priority: P1)

Un utilisateur habilité ouvre « Recherche par secteur » depuis la barre latérale de Twenty. Dans la liste des campagnes, il sélectionne « Nouvelle campagne », règle ses filtres et lance une campagne nommée.

**Why this priority**: La recherche doit pouvoir être lancée depuis le CRM sans préparation manuelle des données.

**Independent Test**: Lancer une recherche avec un fournisseur simulé et vérifier la réception des critères ainsi que l’ouverture de la fiche de campagne.

**Acceptance Scenarios**:

1. L’entrée « Recherche par secteur » ouvre la liste des campagnes, y compris si elle est vide. Le bouton « Nouvelle campagne » ouvre le formulaire avec 100 contacts préremplis. Le nombre reste modifiable. Avec des critères valides, « Lancer la campagne » soumet les critères et ouvre la fiche créée. Un double clic sur la même soumission crée une seule campagne et déclenche une seule exécution. La fiche est accessible pendant le traitement, y compris après avoir quitté le formulaire.
2. Si un nombre ou une borne de revenu est invalide, le formulaire conserve les valeurs, indique les champs à corriger et bloque le lancement.
3. Au clavier, l’utilisateur peut parcourir les filtres, distinguer les inclusions des exclusions, identifier l’action principale et obtenir une confirmation du lancement.
4. Le compte Twenty configuré peut lancer une campagne et retrouver sa fiche dans l’historique. Une session sans les droits requis ne peut ni la consulter ni lancer de recherche.
5. Si l’appel au service expire ou si sa réponse est perdue, Twenty ouvre la fiche avec l’état « Admission à confirmer ». Depuis cette fiche, l’utilisateur peut réessayer avec le même UUID et les mêmes critères, y compris après avoir quitté la page. Si le service confirme l’admission, la fiche affiche l’état de la campagne enregistré par le service. Si le service confirme le refus avant admission, aucun traitement ne démarre pour cette tentative et la fiche ouverte affiche « Échec au lancement ». Si l’utilisateur rouvre la fiche avant publication du refus, il voit « Admission à confirmer » et peut réessayer. Après publication, il retrouve « Échec au lancement ». Si un rejeu a été admis entre-temps, la livraison tardive du refus préserve l’état de cette admission.
6. Un nouvel envoi avec le même UUID et des critères différents reçoit un conflit. La fiche admise et son exécution restent intactes.
7. Lorsqu’une campagne tourne, une nouvelle campagne acceptée apparaît « En attente ». Elle démarre sans autre action lorsque le service libère le créneau de la campagne qui la précède, y compris en cas d’échec.
8. Si aucun démarrage n’est confirmé à l’échéance de démarrage, la fiche affiche l’échec au démarrage. La campagne suivante démarre une fois la soumission précédente écartée ou son run arrêté, y compris après redémarrage du service.
9. Si le graphe dépasse le délai configuré, la fiche passe en échec pour délai dépassé, indique que la réconciliation est en cours et conserve les résultats confirmés. L’exécution expirée ne peut plus engager d’écriture. Si la réconciliation traverse un redémarrage, la campagne suivante reste « En attente » et sa fiche en indique le motif. Elle démarre automatiquement après confirmation de l’arrêt et résolution des écritures déjà engagées.

### User Story 2 - Importer les contacts et les entreprises (Priority: P1)

Après le lancement, l’utilisateur retrouve dans Twenty les contacts qui ont franchi les filtres de la campagne, liés à leur entreprise quand elle est identifiable.

**Why this priority**: L’import transforme les résultats de recherche en fiches utilisables dans le CRM.

**Independent Test**: Fournir un lot de contacts et de verdicts simulés, puis comparer les fiches et relations créées avec les résultats attendus.

**Acceptance Scenarios**:

1. Avec des valeurs `email` absentes, nulles, vides ou composées d’espaces, ces lignes sont écartées avant la vérification. Une valeur présente dans `personal_email` ne remplace pas `email`.
2. Avec un résultat de vérification `ok` et un résultat `catch_all` dont `subresult` vaut `ok`, la première ligne est admissible et la deuxième est écartée.
3. Lorsqu’un verdict manque, la ligne concernée reste hors import et est comptée comme non vérifiée. Si la vérification entière échoue, la fiche signale l’échec et l’import est bloqué.
4. Deux nouveaux contacts appartenant à la même entreprise identifiée sont liés à une seule fiche entreprise. Un contact dont l’e-mail correspond à une fiche existante est compté comme déjà présent. Ses champs et sa relation d’entreprise restent inchangés, même si les résultats de la campagne contiennent de nouvelles valeurs. Rejouer un import partiel ne crée aucun doublon.
5. Si le CRM refuse une fiche, le bilan distingue les créations confirmées des échecs et conserve les liens vers les fiches importées avec succès.
6. Une réponse simulée est archivée intégralement. En comparant l’archive, le jeu importable et les fiches créées, le test vérifie que le filtrage préserve l’archive et que tous les champs prévus du contact et de l’entreprise sont conservés lorsqu’ils sont présents.

### User Story 3 - Consulter l’historique et les résultats (Priority: P2)

L’utilisateur consulte l’historique dans la liste des campagnes. Chaque ligne ouvre la fiche de la campagne, avec ses critères, son état et ses résultats.

**Why this priority**: L’utilisateur peut savoir quels contacts ont réellement été ajoutés et retrouver les résultats de chaque recherche.

**Independent Test**: Ouvrir directement des fiches de campagnes en cours, terminées, sans résultat et en échec, puis comparer leurs compteurs avec leurs données de référence.

**Acceptance Scenarios**:

1. Après avoir quitté et rouvert le module, l’utilisateur retrouve chaque campagne par sa fiche, avec son nom, sa date de lancement, ses critères effectifs et son dernier état.
2. Si trois contacts sont créés, que deux d’entre eux disposent d’un profil LinkedIn et qu’un autre contact existe déjà, la fiche affiche trois créations, deux créations avec LinkedIn et un contact déjà présent.
3. Sur 10 lignes reçues, 8 sont soumises à vérification. Si 4 sont validées, dont 3 avec LinkedIn, la fiche affiche 40 % de bons contacts, 50 % de validation et 3 sur 4 bons contacts avec LinkedIn. Les quatre autres lignes soumises apparaissent dans leurs catégories respectives, dont celle des verdicts manquants le cas échéant.
4. Une campagne sans résultat se termine avec des compteurs à zéro. Les taux sans dénominateur affichent « Non calculable ». En cas d’échec, la fiche indique l’étape concernée et les résultats déjà confirmés.
5. À l’expiration des 30 jours de conservation du JSON brut, le fichier est supprimé automatiquement. La fiche, ses compteurs et les liens vers les contacts créés restent consultables.

### Edge Cases

- Deux campagnes du même nom gardent des pages et des archives distinctes. Une saisie contenant des caractères de chemin n’altère pas l’emplacement prévu pour l’archive.
- Un résultat de vérification est rapproché par adresse e-mail même si l’ordre des lignes change. Un verdict manquant, vide ou ambigu est compté comme non vérifié.
- Une campagne dont toutes les lignes sont écartées conserve son historique et affiche zéro création. Quand il ne reste aucune adresse, la vérification externe est sautée.
- Les champs facultatifs nuls restent vides dans le CRM. En l’absence de données suffisantes pour identifier une entreprise, le contact peut être importé sans association.
- Une recherche ou une vérification interrompue conserve l’historique des étapes confirmées. Une interruption après des écritures CRM est distinguée d’un traitement entièrement réussi. Pendant la réconciliation d’une campagne expirée, seules les écritures engagées avant révocation peuvent encore être confirmées. La campagne reste en échec et son bilan devient définitif à la clôture de la réconciliation.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** — « Recherche par secteur » doit être installable comme Twenty App dans l’espace de travail cible, être accessible dans Twenty et exposer les 20 champs du schéma fourni, avec leurs types, choix et valeurs par défaut déclarées, avec un volume initial défini par FR-002. Le formulaire organise les champs par recherche, contact, localisation et entreprise. Les filtres d’inclusion et d’exclusion ont des libellés distincts.
- **FR-002** — L’action principale « Lancer la campagne » doit être identifiable, utilisable au clavier et accompagnée d’un retour de validation ou de lancement. Les champs ont des libellés visibles, le focus reste visible et les erreurs sont affichées près des champs concernés. Le volume est prérempli à 100 pour chaque nouvelle campagne et peut être modifié. Il doit être un entier positif. Une borne minimale de revenu doit être inférieure ou égale à la borne maximale lorsqu’elles sont toutes deux renseignées.
- **FR-003** — Une soumission valide doit générer la demande de recherche selon les clés, types et conventions du modèle fourni, à partir des critères effectifs du formulaire. Le système doit créer une campagne unique par soumission et enregistrer ses critères. La prise en charge est confirmée lorsque la demande est enregistrée pour exécution en arrière-plan. Une réponse indéterminée laisse la soumission « Admission à confirmer » dans Twenty et permet de rejouer les mêmes critères avec le même UUID. L’état « En attente » commence après l’admission durable. Le service démarre une seule campagne à la fois. Il met les demandes supplémentaires en attente et les démarre automatiquement dans l’ordre de prise en charge dès que le créneau de l’exécution précédente est libéré selon FR-009. L’identifiant de campagne permet de rattacher le lancement et le bilan à cette même fiche. Dans un même espace de travail, le même UUID et les mêmes critères canoniques retrouvent l’admission existante. Un envoi avec le même UUID et des critères canoniques différents est refusé sans modifier la campagne existante. Un UUID distinct crée une campagne distincte, même avec des critères identiques.
- **FR-004** — Pour chaque campagne, le système doit archiver l’intégralité des résultats bruts sous le nom de la campagne et rendre chaque ligne disponible pour le traitement suivant. Le contenu de l’archive doit correspondre à la réponse reçue, avant tout filtrage. Le fichier est conservé 30 jours à partir de son archivage, y compris si la campagne échoue après cette étape, puis supprimé automatiquement. L’expiration du fichier laisse accessibles la fiche de campagne, ses critères, ses compteurs et ses références de contacts.
- **FR-005** — Le système doit écarter avant toute vérification les lignes dont le champ `email` est absent, nul, vide ou uniquement composé d’espaces.
- **FR-006** — Le système doit vérifier les adresses restantes, associer chaque verdict à l’adresse qui lui correspond et conserver les huit champs de vérification exigés avant filtrage. Seules les lignes avec `result = "ok"` sont admissibles à l’import. Les lignes `catch_all`, `unknown`, `invalid` et tout autre verdict différent de `ok` sont exclues. Le rapprochement se fait par adresse principale normalisée. En l’absence de réponse, si une réponse a un champ `result` absent, nul ou blanc, ou si les valeurs de `result` divergent, chaque ligne source concernée est comptée comme non vérifiée et exclue. Si toutes les réponses portent la même valeur exploitable de `result`, celle-ci s’applique à chaque ligne source, même si un champ auxiliaire comme `subresult` diffère.
- **FR-007** — Le système doit dédupliquer les lignes admissibles par adresse e-mail principale normalisée et appliquer FR-008 aux fiches Twenty existantes. Pour chaque adresse, la première ligne admissible dans l’ordre source fournit les valeurs de la fiche et les données servant à identifier son entreprise. Chaque ligne admissible suivante pour la même adresse compte comme doublon de lot. Un rejeu sélectionne la même ligne. Pour chaque identité admissible et nouvelle, il doit créer une seule fiche contact, renseigner les champs prévus au contrat CRM et conserver les valeurs manquantes comme telles. Si l’entreprise est identifiable, il doit créer ou réutiliser sa fiche et y relier le contact.
- **FR-008** — Le système doit reconnaître les doublons dans une campagne, dans le CRM et lors d’une reprise. Un contact admissible dont l’adresse e-mail principale normalisée correspond à une fiche Twenty existante est compté comme déjà présent, séparément des contacts créés. La campagne ne modifie ni les champs ni la relation d’entreprise de cette fiche et ne crée pas d’entreprise pour ce seul contact. Le statut d’une écriture incertaine doit être vérifié avant de retenter une création.
- **FR-009** — L’entrée « Recherche par secteur » dans la barre latérale de Twenty doit ouvrir la liste des campagnes. Le bouton « Nouvelle campagne » doit être visible dans la liste, même vide, et ouvrir le formulaire. Chaque ligne ouvre une page propre à la campagne, consultable après la fin du traitement, avec le nom, la date de lancement, les critères, l’état, les compteurs et les liens vers les contacts créés. Les états visibles incluent « Admission à confirmer » avant confirmation d’admission, puis les états du service « En attente », « En cours », « Terminée », « Terminée avec erreurs d’import » et « En échec ». Un échec indique l’étape concernée. La fiche est accessible dès le lancement. Le service applique deux délais configurables, hors attente FIFO. Le premier est de cinq minutes par défaut à partir de la réservation du créneau pour confirmer le démarrage du graphe. Le second est de deux heures par défaut à partir du démarrage effectif du graphe. Si le démarrage n’est pas confirmé à la première échéance, le service marque la campagne en échec au démarrage et ne soumet plus de demande pour cette campagne. Si le délai d’exécution expire, le service marque la campagne en échec pour délai dépassé. Dans les deux cas, il révoque l’autorisation d’engager de nouvelles écritures, vérifie qu’aucun run ne peut encore démarrer ou arrête celui qui existe, puis règle les écritures déjà engagées avant de clore le bilan et de libérer le créneau. Pendant cette période, la fiche affiche « En échec — réconciliation en cours » avec l’étape concernée. Les campagnes suivantes restent « En attente » et leur fiche indique que la réconciliation précédente retient le créneau. Le service conserve le motif et la prochaine vérification, reprend les vérifications après redémarrage et démarre automatiquement la campagne suivante dès que le créneau est libéré.

  Si le graphe s’interrompt avant son échéance, le service enregistre l’échec à la dernière étape connue et révoque l’autorisation d’engager de nouvelles écritures. Tant que l’arrêt du run ou l’issue d’une écriture déjà engagée reste à confirmer, la fiche affiche « En échec — réconciliation en cours » et la campagne suivante reste « En attente ». Le service reprend cette vérification après redémarrage. Il clôt le bilan et libère le créneau dès que l’arrêt est confirmé et que chaque écriture engagée a une issue définitive. Une création confirmée pendant cette réconciliation est comptée et liée une seule fois. La campagne conserve son état « En échec ».
- **FR-010** — La fiche doit afficher en priorité le taux de bons contacts et le nombre de bons contacts avec LinkedIn. Pour les métriques de qualité, l’unité est la ligne de résultat avant dédoublonnage CRM. Un bon contact est une ligne dont le résultat associé vaut exactement `ok`. Chaque taux affiche son numérateur et son dénominateur. Un dénominateur nul affiche « Non calculable ».
  - **Taux de bons contacts** — lignes `ok` ÷ toutes les lignes reçues, y compris celles sans e-mail.
  - **Taux de validation des e-mails** — lignes `ok` ÷ lignes soumises à vérification, y compris celles sans verdict exploitable. Le bilan indique les volumes `ok`, `catch_all`, `unknown`, `invalid`, autres verdicts et non vérifiés.
  - **Bons contacts avec LinkedIn** — nombre de lignes `ok` avec `linkedin` renseigné et part parmi les lignes `ok`.
  - **Couverture des données reçues** — nombre et part des lignes où chaque champ est renseigné avant filtrage, pour `email`, `linkedin`, `job_title` et `company_domain`. Une valeur nulle, vide ou composée d’espaces est considérée absente.
  - **Bilan d’import** — nombres de lignes sans e-mail, de doublons, de contacts préexistants, d’échecs d’import, de contacts créés et d’entreprises créées. Il affiche aussi le nombre de contacts créés avec LinkedIn et leur part parmi les contacts créés. Chaque création est comptée après confirmation du CRM.
- **FR-011** — La version initiale vise un seul utilisateur. Son compte Twenty doit permettre de lancer des campagnes et de retrouver toutes ses campagnes dans l’historique. Le périmètre couvre la recherche, la vérification, l’import et l’historique.

### Key Entities *(include if feature involves data)*

- **Campagne** — Identifiant de campagne, référence de l’exécution Zeroshot une fois démarrée, nom, date de lancement, critères soumis, état, étape en échec le cas échéant, archive, compteurs et références des contacts créés.
- **Résultat de recherche** — Ligne reçue, rattachée à une campagne, avec données de contact et d’entreprise, verdict de vérification et résultat d’import.
- **Contact** — Fiche CRM représentant une personne, avec une adresse e-mail principale, un profil LinkedIn éventuel et une relation d’entreprise éventuelle.
- **Entreprise** — Fiche CRM représentant une organisation, réutilisable par plusieurs contacts et campagnes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** — Lors d’un premier essai sans aide, l’utilisateur cible parvient à nommer une campagne, appliquer un secteur et une localisation, la lancer et ouvrir sa fiche en moins de 3 minutes.
- **SC-002** — Sur un lot d’acceptation comprenant des adresses absentes, des verdicts `ok`, `catch_all`, `unknown` et `invalid` et des résultats manquants, 100 % des lignes sans verdict `ok` sont exclues. Toute création confirmée est rattachée à une ligne admissible.
- **SC-003** — Sur un lot comprenant deux contacts admissibles d’une même entreprise, un contact déjà présent et un échec partiel suivi d’une reprise, chaque création attendue apparaît une seule fois et les deux contacts liés à la même entreprise partagent la même fiche.
- **SC-004** — Pour chaque campagne du lot d’acceptation, les taux de validation et de couverture des champs concordent avec les résultats sources. Les compteurs de créations et de créations avec LinkedIn concordent avec les fiches créées. Chaque campagne reste accessible depuis l’historique après réouverture du module.

## Assumptions

- Le nom de campagne est dérivé de `file_name`. Le formulaire utilise le nom par défaut du schéma et préremplit le volume à 100. Une valeur modifiée valide est transmise telle qu’elle a été saisie. Les listes sans sélection restent vides. Les bornes de revenu facultatives non renseignées sont omises de la demande.
- La comparaison des adresses utilise la valeur sans espaces en bordure et sans distinction de casse. La comparaison des entreprises privilégie le domaine normalisé, puis l’identifiant LinkedIn d’entreprise s’il est présent. Une fiche déjà reconnue est réutilisée.
- Dans les exemples fournis, les dix résultats `ok` ont tous `quality = "good"`. La règle d’admissibilité conserve les lignes avec `result = "ok"`. Le module couvre l’import et le suivi de recherche. L’envoi d’e-mails et les séquences de prospection relèvent d’une autre fonctionnalité.

### Contraintes d’intégration demandées

- **Service de lancement** — Le projet fournit un service qui reçoit depuis la Twenty App la demande autorisée, son identifiant de campagne et le JSON validé. Le service confirme la prise en charge après enregistrement de la demande, place la demande dans la file des campagnes et rattache l’identifiant d’exécution Zeroshot à la fiche Twenty lorsque la campagne démarre. Le créneau est libéré pour la campagne suivante après la clôture du bilan, selon les conditions de FR-009. Le service applique les deux délais définis par FR-009 et empêche une exécution expirée de poursuivre les écritures ou de finaliser la fiche comme réussie. Une nouvelle transmission du même identifiant et des mêmes critères retrouve la prise en charge existante. Le traitement d’une demande admise continue même si l’utilisateur ferme la page. Les identifiants Apify et Twenty sont réservés au côté serveur.
- **Twenty App** — L’application fournit dans Twenty le formulaire, l’historique et les fiches de campagne. Le développement suit la [constitution](../../.specify/memory/constitution.md) et la documentation de la version de Twenty déployée. [Documentation officielle des Twenty Apps](https://github.com/twentyhq/twenty/blob/main/packages/twenty-docs/developers/extend/apps/getting-started/concepts.mdx). L’agent chargé de l’interface doit utiliser `ui-ux-pro-max` pour concevoir et relire le formulaire, la page de campagne et l’historique en cohérence avec Twenty.
- **Contrat du formulaire** — [Schéma des champs](<../../prompt documentation /apify-leads-finder-input.schema.json>) et [modèle du JSON de lancement](<../../prompt documentation /apify-leads-finder-payload.template.json>). Les valeurs d’exemple représentent un cas d’usage. La soumission utilise les valeurs saisies et les valeurs par défaut applicables. Pour le volume, elle transmet explicitement `fetch_count: 100` si le champ prérempli est conservé, ou l’entier choisi par l’utilisateur. Le volume initial de la Twenty App est fixé par FR-002.
- **Nœud 1 · Collecte** — Un script Python d’un graphe Zeroshot reçoit du service de lancement l’identifiant de campagne et le JSON produit par la Twenty App. Il lance `code_crafter/leads-finder` selon la méthode du script fourni, récupère toutes les lignes du dataset de cette exécution, archive la réponse dans `campagne payloads/<uuid>/<nom-assaini>.json` et écrit toutes les lignes dans une SQLite temporaire dédiée à l’exécution et enregistre le nombre de lignes reçues ainsi que la couverture des champs avant tout filtrage. Utiliser un emplacement distinct en cas d’homonymie et assainir le nom de fichier si nécessaire. Le service assure la suppression du fichier brut à l’expiration de la durée de conservation définie par FR-004. [Script de référence](<../../prompt documentation /apify-leads-finder-run.py>) · [Exemple de dataset de recherche](<../../prompt documentation /dataset_leads-finder_2026-12-09_16-27-00-835.json>) · [API Python Leads Finder](https://apify.com/code_crafter/leads-finder/api/python).
- **Nœud 2 · E-mails présents** — Un script Python lit la SQLite de cette exécution et compte puis supprime les lignes visées par FR-005. Il transmet la même base et les compteurs au nœud suivant.
- **Nœud 3 · Vérification** — Un script Python extrait les adresses de la SQLite et appelle `account56/email-verifier` avec un objet de forme `{"emails": ["…"]}`. Il lit les résultats du dataset, les rapproche par `email`, écrit `quality`, `result`, `resultcode`, `subresult`, `free`, `role`, `didyoumean` et `error` dans SQLite, calcule les compteurs de vérification de FR-010 à partir des verdicts et des compteurs transmis, puis retire du jeu importable les lignes dont le verdict est absent, ambigu ou différent de `ok`. [Contrat d’entrée](<../../prompt documentation /INPUT.json>) · [Exemple de dataset de vérification](<../../prompt documentation /dataset_email-verifier_2026-11-27_11-21-19-277.json>) · [API Python Email Verifier](https://apify.com/account56/email-verifier/api/python).
- **Nœud 4 · Import et bilan** — Un script Python lit la SQLite, compare l’adresse principale normalisée des contacts admissibles aux fiches Twenty existantes, crée uniquement les nouveaux contacts avec leur relation d’entreprise éventuelle, puis transmet les écritures confirmées et les compteurs FR-010 au service. Chaque appel d’import porte une autorisation liée au run actif et vérifiée par le service avant toute opération. Chaque script reste dans un nœud indépendant, avec des entrées et sorties explicites et des tests développés en TDD conformément à la constitution. Les identifiants Apify et Twenty sont fournis par la configuration de l’environnement d’exécution.
- **Contrat CRM · Contact** — `first_name`, `last_name`, `email`, `personal_email`, `mobile_number`, `full_name`, `job_title`, `linkedin`, `company_name`, `company_website`, `industry`, `headline`, `seniority_level`.
- **Contrat CRM · Entreprise** — `company_name` comme nom de la fiche ainsi que `company_linkedin`, `company_linkedin_uid`, `company_founded_year`, `company_domain`, `company_phone`, `company_street_address`, `company_full_address`, `company_state`, `company_city`, `company_country`, `company_postal_code`, `keywords`, `company_description`, `company_annual_revenue`, `company_annual_revenue_clean`, `company_total_funding`, `company_total_funding_clean` et `company_technologies`.
