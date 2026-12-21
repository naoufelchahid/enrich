# Prospection IA · arbitrages avant le plan

**Dossier validé le 16 décembre 2026. Lancement du plan en attente.** Le [brouillon initial](<../../architecture guidance.md>) reste intact. La [spécification](spec.md) et la [constitution](../../.specify/memory/constitution.md) font autorité. Les [amendements intégrés](amendements-spec.md) retracent les décisions.

## Décisions validées

| Sujet | Direction retenue pendant le brainstorming | Disposition retenue |
| --- | --- | --- |
| Pilotage | Paramètres de FR-001 uniquement | Validé. Module de prospection dans l’application Twenty existante, indépendant des campagnes |
| Recherche | Un parcours par contact, recherche et fonction en parallèle, corrections entreprise et personne selon FR-010 | Contrôler les écritures au retour des deux branches |
| Personne partie | Écrire à la boîte standard officielle, citer le nom recherché et demander un autre contact | Validé dans FR-024. Réserver la boîte avant rédaction. Suspendre si plusieurs boîtes restent plausibles |
| Envoi | Sender avec outil verrouillé et contrôle anti-rebond supplémentaire uniquement pour la boîte standard | Réutiliser le vérificateur du dépôt après validation de son coût et de ses résultats sur les boîtes génériques |
| LinkedIn | Invitation entièrement automatique en attente d’intégration compatible | Dès identification du profil, sans note. Limite atteinte, passer sans rattrapage |
| Reprise | SQLite conserve les résultats du parcours et Twenty assure le pilotage commercial | Validé pour une installation locale unique, avec un contexte par agent et par contact |

## 1. Pilotage depuis Twenty

**Organisation validée le 15 décembre 2026.** Étendre l’application existante avec un module de prospection indépendant des campagnes. La sélection repose sur le statut du contact selon FR-002. Prévoir trois espaces.

| Espace | Contenu et règles |
| --- | --- |
| Configuration du plan | Expéditeur, jours, plages horaires, fuseau et plafond quotidien selon FR-001 |
| Tableau de bord | Contacts prêts, contacts en traitement, emails acceptés du jour, capacité restante, dossiers suspendus et incidents techniques. Calculer le solde selon FR-003 en comptant aussi les réservations actives, les soumissions refusées et les tentatives incertaines. Compter chaque tentative une seule fois. |
| Détail de prospection accessible depuis la fiche contact | Recherche entreprise, Buyer Persona, quatre angles avec scores ou motifs d’exclusion, justification du choix, versions de l’email, observations du Reviewer, contrôles du Sender, tentatives et incidents. Pour une orientation standard, montrer le motif et la cible effective sans fabriquer de scores. |

Conserver le détail dans un espace dédié pour limiter les champs techniques de la fiche. Vérifier pendant la planification comment y accéder depuis la personne dans Twenty. Le traitement des réponses et la comparaison des performances commerciales des angles restent hors périmètre.

**Statut de prospection validé le 15 décembre 2026.** Utiliser le champ indépendant et les dix valeurs de FR-023. Conserver le [champ de dernier essai](../../apps/twenty/src/objects/person-send-status.ts) et son historique. Ne jamais convertir sa valeur « À envoyer » en sélection. Le consultant peut sélectionner les contacts individuellement ou en masse. Un même horodatage de sélection est départagé par identifiant croissant.

**Contrôle de la sélection.** Vérifier la sélection initiale à la prise en charge et avant soumission. Relier la prise en charge au parcours et à la sélection d’origine. Un changement automatique de statut ne doit pas annuler cette sélection. Ne pas rétablir « En traitement » si le consultant a retiré la sélection pendant une attente. Un nouveau choix du consultant ne doit jamais valider un ancien parcours. Vérifier pendant la planification la gestion des modifications concurrentes et de la sélection en masse dans Twenty.

Aucun champ de dates de campagne ou de cadence supplémentaire. Une modification s’applique aux contrôles de départ, y compris pour un texte déjà prêt. Un plafond nul ou une configuration incomplète empêche tout départ.

Étudier en premier [l’application Twenty](../../apps/twenty/src/), [le worker](../../src/enrich/worker.py), [le stockage](../../src/enrich/storage.py) et [l’adaptateur Zeroshot](../../src/enrich/zeroshot.py). Les contrats existants sont centrés sur les campagnes. Réutiliser les mécanismes compatibles, sans imposer une campagne artificielle à un plan d’envoi ni changer l’import.

## 2. Orchestration et file

**Architecture validée le 15 décembre 2026.** Deux graphes Zeroshot se partagent le traitement. Le worker réveille le pilotage. Le graphe de pilotage sélectionne et réserve un seul contact ou reprend le parcours en cours. Le graphe individuel traite exclusivement ce contact. Seuls le chercheur et le Buyer Persona peuvent travailler en parallèle sur ce dossier. Aucun agent ne dort pour attendre un quota ou un créneau.

**Passage entre les graphes.** Le pilotage transmet la référence du parcours réservé, sa révision et la référence du contact. Le graphe individuel restitue ces mêmes références, son état, son motif et la dernière étape certaine. Le pilotage vérifie leur concordance avant toute progression. Après une interruption, retrouver le parcours dans le journal avant de sélectionner une nouvelle personne. Reprendre les résultats encore valides sans créer de seconde réservation. Une soumission potentiellement engagée impose le rapprochement selon FR-022.

```mermaid
flowchart TD
  subgraph pilotage["Graphe de pilotage"]
    Q[Lire le plan et le journal] --> R{Parcours actif ?}
    R -->|Oui| U[Reprendre la dernière étape certaine]
    R -->|Non| N[Choisir et réserver un contact éligible]
    B[Journal et report Twenty] --> K{Report confirmé ?}
    K -->|Non| L[Reprendre uniquement le report]
    L --> K
    K -->|Oui| Q
  end
  subgraph individuel["Graphe individuel"]
    I[Entrée du parcours] --> E[Recherche entreprise]
    I --> P[Analyse de fonction]
    E --> J[Consolider et appliquer les corrections autorisées]
    P -.->|Profil identifié| LI[Invitation LinkedIn sans note selon FR-025]
    P --> J
    J --> D{Départ confirmé de la personne ?}
    D -->|Non| A[Choisir un processus et un bénéfice]
    D -->|Oui| S[Réserver la boîte standard et définir le sujet]
    A --> W[Auteur]
    S --> W
    W --> F[Assembler et contrôler]
    F -->|Conforme| V[Relecteur indépendant]
    F -->|Défaut de forme| C{Correction disponible ?}
    V -->|Défaut de texte| C
    C -->|Oui| W
    C -->|Non| X[Clore sans envoi]
    V -->|Erreur de contexte| H[Suspendre pour examen humain]
    V -->|Accepté| T[Sender et outil contrôlé]
    T --> O[Restituer le résultat du parcours]
    X --> O
    H --> O
  end
  N --> I
  U -.->|Reprise au nœud concerné| individuel
  O --> B
```

Le schéma montre les chemins principaux. Chaque bloc représente une étape fonctionnelle. La section 3 précise la séparation des nœuds agents et scripts. Toute sortie, y compris attente, examen, échec ou clôture, exige un motif horodaté et un report. Une seule personne active. Ordonner par ancienneté du statut prêt puis identifiant croissant, dates absentes en dernier. Tout contact inscrit dans Twenty possède déjà un email valide. Appliquer FR-004 et réserver l’adresse normalisée avant recherche, y compris pour un parcours qui aboutira à une orientation. Vérifier le solde dès la sélection, réserver la place quotidienne au départ. La réservation d’adresse prévient un doublon pendant une recherche longue sans monopoliser une place du lendemain.

Réunir les deux résultats de même révision. Une indisponibilité LinkedIn permet de poursuivre avec les éléments fiables. Une recherche TinyFish suspendue reste inachevée. Un dossier suspendu sort de la file active après consignation et ne revient qu’une fois la cause résolue. Si Twenty ne confirme pas le report requis par FR-005, reprendre ce report avant la sélection suivante. Arrêter la boucle quand personne ne reste éligible.

## 3. Répartition entre les six agents et les scripts Python

**Répartition validée le 15 décembre 2026.** Les graphes orchestrent les opérations. Chaque ligne décrit une étape fonctionnelle qui peut nécessiter plusieurs nœuds distincts.

| Étape | Responsabilité des agents | Responsabilité des scripts Python |
| --- | --- | --- |
| Pilotage | Aucune | Lire le plan, sélectionner le contact, contrôler les doublons et réserver le parcours et l’adresse |
| Recherche et fonction | Le chercheur propose les corrections issues du site officiel. Le Buyer Persona vérifie le rattachement et propose les corrections personnelles issues du profil LinkedIn vérifié. | Réguler les appels TinyFish et conserver les résultats des deux branches |
| Consolidation | Le décideur interprète ensuite le dossier réuni | Vérifier les références, réunir les résultats de même révision, appliquer les règles de ciblage et contrôler les écritures autorisées dans Twenty |
| Décision commerciale | Le décideur justifie les notes et construit la proposition à partir du résultat du classement | Calculer les totaux, filtrer les incompatibilités et départager selon FR-012 |
| Rédaction et revue | Le Writer rédige ou corrige. Le Reviewer juge le message de façon indépendante. | Assembler avec la signature, contrôler la forme, suivre les versions et limiter les corrections |
| Envoi | Le Sender demande l’opération autorisée et restitue son résultat | Le service Python verrouillé effectue les contrôles finaux et détient seul l’accès à la soumission Thunderbird |
| Suivi | Aucun agent ne modifie directement Twenty | Journaliser, reporter dans Twenty, gérer les quotas et reprendre à la dernière étape certaine |

La consolidation ne nécessite aucun septième agent. Conserver séparément les faits, indices, hypothèses et contradictions avec leurs sources. Une incompatibilité d’identité ou de révision impose un examen. Une fonction inconnue permet le niveau C. Aucun seuil arbitraire de confiance, de nombre de sources ou de qualité du poste.

Chaque nœud Zeroshot exécute exclusivement un script ou un agent Codex natif. Aucun script ne lance Codex. Les outils bornés sont des capacités du rôle. Vérifier leur exposition réelle dans Zeroshot et isoler les opérations de service. Pour le classement, si les outils locaux ne sont pas disponibles, intercaler un nœud script entre proposition et finalisation de la décision.

## 4. Prompts, skills et accès autorisés

Composer chaque contexte système avec le [contrat commun](prompts/commun.md), le prompt de rôle puis son skill, via chargement explicite. Injecter ensuite les données JSON et uniquement les pièces utiles. L’orchestrateur fige la version de chaque ressource. Les noms d’outils internes sont des contrats proposés, pas des intégrations installées.

| Rôle et prompt | Skill | Entrée déterminante → sortie | Accès maximum |
| --- | --- | --- | --- |
| [Chercheur](prompts/recherche.md) | [Recherche](skills/enrich-recherche/SKILL.md) | Entreprise, données minimales du contact et budget → preuves, indices, hypothèses métier, corrections du site | TinyFish search et fetch_content régulés |
| [Buyer Persona](prompts/persona.md) | [Fonction](skills/enrich-persona/SKILL.md) | Contact et entreprise → poste, concordance, responsabilités, hypothèses, limites et corrections LinkedIn | LinkedIn en lecture via search_people et get_person_profile |
| [Décideur](prompts/angle.md) | [Choix commercial](skills/enrich-angle/SKILL.md) | Dossier consolidé → décision ou sujet d’orientation | [classer_angles](skills/enrich-angle/scripts/score.py) uniquement |
| [Auteur](prompts/writer.md) | [Rédaction](skills/enrich-writer/SKILL.md) | Décision et observations → une version | Aucun outil externe |
| [Relecteur](prompts/reviewer.md) | [Revue](skills/enrich-reviewer/SKILL.md) | Message assemblé et preuves → verdict motivé | Aucun outil externe |
| [Sender](prompts/sender.md) | [Départ](skills/enrich-sender/SKILL.md) | Validation et tentative → résultat attesté | depart_controle uniquement |

**Buyer Persona.** Après vérification du poste, consulter en lecture seule les publications professionnelles récentes du contact. Les neuf dimensions couvrent priorités, résultats, obstacles, critères, rôle d’achat, responsabilités, indicateurs, rapport à l’IA et sensibilité commerciale. Séparer les observations des hypothèses et les usages personnels des pratiques de l’entreprise. L’activité LinkedIn ne modifie pas la notation. Retenir au maximum les cinq publications professionnelles pertinentes les plus récentes sur 90 jours, en français ou en anglais.

**Données en premier.** Le décideur transmet un processus, son début, son aboutissement et les données qui relient ses étapes. L’auteur présente cette préparation avant l’action de l’agent. Le relecteur vérifie le lien concret entre les deux. L’orientation standard reste sans offre. Le classement et les quatre angles restent inchangés.

**Séparation des résultats.** Le prototype de classement renvoie le gagnant ou null. Prévoir dans le service Python la conservation des totaux, des exclusions et des finalistes des quatre angles. En mode commercial, conserver dossier_justification dans SQLite et le rendre consultable dans Twenty. Le service Python extrait brief_commercial pour le Writer et le Reviewer et joint séparément les preuves et les données utiles à chacun. Vérifier la concordance du choix avec le calcul, la révision et les références du profil. Les alternatives et le classement restent hors de leurs contextes. Aucun brief pour une décision inexploitable. Transmettre uniquement le résultat réduit en orientation standard.

**Proposition commerciale.** Le [profil v1](profil-commercial-v1.md) comprend quatre angles et vingt situations de travail transversales. Pour chaque tâche, vérifier la pertinence pour le poste et le besoin restant compte tenu des outils et contraintes documentés. Écarter les incompatibilités établies et les besoins entièrement couverts. Les inconnues restent neutres. Additionner appui et lien, chacun sur deux. Écarter les propositions dont un axe vaut zéro. FR-012 distingue les inconnues des hypothèses nécessaires au gain. Seules ces dernières départagent les scores égaux. À égalité stricte, utiliser une empreinte stable du parcours et de chaque angle finaliste, sans priorité fixe. Ce classement ne compense jamais une preuve fausse. Conserver les notes justifiées. Une décision inexploitable clôt sans rédaction. Un profil retiré suspend jusqu’au remplacement, puis impose nouvelle rédaction et nouvelle revue.

### Validation des échanges entre agents

**Contrat validé le 16 décembre 2026.** Des nœuds Python distincts valident avec Pydantic chaque entrée avant appel et chaque sortie avant utilisation. Vérifier l’enveloppe du [contrat commun](prompts/commun.md), les objets imbriqués du [référentiel métier](champs-resultats-agents.md), les types stricts, les valeurs permises et les relations entre champs. Refuser les champs inattendus. Prévoir les variantes par rôle, état et mode, notamment les dossiers partiels, l’orientation standard et l’examen sans brouillon.

| Rôle | Entrée | Sortie |
| --- | --- | --- |
| Chercheur | ResearchInput | ResearchResult |
| Buyer Persona | PersonaInput | PersonaResult |
| Décideur | DecisionInput | DecisionResult |
| Writer | WriterInput | WriterResult |
| Reviewer | ReviewerInput | ReviewerResult |
| Sender | SenderInput | SenderResult |

Valider séparément la fiche consolidée du Sender après rapprochement avec le journal et les confirmations techniques. Les erreurs de l’assemblage Python ne doivent pas être soumises à l’agent comme des erreurs de sa réponse.

- Entrée invalide — arrêter avant l’appel et identifier la source de l’erreur. Une pièce d’un autre parcours ou d’une autre révision impose un examen.
- Sortie mal structurée — conserver le résultat initial et les erreurs utiles, avec le chemin de chaque champ et la contrainte attendue. Demander au même rôle une réponse complète corrigée, sans accès aux outils. Valider à nouveau avant transmission. Une erreur métier ne doit pas être requalifiée en erreur de format.
- Limite — enregistrer le compteur par parcours, révision, rôle et opération logique, y compris la version du message si applicable. Après deux corrections infructueuses, suspendre avec le statut « À examiner », consigner le motif technique selon FR-005 et passer au contact suivant. Ne jamais classer ce cas en « Erreur de rédaction ».
- Sender — consulter d’abord l’état durable. Si l’issue est connue, la conserver et reprendre uniquement le report nécessaire. Après engagement possible sans confirmation, effectuer uniquement le rapprochement de la tentative initiale, même si le JSON est illisible. Une correction de format ne permet aucun nouvel appel de soumission.

### Gestion des versions du profil commercial

**Décision validée le 15 décembre 2026.** Conserver dans Git le profil commercial en Markdown, les prompts et les skills. Le profil évolue indépendamment des prompts de rôle. Pour modifier le discours, les variantes ou les exemples, créer une nouvelle version du profil. Une évolution des règles de calcul doit rester compatible avec FR-012 et le script de classement.

Référencer à l’ouverture du parcours le fichier du profil et sa révision Git exacte. Conserver séparément les références des prompts et des skills. Le décideur, le Writer et le Reviewer utilisent la même version du profil. Une nouvelle version active ne retire pas à elle seule une version antérieure. Vérifier la disponibilité et le retrait explicite à la reprise et avant toute soumission. Une version retirée peut rester consultable dans Git pour l’historique.

Appliquer FR-014 en cas de retrait. Vérifier en simulation qu’un dossier ouvert sous v1 conserve v1 après activation de v2, qu’un nouveau dossier utilise v2, que le retrait de v1 invalide toute validation v1 non engagée et qu’un message déjà envoyé garde sa référence v1 sans nouvel envoi.

## 5. Mémoire, persistance et isolation des contextes

**Décision validée le 15 décembre 2026.** Twenty pilote la prospection. Le journal SQLite d’Enrich conserve les résultats structurés nécessaires à la reprise. Chaque agent Codex travaille dans un contexte propre à son rôle et au contact en cours.

| Référence | Contenu | Règle de reprise |
| --- | --- | --- |
| Twenty | Plan, statut prêt, exclusions et fiches. Affichage des preuves, versions, motifs et tentatives | Relire les valeurs susceptibles de changer avant départ. Ne jamais écraser une modification concurrente |
| Journal durable Enrich | Parcours, réservations, compteur du jour, validations, tentatives, références et reports | Unicité globale par adresse normalisée, indépendamment de la fiche et de la campagne. Écritures identifiées et rejouables |
| Dossier entreprise | Faits officiels, indices de recrutement et de presse, sources et dates | Vérifier l’identité et la validité de chaque élément avant réutilisation selon FR-008 |
| Dossier contact | Buyer Persona, analyse LinkedIn individuelle, décision, textes, corrections et verdicts | Réservé au parcours du contact, même si le suivant travaille dans la même entreprise |
| Fournisseur et Thunderbird | Traces de soumission et éventuelles confirmations | Rapprocher la tentative originale. Une acceptation ne démontre pas la livraison |

**Réutilisation des recherches.** Pour une même entreprise identifiée, revérifier les informations officielles après 30 jours. Retenir les offres d’emploi sur 90 jours et les autres événements sur 12 mois. Conserver la date et la nature de chaque source. La réutilisation ne renouvelle pas sa validité et ne transforme jamais un indice tiers en preuve officielle. Un fait non daté ne peut pas être présenté comme récent.

**Reprise du contexte.** Reconstituer les entrées du rôle à partir du parcours, de sa révision et des résultats encore valides. Le Writer peut retrouver les versions précédentes et les observations de son parcours. Le Reviewer reçoit le message assemblé et les pièces de contrôle sans accéder aux conversations du Writer. En cas de perte du fil Codex, consulter le journal avant de répéter une opération. Une tentative de soumission incertaine impose un rapprochement.

**Stockage local.** Réutiliser les mécanismes de transaction SQLite compatibles en isolant les tables de prospection. Si plusieurs hôtes doivent écrire, vérifier que les réservations restent uniques entre hôtes avant d’étendre cette architecture. Conserver les pièces de travail 12 mois après clôture, puis les supprimer. Garder séparément le minimum nécessaire au blocage des doublons et des désinscriptions pendant la prospection. Aucun dossier incertain ne doit expirer automatiquement.

## 6. Recherche et changement de cible

**Rôle validé le 15 décembre 2026.** Le chercheur peut proposer des hypothèses métier liées à des sources identifiées. Il distingue les faits officiels, les indices tiers, les contradictions et les conditions à confirmer. Le décideur choisit seul le processus et l’angle après consolidation avec la fonction. Une hypothèse ne devient ni une correction CRM ni un fait réutilisable sur l’entreprise.

**Profondeur de recherche validée le 15 décembre 2026 (FR-007).** Examiner systématiquement le site officiel, les recrutements au Maroc puis la presse récente dans le budget disponible. Si aucune tâche crédible ne se dégage, consulter les salons, les appels d’offres, les cas partenaires puis les fédérations. Conserver la couverture de chaque étape à la reprise.

Le chercheur compose ses requêtes à partir de la [bibliothèque marocaine](skills/enrich-recherche/references/requetes-maroc.md) selon les indices disponibles et l’ordre de FR-007. Rendre cette référence accessible au nœud chercheur avec son skill. Les recherches se limitent au français et à l’anglais, avec priorité au français. Le régulateur mémorise pour le compte le prochain instant autorisé entre contacts et redémarrages. Appliquer le délai le plus long entre cinq secondes, la limite réelle et Retry-After. Sans indication après limitation, doubler le délai précédent. Réserver les appels avant exécution. Le plafond proposé de 20 opérations par dossier ne prouve pas que le compte les permet. Si un quota gratuit est inconnu ou épuisé, attendre. Vérifier que les appels MCP passent tous par le régulateur.

**Corrections Twenty selon FR-010.** Chaque branche fournit des propositions datées dans corrections_crm. Le chercheur relève les cinq champs entreprise et les trois champs personnels explicitement publiés sur le site. Le Buyer Persona fournit uniquement les trois champs personnels vérifiés sur LinkedIn. Les agents n’écrivent pas dans Twenty. Isoler les données nominatives du cache partagé entre contacts.

Après consolidation, Python contrôle la fiche, la source autorisée pour chaque champ, sa date, l’attribution à la personne et l’ancienne valeur relue dans Twenty. Une seule branche suffit. Fusionner les propositions identiques en conservant leurs sources. En cas de contradiction non résolue ou de modification concurrente, ne pas écraser la valeur. Neutraliser les propositions personnelles en cas de départ confirmé. Si l’identité ou l’adresse cible est incertaine, suspendre pour examen.

Avant engagement, toute nouvelle adresse nominative impose la révision du dossier, une réservation globale et une vérification positive propre à cette adresse selon FR-004. Invalider les anciennes validations. Ne jamais revenir à l’ancienne adresse en cas de blocage. Le Sender conserve le contrôle positif nominatif ainsi renouvelé. Son contrôle supplémentaire reste réservé à la boîte standard. En cas de transmission possible, appliquer FR-022.

**Exemple décisif.** Le contact de la société Atlas travaille désormais chez Rif. Continuer sur Atlas. Neutraliser le persona, annuler toute cible nominative non engagée, réserver la boîte standard officielle d’Atlas et faire établir le sujet par le décideur. Invalider tout texte antérieur. Le Sender vérifie cette boîte. Une adresse indisponible, bloquée ou déjà sollicitée ne donne jamais lieu à un retour vers l’ancien contact. Voir [FR-024](spec.md).

## 7. Contrôles et corrections

Construire en Python une entrée distincte pour le Reviewer à chaque version. Partir du message assemblé, de la cible, du mode, de la version vérifiée, de l’empreinte et des contrôles formels. Joindre le brief ou l’orientation, les preuves, le contexte utile du destinataire et les consignes depuis le dossier figé. Garder hors de cette entrée les blocs structure_commerciale, personnalisation, corrections et tracabilite du Writer, même lors des reprises. Ne transmettre au Sender que les références prévues pour son rôle.

Assembler une seule fois, signature incluse. Lier l’acceptation au destinataire réel, à l’objet, au corps final, à la signature, au dossier, au mode et au profil. Contrôler que Thunderbird ne rajoute pas une deuxième signature. Compter les mots hors signature. Vérifier la présence d’une demande finale en contrôlant la dernière phrase interrogative proposée par l’auteur. Laisser le relecteur juger le sens et l’unicité réelle de la demande.

Conserver la revue qualitative complète dans le dossier. Le script vérifie la cohérence entre verdict, critères, corrections et motif d’examen avant transmission. Une information facultative inconnue reste neutre. Un contrôle obligatoire manquant interdit l’acceptation. Transmettre les corrections dédoublonnées au Writer dans leur ordre initial, sans calcul de score global.

Trois versions au maximum, tous défauts rédactionnels confondus. Chaque correction repasse les contrôles et une revue indépendante. Après le troisième texte refusé, consigner « Erreur de rédaction » et les observations. Une panne ne consomme aucune correction. Incohérence d’identité ou de contexte en revue, suspendre pour examen humain. Une intervention ne dispense jamais de revalider.

## 8. Envoi et reprise

**Résultat consolidé du Sender.** Distinguer la [sortie du rôle](prompts/sender.md) des [six blocs de la fiche technique](champs-resultats-agents.md#6-sender). Python confronte la restitution du Sender aux faits du service verrouillé et du journal, puis complète la fiche avec le résultat du report Twenty. Une réponse manquante ou incohérente de l’agent ne permet jamais de rejouer une soumission potentiellement engagée. Préserver les résultats déjà confirmés et vérifier la tentative d’origine selon FR-022.

**Un fil repris peut ignorer qu’un email est parti.** Reprendre le même fil si possible, après relecture du dernier résultat durable. Remplacer uniquement une sortie temporaire sans effet externe. Conserver les versions, les preuves, les décisions et les appels engagés. Une source périmée invalide les résultats qui en dépendent.

1. Le Sender présente des identifiants de validation et de tentative, jamais un texte modifiable. Le service refuse toute référence périmée ou rejouée.
2. Pour une boîte standard uniquement, vérifier l’adresse exacte via une adaptation de [la vérification existante](../../src/enrich/nodes/verify.py). Réutiliser la sémantique de verdict de account56/email-verifier, pas le traitement d’import en lot. Conserver verdict, source, date et cible. Seul ok cohérent autorise la suite. Pour catch_all, le service verrouillé suspend le dossier pour examen humain même si la boîte est publiée sur le site officiel. Conserver le motif dans Twenty et empêcher toute reprise automatique de cette vérification. Une nouvelle cible ou une validation périmée impose un nouveau contrôle. Aucun service ne garantit zéro rebond.
3. Relire plan, sélection initiale, statut « En traitement » du parcours, exclusions, vérification, empreinte et solde. Réserver atomiquement une place datée dans le fuseau du plan. Décompter une seule place par tentative, de la réservation à la réponse du fournisseur. Conserver cette place en cas d’incertitude et après toute soumission acceptée ou refusée, quelle que soit l’origine du refus. Un rapprochement tardif conserve la date initiale. Libérer la place uniquement si l’absence de transmission est certaine. Créneau expiré, attendre puis recontrôler.
4. Contrôler d’abord le domaine et ses sous-domaines par frontière de label. Puis comparer l’adresse exacte normalisée au journal global hors réservation courante et à tous les dossiers Envoyés des comptes déclarés, destinataires directs, copies et copies cachées disponibles. Parcourir toutes les pages avec offset et vérifier truncated même si hasMore est faux. Historique incomplet ou ambigu, suspendre. Doublon confirmé, bloquer.
5. Si le créneau, la version ou l’éligibilité a changé pendant ces lectures, recommencer les contrôles avant tout départ. Journaliser l’engagement avant l’appel unique. Seul le service verrouillé du Sender possède la capacité Thunderbird. Documenter la limite d’une course avec un envoi manuel externe.
6. Enregistrer référence, heure et résultat avant projection Twenty. Résultat inconnu après engagement, bloquer l’adresse et rapprocher sans réémettre. Un doute persistant exige un examen humain. Report Twenty seul en échec, répéter exclusivement ce report avec la même référence.

**Refus confirmé.** Le service verrouillé fournit origine_refus selon la preuve disponible. Le Sender restitue le résultat. Le script consigne le motif, l’heure, la tentative et la référence disponible dans le journal puis dans Twenty selon FR-021. Après confirmation du report, sélectionner le contact suivant. Un incident expéditeur ne modifie pas la validité de l’adresse et ne suspend pas automatiquement le compte. Ne jamais confondre un refus de cause indéterminée avec une transmission incertaine.

**Reprises du Sender avant engagement.** Le service verrouillé et le parcours gèrent les délais de FR-022. Conserver par parcours le nombre de reprises exécutées, la dernière erreur, l’échéance et la preuve de non-engagement. Réserver chaque reprise une seule fois et conserver son identité après interruption. Aucun sommeil ni boucle de répétition dans le prompt. Une attente de créneau ne consomme pas de reprise. À l’échéance, reprendre les contrôles sans doubler la réservation de capacité. Toute possibilité de soumission antérieure impose le rapprochement. Après épuisement, suspendre et appliquer FR-005.

**Preuves de faisabilité attendues du futur plan.** Le MCP Thunderbird observé ouvre par défaut une fenêtre de revue. Vérifier l’autorisation effective de l’envoi direct, la signature, l’exhaustivité de l’historique et les références réellement disponibles pour rapprochement. Ne changer aucun réglage implicitement. Sans preuve, signaler l’écart avec FR-018 ou FR-022. L’absence de preuve n’autorise ni contournement ni déclaration de succès.

## 9. Recette et observation

Suivre par parcours le nœud, sa durée, la révision, les sources, les appels consommés, le prochain instant autorisé, les notes commerciales, les motifs de correction et les états de tentative. Mesurer combien de dossiers s’arrêtent par motif, en séparant manque de preuve, panne, quota et exclusion. Ne jamais utiliser le taux de départ pour relâcher un contrôle de sécurité.

Tester avec pytest le rejet d’une entrée invalide avant appel, une réponse corrigée au deuxième essai, une troisième réponse toujours invalide, la conservation des compteurs au redémarrage et l’absence de nouvelle soumission après une sortie illisible du Sender. Vérifier qu’un incident de format en version 3 ne crée pas de version 4.

Prévoir les [cas DeepEval](evaluation/cas-deepeval.json) pour les agents et conserver SC-001 à SC-008, y compris la lecture indépendante des 12 emails par deux lecteurs métier. Réserver pytest aux scripts, dont [les tests du classement](evaluation/test_score.py). Simuler les connecteurs. Inclure doublons de boîte standard, interruptions aux frontières de soumission, historique tronqué et refus de sortie non autorisée.

## 10. Extensions et validation

Le Buyer Persona conserve ses accès en lecture seule. Dès identification du profil personnel, le graphe déclenche un nœud Python distinct sans attendre la recherche entreprise ni l’email. Séparer cette identification de la vérification d’employeur exigée pour FR-010. Le chemin LinkedIn ne conditionne aucune étape de l’email et ne consomme aucune place du plan FR-001.

Le graphe doit pouvoir distinguer l’identification de la fin de l’analyse Persona. Prévoir un signal interne rattaché au parcours, avec l’identifiant du profil exact et la référence qui établit l’identité. Vérifier au plan que le graphe peut le produire à partir des observations de lecture avant l’analyse des publications. Une simple URL candidate ne suffit pas. Garder une seule sortie finale Persona et réserver au nœud distinct toute action LinkedIn. Si ce signal précoce est impossible, documenter l’écart avant activation.

Utiliser la disponibilité indiquée par le connecteur. Si le compte a atteint sa limite, enregistrer « Ignorée » avec le motif « Limite LinkedIn atteinte ». Si la limite est signalée lors de la demande, traiter la réponse de la même manière. Ne jamais mettre les invitations manquées en file ni les rejouer après réinitialisation de la limite. Conserver l’état par profil pour éviter les doublons et les répétitions après incident. Ne pas ajouter de seuil local ni de nouvelle recherche préalable.

Dans Twenty, conserver séparément linkedin_invitation_status, linkedin_invitation_date, linkedin_invitation_reference et linkedin_invitation_motif. La date de tentative et la référence restent nulles si aucune demande n’a été engagée. Toute action reste désactivée tant que l’intégration exige une approbation individuelle. Aucun changement implicite de réglage, aucun message LinkedIn et aucune relance.

### Feuille de validation

- [x] Les deux décisions de la [revue transversale](revue-transversale.md) sont intégrées à FR-003, FR-004, FR-010 et SC-001.
- [x] Exemples révisés du profil et du skill de classement validés.

- [x] FR-010 révisée le 16 décembre 2026. Fonction, URL LinkedIn personnelle et email professionnel nominatif autorisés sur preuve du site officiel ou du profil LinkedIn vérifié.
- [x] FR-024 validée le 16 décembre 2026. Demande d’orientation à la boîte officielle de l’entreprise initiale après départ confirmé. Recette distincte dans SC-007.
- [x] FR-025 révisée le 16 décembre 2026. Invitation à l’identification du profil, sans dépendance à l’email ni rattrapage en cas de limite atteinte.
- [x] Architecture à deux graphes Zeroshot validée le 15 décembre 2026. Une seule personne active, recherche entreprise et analyse de fonction en parallèle sur cette personne.
- [x] Répartition entre les six agents et les scripts Python validée le 15 décembre 2026, avec consolidation technique en Python et interprétation métier par le décideur.
- [x] Mémoire et persistance validées le 15 décembre 2026. SQLite local, pilotage dans Twenty, contextes isolés par agent et par contact, réutilisation limitée aux recherches sur la même entreprise.
- [x] Module de prospection Twenty validé le 15 décembre 2026. Configuration, tableau de bord et détail individuel dans l’application existante, indépendamment des campagnes.
- [x] Champ « Statut de prospection » indépendant, dix valeurs et sélection individuelle ou en masse validés le 15 décembre 2026. Voir FR-002, FR-019 et FR-023.
- [x] Ensemble de la guidance et du tableau de décisions validé.
- [x] Promesse commerciale centrale du [profil](profil-commercial-v1.md) validée le 15 décembre 2026.
- [x] Notation et départage des angles validés le 15 décembre 2026 et intégrés à FR-012.
- [x] Positionnement commercial validé le 15 décembre 2026. Présenter la consolidation des données avant la contribution de l’agent IA pour chacun des quatre angles.
- [x] Niveau A, présentation centrée sur le processus métier validée le 15 décembre 2026. Ne jamais invoquer la gratuité dans le message. Le processus guide tout le message, dès l’objet. Le consultant prépare un aperçu du processus après accord. Aucun envoi supplémentaire automatisé.
- [x] Gestion des versions validée le 15 décembre 2026. Profil commercial Markdown indépendant des prompts, ressources dans Git et version du profil conservée par dossier selon FR-014.
- [x] Profil commercial et exemples validés.
- [x] Agent chercheur validé le 15 décembre 2026, avec son prompt, son skill et sa bibliothèque de requêtes en français et en anglais.
- [x] [Prompt Buyer Persona](prompts/persona.md) et [skill](skills/enrich-persona/SKILL.md) validés le 15 décembre 2026, avec cinq publications professionnelles pertinentes au maximum sur 90 jours.
- [x] Voix du Writer validée le 15 décembre 2026. Première personne du singulier, vouvoiement et posture adaptée aux responsabilités documentées.
- [x] Le [prompt Writer](prompts/writer.md) et son [skill de rédaction](skills/enrich-writer/SKILL.md) sont validés le 15 décembre 2026.
- [x] Pouvoir de refus du Reviewer pour faiblesse commerciale démontrée validé le 15 décembre 2026. Justifier chaque refus par un passage ou une omission, son effet sur la compréhension et une correction réalisable selon FR-016.

- [x] Double lecture du Reviewer validée le 15 décembre 2026. Un seul agent examine successivement le point de vue du destinataire et celui du directeur commercial, puis rend un verdict unique. L’orientation standard conserve ses contrôles propres.
- [x] [Prompt Reviewer](prompts/reviewer.md) et [skill de revue](skills/enrich-reviewer/SKILL.md) validés le 15 décembre 2026. Chaque défaut comporte passage, faiblesse, consequence et action dès la première revue.
- [x] Sender, décision du 15 décembre 2026. Suspendre les boîtes standard catch_all pour examen humain, sans exception liée à la publication officielle.
- [x] Sender, reprises techniques avant engagement validées le 15 décembre 2026. Trois reprises espacées de 5, 15 et 60 minutes selon FR-022.
- [x] Traitement des refus validé le 15 décembre 2026. Distinguer refus lié au destinataire et incident expéditeur dans Twenty, puis passer au contact suivant.
- [x] [Prompt Sender](prompts/sender.md) et [skill de départ](skills/enrich-sender/SKILL.md) validés le 15 décembre 2026.
- [x] [Prompt du décideur](prompts/angle.md) et [skill de choix commercial](skills/enrich-angle/SKILL.md) validés le 15 décembre 2026. FR-012 reste inchangée. Les connaissances métier orientent les hypothèses sur les dossiers peu documentés, sans grille supplémentaire.
- [x] Six catégories de [résultats du chercheur](champs-resultats-agents.md) validées le 16 décembre 2026. Les champs sont présents même quand l’information est inconnue.
- [x] Sept catégories de [résultats du Buyer Persona](champs-resultats-agents.md) validées le 16 décembre 2026. 53 champs métier et deux états techniques de consultation, complétés par corrections_crm pour FR-010.
- [x] Six catégories de [résultats du décideur](champs-resultats-agents.md) validées le 16 décembre 2026. Séparer dossier de justification et brief commercial.
- [x] Cinq catégories de [résultats du Writer](champs-resultats-agents.md) validées le 16 décembre 2026. La justification rédactionnelle reste interne et indépendante de la revue.
- [x] Six catégories de [résultats du Reviewer](champs-resultats-agents.md) validées le 16 décembre 2026. Évaluation qualitative sans note numérique, inconnues facultatives neutres et un verdict unique.
- [x] Six catégories de résultats du Sender et répartition des responsabilités entre agent, service verrouillé et script de synchronisation validées le 16 décembre 2026.
- [x] [Contrat commun](prompts/commun.md) validé le 16 décembre 2026. Validation Pydantic des entrées et sorties, deux corrections techniques et priorité au rapprochement du Sender.
- [x] [Prompt de planification](prompts/plan-apres-validation.md) validé le 16 décembre 2026.
- [x] Améliorations du catalogue DeepEval validées et intégrées le 16 décembre 2026.
- [x] Dossier complet validé le 16 décembre 2026, y compris les [194 scénarios](evaluation/cas-deepeval.json). L’exécution de la recette reste à venir.
- [ ] Donner séparément le départ du plan.

### Références de conception

Le [guide local de prompting](<../../docs/superpowers/prompt skill>) motive la séparation du rôle, des données et des exemples. Les ressources suivantes servent d’inspiration et ne sont pas chargées à l’exécution.

- [Sellbird Writer](https://github.com/ethanplusai/sellbird/blob/main/prompts/writer.md), [System](https://github.com/ethanplusai/sellbird/blob/main/prompts/system.md) et [Email frameworks](https://github.com/ethanplusai/sellbird/blob/main/skills/email_frameworks.md) pour le bénéfice concret et la concision. Les promesses et séquences de relance sont exclues.
- [Tests de reprise](https://github.com/ethanplusai/sellbird/blob/main/tests/test_writer_retry.py) et [envois manuels](https://github.com/ethanplusai/sellbird/blob/main/tests/test_hand_sent_guard.py) pour les pannes et l’historique.
- [Buyer Personas](https://github.com/guia-matthieu/clawfu-skills/blob/main/skills/strategy/buyer-personas/SKILL.md) pour les dimensions d’achat. Sans entretien, elles restent hypothétiques.
- [Cold Outreach Board](https://github.com/rediumvex/hormozi-sales-cold-outreach-claude/blob/main/cold-outreach-board/SKILL.md) et skill local humanizer pour la demande simple et la formulation naturelle.
