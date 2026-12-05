# Spécification fonctionnelle — Couverture des entreprises d’une rubrique Kerix

**Branche de rédaction** `main` · **Création** 3 décembre 2026 · **Statut** Prête pour la planification

L’opérateur veut savoir combien d’entreprises de sa cible disposent d’une personne joignable, qui contacter pour le sujet du brief et quelle action reste possible pour chaque entreprise. L’unité de mesure est l’entreprise distincte présente dans la rubrique Kerix au lancement de la campagne. [Demande de fonctionnalité](../couverture-kerix/prompt-speckit-specify.md)

## Parcours utilisateur et recette

La recette part d’une campagne dans Twenty, du choix de la rubrique jusqu’au bilan et, le cas échéant, à la remise au worker. Une rubrique et des réponses fournisseurs contrôlées permettent d’observer les lots réellement demandés, les admissions, les exclusions et les listes de travail. Les interfaces existantes de collecte, de qualification, de vérification, d’import et de remise au worker servent de points de simulation. Les scénarios reprennent les cas de qualification de l’employeur, de reprise Apify, de réimport CRM, de preuve invalide, de révision et de reprise d’expédition. Ils se vérifient par leurs effets observables.

### Parcours 1 — Établir la cible de la campagne (P1)

L’opérateur choisit une rubrique Kerix et un brief. Il doit pouvoir retrouver chaque entreprise de départ, y compris celles dont le site reste inconnu.

**Recette indépendante.** Fournir deux pages avec une entreprise en double, une entreprise dont Kerix indique le site officiel, deux domaines manquants et une entreprise extérieure proposée par un fournisseur.

1. Au lancement, la campagne conserve une référence de fiche Kerix par entreprise distincte sur l’ensemble des pages. La proposition extérieure et le doublon laissent l’effectif inchangé.
2. Seules les entreprises restant à traiter dont le domaine manque figurent dans le lot de recherche de sites. Un résultat officiel concordant avec le nom, la ville et l’activité ouvre la recherche de contacts. Des homonymes impossibles à départager donnent « Aucun domaine confirmé ». La ligne reste visible et ne déclenche aucune recherche de personnes.
3. Si le fournisseur est indisponible, le dossier porte un motif d’incident avec une action de reprise. Une recherche terminée sans site identifiable porte son propre motif.

### Parcours 2 — Retenir le meilleur destinataire fiable (P1)

L’opérateur lit la justification du classement et sait pourquoi la campagne s’arrête pour une entreprise. Le brief détermine la pertinence du rôle. Pour une offre de production, le directeur d’usine peut passer devant le directeur général.

**Recette indépendante.** Fournir un décideur potentiel A, un repli qualifié B et une boîte de service. Faire varier uniquement le verdict sur A ou la disponibilité de B.

1. Au premier passage, vérifier A seul. Si A est accepté, retenir A et constater l’absence de l’entreprise dans tous les lots payants suivants.
2. Si A est explicitement invalide, écarter son adresse. Si B est disponible, vérifier B seul au dernier passage sans payer de recherche supplémentaire. Si B est accepté, retenir B comme repli et clore les dépenses, même si un poste plus élevé paraît accessible.
3. Si A est indéterminé, vérifier B seul lorsqu’il est disponible. Si aucune autre adresse qualifiée n’est disponible après les recherches éligibles, demander un second avis sur A seul à un moteur indépendant. Si ce second avis est positif, propre à la boîte et sans risque disqualifiant, admettre A. S’il reste indéterminé, clore le dossier avec le motif et les verdicts acquis.
4. Une page officielle qui établit l’identité et la fonction actuelle de B permet, avec une adresse nominative vérifiée, de l’admettre sur la bonne fiche Twenty sans profil LinkedIn. Un homonyme, une ancienne fonction ou la seule concordance du domaine échouent à établir ce rattachement.
5. Si seule la boîte de service est trouvée, elle reste visible hors envoi. L’entreprise continue dans les replis éligibles. Si la recherche de profils ne trouve aucune correspondance ou manque d’URL, la recherche par domaine peut encore découvrir une personne.

### Parcours 3 — Lire la couverture et ouvrir les dossiers (P1)

L’opérateur consulte le camembert dans Twenty et ouvre chaque part pour comprendre les résultats et le travail restant.

**Recette indépendante.** Figer 100 entreprises distinctes. Fournir les cinq groupes disjoints ci-dessous. Ajouter un second contact ou une boîte générique à une entreprise déjà couverte.

| Part cliquée | Entreprises attendues dans la liste filtrée |
| --- | ---: |
| Décideur vérifié | 32 |
| Contact de repli vérifié | 13 |
| Adresse générique uniquement | 10 |
| Aucun contact vérifié sur le domaine | 25 |
| Aucun domaine confirmé | 20 |

1. Le récapitulatif au-dessus du graphique affiche **45 entreprises enrichies sur 100, soit 45 %**. Les 20 entreprises sans domaine restent au dénominateur. L’ajout du second contact laisse le résultat inchangé.
2. Chacun des cinq clics restitue exactement les entreprises attendues, avec leur dernier passage, le motif et la prochaine action. Dans une même part, un verdict indéterminé en attente du second lot et un dossier ayant épuisé ses deux vérifications affichent des suites différentes.
3. Rejouer avec une rubrique qui dépasse 50 % au premier passage et comporte encore des entreprises éligibles. Elles poursuivent leur parcours. Une campagne qui termine sous 50 % affiche le taux obtenu et les motifs de clôture.

### Parcours 4 — Inspecter un passage et reprendre après incident (P1)

L’opérateur inspecte les instructions, les entrées, les sorties et les branches dans l’éditeur Zeroshot. Le journal permet de suivre un dossier à travers les lots et de reprendre sans payer deux fois.

**Recette indépendante.** Fournir un contact déjà admis, une réserve d’adresses, une entreprise sans profil, un lot vide et un lot partiellement renseigné. Simuler une interruption après démarrage, puis un échec d’import dans Twenty.

1. Le graphe expose qui classe, qui vérifie et quelle règle ouvre ou ferme le passage suivant. Le journal permet de retrouver les candidats, la preuve et le moteur associés à la décision.
2. Un run connu est relu. Si la réponse au démarrage se perd, la soumission est rapprochée du run ou de son jeu de résultats avant toute relance. La reprise de l’import réutilise la décision acquise et produit une seule admission sur la fiche attendue.
3. Un lot vide entraîne zéro démarrage. Les dossiers déjà couverts ou dépourvus de l’entrée requise sont absents du lot. Une ligne manquante, dupliquée ou inexploitable ne produit aucune admission à elle seule. Les autres dossiers progressent jusqu’au bilan.

### Parcours 5 — Préparer et remettre un brouillon (P2)

L’opérateur peut suivre une admission jusqu’à un brouillon approuvé pour sa version exacte. Ce parcours dépend d’une identité admise et se teste avec une admission déjà acquise.

**Recette indépendante.** Présenter une boîte générique et un contact admis. Pour ce dernier, faire varier la recherche métier, les preuves, le verdict de relecture et l’état de transmission.

1. Seul le contact admis accède à la préparation. Une recherche insuffisante bloque le dossier en version zéro avec son motif. Un navigateur indisponible donne un incident technique identifiable. Recherche activée, les preuves consultées couvrent au plus une page métier en plus du site de l’employeur et du profil accessible. Recherche désactivée, le rédacteur utilise le profil seul.
2. Une preuve invalide après une relecture favorable exige une correction dans la session du rédacteur puis une revue indépendante de la nouvelle version. Les faits sourcés restent disponibles sans nouvelle recherche. Chaque version conserve son verdict et son motif. Si la troisième version exige encore une correction, le dernier texte et son motif restent consultables, hors expédition.
3. Seule la version approuvée et contrôlée peut être remise au worker. Hors créneau, le worker diffère l’envoi. Dans un créneau autorisé, la réservation et le reçu permettent de retrouver l’envoi confirmé. Une transmission incertaine ou une confirmation en attente de synchronisation conserve son état pour la reprise.

### Cas limites et décisions sur les verdicts

| Observation sur l’adresse examinée | Décision observable |
| --- | --- |
| Adresse professionnelle nominative, identité et employeur actuel établis, verdict positif sans risque disqualifiant | Admettre et retirer immédiatement l’entreprise de tous les prochains lots payants. |
| Première adresse explicitement invalide | L’écarter. Utiliser une autre adresse qualifiée en réserve ou chercher une autre personne dans les passages restants. |
| Verdict inconnu, réponse absente ou ambiguë, délai dépassé | Donner la priorité à une autre adresse qualifiée. À défaut, réserver l’adresse indéterminée au second avis indépendant. Un seul choix au dernier passage. |
| Domaine catch-all (qui accepte les messages pour toute adresse) | Exiger une preuve propre à la boîte individuelle. Tant qu’elle manque, garder le dossier sans admission et privilégier une autre adresse qualifiée. |
| Deux verdicts explicites contradictoires | Conserver les deux verdicts, écarter l’admission de cette adresse et utiliser une alternative si les passages le permettent. Aucun vote. |
| Adresse jetable, personnelle ou gratuite, ambiguë, ou liée à un ancien employeur | Exclure cette adresse de l’admission. Une autre candidature reste possible. |
| Adresse de service, même déclarée délivrable | Inscrire « Adresse générique — hors envoi » dans Twenty. Exclure l’adresse des destinataires, des brouillons et du numérateur. Poursuivre les replis nominatifs éligibles. |
| Dernier passage consommé sans contact fiable | Clore le parcours automatique de cette campagne pour l’entreprise. Conserver preuves, dernier verdict, catégorie et motif. |

## Exigences

### Exigences fonctionnelles

#### Population, passages et responsabilités

| Réf. | Étape inspectable | Entrée, résultat et branche attendus en production |
| --- | --- | --- |
| FR-001 | Figer la rubrique et reprendre les acquis | Parcourir toutes les pages et figer les entreprises distinctes avec leur référence Kerix. Avant chaque appel payant, relire admissions, candidats, sources et verdicts réutilisables. Réutiliser le destinataire fiable des entreprises couvertes et retirer celles-ci du lot. |
| FR-002 | Confirmer les domaines | Utiliser le site officiel indiqué par Kerix. Pour les seuls domaines encore manquants des dossiers à traiter, grouper les recherches par nom, ville et activité en un passage SERP Apify distinct. Pour les résultats SERP, confier à un agent dédié la décision de rattachement du domaine à l’entreprise, sur les preuves fournies (nom, ville, activité, titre, extrait et URL). Exiger un verdict structuré, une justification et des références aux preuves ; autoriser explicitement l’ambiguïté et les preuves insuffisantes. Le service valide le contrat de sortie avant toute confirmation. Conserver la source du rapprochement. Sans site officiel identifiable, conserver l’entreprise au bilan et l’exclure des recherches de contacts. Un incident donne une action de reprise. |
| FR-003 | Découvrir des personnes (recherche 1) | Grouper les entreprises à domaine confirmé, encore sans contact fiable et sans candidat exploitable à vérifier. Rattacher les personnes, profils publics et adresses trouvés à leur entreprise de départ. Isoler les génériques. |
| FR-004 | Préparer et classer | Zeroshot appelle directement un agent natif de classement, par une liaison de type agent aux instructions inspectables. Sur les seuls candidats fournis, il motive le rang par le brief, la fonction actuelle, le lien à l’entreprise et une source. Présenter le meilleur décideur potentiel, les replis puis les réserves. Un pouvoir de décision incertain permet un classement en repli. |
| FR-005 | Vérifier une première adresse | Soumettre au plus une adresse nominative qualifiée par entreprise, celle du candidat le mieux classé. Conserver les verdicts brut et normalisé. Un résultat accepté ouvre immédiatement l’admission. Les autres résultats suivent la table des verdicts. |
| FR-006 | Décider du repli | Passer au bilan si aucun dossier éligible ne reste. Une autre adresse qualifiée en réserve va directement au dernier lot de vérification. Pour les autres dossiers, rechercher une nouvelle personne ou compléter une identité déjà connue, dans les limites disponibles. |
| FR-007 | Enrichir les profils (recherche 2) | Grouper les URL de profils exploitables des entreprises restantes sans autre adresse qualifiée. Conserver les nouveaux candidats ou adresses et leurs preuves. Un dossier sans URL ou sans correspondance reste éligible à la recherche suivante. |
| FR-008 | Rechercher par domaine ou identité (recherche 3) | Pour les dossiers encore sans solution, grouper les domaines officiels ou les identités connues. Accepter la découverte d’une personne ou d’une adresse proposée, y compris par domaine seul en l’absence de profil LinkedIn. |
| FR-009 | Reclasser et vérifier en dernier passage | Faire reclasser les candidats disponibles par l’agent natif. Former un seul lot pour les entreprises encore sans contact fiable, avec au plus une adresse chacune. Privilégier une autre adresse qualifiée. Pour un second avis sur la même adresse indéterminée, exiger un moteur effectivement distinct du premier et en conserver l’identité avec celle de l’acteur. |
| FR-010 | Admettre et établir le bilan | Des règles déterministes gouvernent les filtres de lots, admissions, compteurs et catégories. L’agent de classement intervient uniquement sur la hiérarchie des personnes ; l’agent de résolution de domaine intervient uniquement sur le rattachement des résultats SERP prévu par FR-002. La vérification établit la délivrabilité. Les plafonds et l’arrêt des dépenses s’appliquent quel que soit le poste encore accessible. |

**FR-011 — Dépenses.** Regrouper les dossiers par acteur Apify et par passage. Le parcours autorise au maximum trois recherches de contacts et deux vérifications, premier passage compris, avec au plus une adresse par entreprise à chaque vérification. Le passage SERP est distinct. Aucun démarrage pour un lot vide, aucun appel isolé par entreprise par défaut et aucune répétition d’un appel abouti pour le même besoin. L’absence de nom, d’URL, d’adresse ou de résultat pour une entreprise laisse les autres poursuivre leur parcours.

**FR-012 — Identité et admission.** Une adresse *trouvée* est une proposition. Une candidature *qualifiée* associe l’adresse professionnelle nominative à la personne et à son employeur actuel sur preuve, par exemple une page officielle ou un profil professionnel LinkedIn. Un nom identique ou le seul domaine ne suffisent pas. Une adresse *vérifiée* a reçu un verdict positif exploitable selon la table des verdicts. La mention « verified » d’un acteur de recherche ne constitue ni admission ni second avis. L’admission relie identité, employeur actuel et adresse vérifiée à la fiche Twenty correspondante, avec ou sans LinkedIn. Parmi les résultats réutilisables, retenir en priorité un décideur vérifié. À défaut, un repli vérifié suffit. Chaque entreprise couverte a un seul destinataire retenu pour la campagne.

**FR-013 — Reprise.** Conserver l’instantané de campagne, les passages consommés, les entrées de chaque lot, l’acteur, le moteur effectif, le run Apify et son jeu de résultats, les preuves, les verdicts par adresse et la décision d’admission. Relire les résultats produits avant toute nouvelle dépense. Rapprocher une soumission au démarrage incertain avant de la réémettre. Reprendre une synchronisation Twenty depuis le résultat acquis, sans nouvelle recherche, vérification ni admission en double.

#### Lecture de la campagne dans Twenty

**FR-014 — Bilan.** Afficher une ligne par couple campagne–entreprise, même sans domaine ou fiche personne admise. Attribuer exactement une catégorie selon les conditions suivantes.

| Catégorie | Condition |
| --- | --- |
| Décideur vérifié | Au moins un décideur vérifié pour le sujet du brief. Cette catégorie prime sur toutes les autres. |
| Contact de repli vérifié | Une personne nommée de l’entreprise est vérifiée et aucun décideur vérifié n’est disponible. |
| Adresse générique uniquement | Domaine confirmé, aucune personne vérifiée, au moins une adresse générique conservée hors envoi. |
| Aucun contact vérifié sur le domaine | Domaine confirmé, aucune personne vérifiée et aucune adresse générique disponible. |
| Aucun domaine confirmé | Les éléments de Kerix et de la recherche de site n’ont pas permis de confirmer le domaine officiel. Le motif et la prochaine action distinguent un incident à reprendre d’une recherche terminée. |

**FR-015 — Indicateur et listes.** Au-dessus du camembert, afficher l’effectif des deux premières catégories réunies, l’effectif distinct figé au lancement et leur rapport en pourcentage. Chaque entreprise compte une fois quels que soient ses contacts, adresses ou passages. Cliquer sur chacune des cinq parts filtre la liste sur ses entreprises et affiche entreprise, dernier passage, motif et prochaine action. Le repère de 50 % sert à apprécier la couverture obtenue. Le reste à traiter et les passages disponibles déterminent seuls la poursuite des recherches.

#### De l’admission au worker

| Réf. | Étape | Résultat exigé |
| --- | --- | --- |
| FR-016 | Recherche métier | Pour un contact admis, un agent natif Zeroshot consulte avec Browsentic le site de l’employeur, le profil professionnel accessible et au plus une page métier supplémentaire. Conserver faits, URL et extraits. Recherche désactivée, utiliser le profil seul. Si les éléments sont insuffisants, bloquer en version zéro avec motif. Un navigateur indisponible produit un incident technique distinct. |
| FR-017 | Rédaction et correction | L’agent natif de rédaction applique brief, structure de campagne, consignes de rédaction et d’humanisation. Il cite les chemins des preuves dans le profil ou la recherche. Il conserve sa session pour les corrections, réutilise la recherche sourcée et incrémente la version à chaque rédaction. |
| FR-018 | Relecture | Un agent natif distinct ouvre une session indépendante par version, vérifie identité, faits et promesses et motive l’un des trois verdicts « approuvé », « à corriger » ou « bloqué ». |
| FR-019 | Contrôle des preuves | Un contrôle déterministe vérifie objet, corps et chemins de preuve, y compris après une revue favorable. Une preuve invalide renvoie en correction. Une première rédaction et deux corrections donnent trois versions maximum. Si la troisième exige une correction, restituer le dernier brouillon et le motif sans approbation. |
| FR-020 | Remise et reprise d’expédition | Réserver la remise au worker au brouillon dont la version exacte est approuvée et les preuves valides. Le worker applique ses contrôles d’éligibilité et de créneau et conserve ses réservations SQLite, ses reçus, ses états de transmission incertaine et de synchronisation Twenty. L’admission seule ouvre la préparation. Les génériques restent hors du circuit. |

### Entités principales

| Entité | Ce que l’opérateur peut retrouver |
| --- | --- |
| Campagne et cible | Rubrique choisie, brief, créneaux et instantané des entreprises distinctes au lancement. |
| Entreprise de la campagne | Référence Kerix, domaine et source, candidats, destinataire retenu le cas échéant, catégorie, dernier passage, motif et prochaine action. |
| Candidature et admission | Identité, employeur actuel, rôle au regard du brief, rang motivé, adresse, preuves, verdicts et lien vers la fiche Twenty en cas d’admission. |
| Lot | Besoin, passage, entreprises et adresses soumises, acteur et moteur effectif, référence d’exécution et résultats réutilisables. |
| Brouillon | Destinataire admis, version, objet, corps, preuves citées, verdict motivé de cette version et état de remise au worker. |

## Critères de succès

### Résultats mesurables de la recette

| Réf. | Résultat à constater |
| --- | --- |
| SC-001 | Sur le jeu de 100 entreprises, le bilan indique 45/100 et 45 %. Les cinq listes contiennent exactement les 32, 13, 10, 25 et 20 entreprises attendues, chacune dans une seule liste. |
| SC-002 | Au-dessus de 50 %, tout dossier encore éligible poursuit son parcours dans les plafonds. En dessous, le taux réel et le motif de chaque dossier clos sont consultables. Franchir le repère déclenche zéro arrêt ou relance à lui seul. |
| SC-003 | Seuls les domaines manquants éligibles sont recherchés. Chaque site confirmé ouvre accès aux recherches de contacts, dans la limite de trois. Pour un homonyme non résolu, la recette observe une ligne au bilan et zéro recherche de contacts. |
| SC-004 | Dans les variantes A/B du parcours 2, chaque passage vérifie au plus une adresse par entreprise. Une admission, y compris celle de B, entraîne zéro dépense ultérieure pour cette entreprise. Un décideur vérifié déjà connu est retenu en priorité. |
| SC-005 | Après un verdict indéterminé, le dernier lot contient B seul s’il est qualifié, sinon A seul pour un avis indépendant si aucune alternative qualifiée n’est disponible. Aucun catch-all sans preuve individuelle, verdict contradictoire ou résultat manquant ne donne lieu à admission. |
| SC-006 | Une boîte de service contribue pour zéro au numérateur et reçoit zéro brouillon. Une personne qualifiée sur preuve officielle sans LinkedIn, dont l’adresse est vérifiée, produit une admission sur la bonne fiche et une entreprise couverte. |
| SC-007 | Le journal respecte les maxima de trois recherches et deux vérifications, hors recherche de domaine. Aucun lot vide n’est démarré. Reprendre les interruptions du parcours 4 produit zéro appel abouti répété et zéro admission en double. L’opérateur retrouve le résultat des autres entreprises malgré une erreur isolée. |
| SC-008 | Une correction de preuve entraîne une nouvelle relecture. Aucune version antérieurement approuvée ne vaut approbation du texte corrigé. Sur trois versions sans approbation finale, le worker reçoit zéro brouillon. Tout incident d’expédition ou de synchronisation du jeu de recette conserve son état pour reprise. |

## Hypothèses, périmètre et prérequis d’intégration

**Périmètre métier.** La mesure porte sur la disponibilité réelle de personnes fiables dans la rubrique figée. Les réponses commerciales et le volume de messages envoyés relèvent d’autres mesures. Aucun minimum de couverture, quota par poste ou plafond monétaire supplémentaire n’a été fixé. La recherche payante d’un meilleur poste après couverture est exclue.

**Maquette.** Les profils locaux `enrich-couverture-kerix` et `enrich-brouillons-proposition` illustrent les deux parcours. La maquette propose Google Search Results Scraper d’Apify pour les domaines, PipelineLabs pour la découverte, HarvestAPI pour les URL de profils et Coregent Work Email Finder pour la recherche par domaine ou identité. Elle propose BounceVerify en première vérification et MambaLabs avec un moteur nommé, par exemple NeverBounce ou ZeroBounce, pour le second avis. Le modèle Codex de démonstration, les entreprises fictives et le choix final du moteur secondaire relèvent de la maquette. La recette de production doit établir l’indépendance effective du second moteur, la présence des agents natifs prévus et les effets réels dans Twenty.

**Intégration.** La cible fonctionnelle confie à Zeroshot le classement et les rôles éditoriaux. Dans la constitution mise à jour, le principe III a été retiré. La section « Architecture technique » attribue encore l’orchestration en arrière-plan à LangGraph. Avant intégration, il faut mettre cette disposition en cohérence avec la cible et consigner l’évolution entre composants dans un ADR sous `docs/adr/`. Les principes en vigueur imposent Twenty comme interface principale, les intégrations sous forme de modules avec paramètres et état accessibles depuis Twenty, le développement des agents avec Codex Server App et le TDD, y compris aux frontières entre module, CRM et graphe. La validation de la maquette et la recette d’intégration constituent deux étapes distinctes. [Constitution du projet](../../.specify/memory/constitution.md)


### Précision FR-002 — Décision de rattachement SERP (5 décembre 2026)

L’agent distingue le site de l’entreprise d’une fiche d’annuaire, d’une fiche exposant et du site d’un homonyme. Une page tierce qui cite le site officiel reste une preuve tierce : son propre domaine ne devient pas celui de l’entreprise. La ponctuation et l’ordre des résultats ne doivent pas modifier ce rattachement. L’agent ne peut sélectionner qu’un domaine présent dans les preuves fournies ; il ne doit inventer ni domaine ni source. L’absence de preuve suffisante ne démontre pas l’absence de site.

Le service conserve l’entrée, les preuves brutes, la version des instructions, le modèle utilisé et la sortie motivée. Un verdict ambigu ou insuffisant laisse le domaine non confirmé, sans recherche de personnes. Une sortie invalide ou un agent indisponible produit un incident à reprendre. Une reprise réutilise une décision déjà enregistrée pour les mêmes preuves et versions ; une nouvelle évaluation est explicitement tracée.

**Acceptation.** Évaluer les cas Atlas / Atlas Transit, le salon et sa fiche exposant, la fiche tierce seule et accompagnée du résultat officiel dans les deux ordres, ainsi que les liens introduits par un tiret ou par « Lien : ». Vérifier les preuves citées et le domaine retenu, l’abstention en cas d’ambiguïté, le rejet d’une source inventée et le blocage des recherches de personnes sans domaine confirmé. Des sorties d’agent contrôlées testent le contrat ; une évaluation avec l’agent réel vérifie aussi les décisions sur ces cas. La suite existante seule ne suffit pas à valider T014.
