# Feature Specification — Prospection IA auprès des PME marocaines

**Feature Branch** Aucune branche dédiée  
**Created** 2026-12-14  
**Status** Validée le 16 décembre 2026  
**Input** [Document de cadrage v0.4 du 14 décembre 2026](../../prompt%20documentation%20/2026-12-13-prospection-ia-design.md)

Le consultant veut ouvrir une discussion sur un processus métier qu’une PME pourrait améliorer en organisant ses données et en intégrant un agent IA sur mesure. Depuis Twenty, il choisit les contacts prêts et fixe les limites d’envoi. Enrich prépare un premier email en français et rend compte de chaque décision. Une adresse reçoit au plus un email, toutes campagnes confondues. Une invitation LinkedIn sans note peut partir dès identification du profil selon FR-025, indépendamment de l’email. En cas de départ confirmé vers un autre employeur, FR-024 prévoit une demande d’orientation auprès de l’entreprise initiale.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Maîtriser les départs (Priority: P1)

Le consultant veut réserver sa capacité quotidienne aux personnes qu’il a désignées, même si plusieurs campagnes ont produit les mêmes coordonnées.

**Why this priority** Un doublon ou une désinscription ignorée compromet la relation dès le premier contact.

**Independent Test** Simuler une journée avec des fiches prêtes et non prêtes, des messages déjà validés et un historique connu. Comparer les destinataires retenus aux départs autorisés.

**Acceptance Scenarios**

1. **Étant donné** un plafond de cinq, un départ accepté, un réservé et un incertain distincts, **quand** le plan démarre, **alors** il reste deux places. La confirmation du départ réservé laisse ce solde inchangé.
2. **Étant donné** une fiche non prête, une exclusion et deux personnes éligibles de la même PME, **quand** il reste deux places, **alors** seules ces deux personnes passent successivement, chacune avec son propre message.
3. **Étant donné** deux fiches avec la même adresse à la casse près, **quand** deux déclenchements coïncident, **alors** un seul parcours commence et une seule soumission est possible.
4. **Étant donné** un message validé, **quand** la personne se désinscrit ou que le consultant retire sa sélection avant l’engagement défini en FR-019, **alors** le départ est annulé, le motif est visible et la place redevient disponible.
5. **Étant donné** des fiches existantes au dernier essai « À envoyer », **quand** le module est activé, **alors** aucune de ces fiches ne rejoint automatiquement la file.
6. **Étant donné** trois contacts sélectionnés ensemble et un quatrième non sélectionné, **quand** la file démarre, **alors** seuls les trois contacts choisis entrent dans la file. À date égale, le plus petit identifiant passe en premier. Un seul parcours est actif.
7. **Étant donné** un contact sélectionné individuellement, **quand** Enrich passe de « Prêt à envoyer » à « En traitement » puis reprend après une attente, **alors** le même parcours conserve la sélection initiale et repasse les contrôles de départ.
8. **Étant donné** une personne inscrite dans Twenty avec un email valide, **quand** Enrich démarre son parcours, **alors** il contrôle et réserve cette adresse avant la recherche. Si une source autorisée établit ensuite une nouvelle adresse, celle-ci doit à son tour satisfaire FR-004 avant tout envoi.
9. **Étant donné** un plafond de cinq et une seule tentative, **quand** le fournisseur refuse le message transmis, **alors** il reste quatre places, même après une réponse initialement incertaine et un redémarrage. Une annulation certaine avant transmission laisse les cinq places disponibles.

### User Story 2 - Justifier la proposition faite à chaque PME (Priority: P1)

Le consultant veut distinguer ce que l’entreprise publie de ce qu’il reste à vérifier avec elle.

**Why this priority** Le choix d’un processus crédible détermine la pertinence du message commercial.

**Independent Test** Fournir les pages de deux homonymes, une annonce ancienne republiée et deux fonctions différentes. Examiner les fiches et les décisions sans rédiger d’email.

**Acceptance Scenarios**

1. **Étant donné** une nouvelle ville confirmée sur le site officiel et une fonction citée seulement dans la presse, **quand** la recherche finit, **alors** seule la ville change et son ancienne valeur reste consultable avec la preuve.
2. **Étant donné** un recrutement externe plausible, **quand** le site reste silencieux, **alors** le recrutement peut orienter une hypothèse sans devenir un fait affirmé au prospect.
3. **Étant donné** un quota inconnu, **quand** une recherche est nécessaire, **alors** le dossier attend sans frais. Après rétablissement, il reprend à la première recherche inachevée.
4. **Étant donné** un dossier commercial dont les informations ne permettent de justifier aucun processus et bénéfice associés, **quand** le dossier est évalué, **alors** Twenty indique « Décision inexploitable » et son motif. Aucune rédaction ne commence. Si seule la version du profil manque, le dossier attend un examen humain.
5. **Étant donné** un profil personnel vérifié mentionnant la fonction et l’email professionnel, **quand** le site officiel reste silencieux, **alors** les trois champs personnels peuvent être mis à jour avec les preuves du profil. La fiche entreprise reste inchangée.
6. **Étant donné** une fiche nominative publiée par l’entreprise, **quand** LinkedIn est indisponible, **alors** seules les valeurs explicites et attribuables à cette personne sont proposées. Aucune adresse manquante n’est générée.
7. **Étant donné** deux adresses professionnelles différentes pour le même contact, l’une sur le site officiel et l’autre sur le profil vérifié, **quand** les preuves ne permettent pas de trancher, **alors** conserver l’adresse existante, signaler les deux sources et suspendre l’envoi pour examen.

### User Story 3 - Obtenir un message adapté et contrôlé (Priority: P1)

Le consultant veut pouvoir expliquer pourquoi le message propose ce bénéfice et adresse cette demande à cette personne.

**Why this priority** L’email engage le consultant et doit pouvoir être relu indépendamment de son auteur.

**Independent Test** Présenter à la rédaction puis à la revue des dossiers couvrant les quatre angles et les trois niveaux d’information. Introduire une promesse chiffrée sans preuve et une erreur d’identité.

**Acceptance Scenarios**

1. **Étant donné** un fait officiel et une fonction connue, **quand** le texte est accepté, **alors** le lecteur peut relier le processus au fait, au bénéfice et à une seule demande.
2. **Étant donné** uniquement un secteur et une fonction, **quand** le message est rédigé, **alors** il demande si l’amélioration de ce processus est pertinente. Si la fonction manque, il demande à qui en parler.
3. **Étant donné** un défaut de formulation persistant, **quand** la dernière correction échoue, **alors** Twenty affiche « Erreur de rédaction » et les dernières observations, sans départ.
4. **Étant donné** une mauvaise entreprise, **quand** la revue la détecte, **alors** le dossier passe en examen humain. Un changement de destinataire impose une nouvelle vérification du dossier et du message.

### User Story 4 - Reprendre sans renvoyer (Priority: P1)

Le consultant veut retrouver dans Twenty ce qui s’est passé, même si la confirmation arrive tardivement.

**Why this priority** Une interruption après le départ peut conduire à contacter deux fois la même personne.

**Independent Test** Simuler une interruption avant soumission, une confirmation perdue, puis une indisponibilité de Twenty. Compter les soumissions et comparer les références conservées.

**Acceptance Scenarios**

1. **Étant donné** un ancien message en copie cachée visible dans un autre compte, **quand** le dernier contrôle le retrouve, **alors** le départ est bloqué et motivé. Si ce compte est inaccessible, le dossier reste suspendu.
2. **Étant donné** une soumission sans réponse, **quand** le jour change, **alors** toute fiche partageant l’adresse reste bloquée. Une confirmation tardive clôt la tentative initiale sans nouvel envoi.
3. **Étant donné** un départ accepté dont le report échoue, **quand** Twenty redevient disponible, **alors** seul le report reprend avec la référence initiale. La fiche distingue acceptation et livraison.
4. **Étant donné** une panne temporaire à 10 h avant tout engagement et un créneau ouvert, **quand** chaque reprise échoue immédiatement, **alors** les reprises ont lieu à 10 h 05, 10 h 20 et 11 h 20. Après ce dernier échec, le dossier est suspendu sans soumission et le passage au contact suivant respecte FR-005.

### Edge Cases

- Deux personnes parties de la même entreprise conduisent à la même boîte standard. La réservation globale autorise au plus une soumission à cette boîte. Aucun envoi nominatif ne part.

- Une plage finit pendant la revue. Le message reste en attente et repasse les contrôles de départ dans la prochaine plage autorisée.
- Un domaine interdit couvre ses sous-domaines. Un domaine qui se termine par les mêmes lettres sans point séparateur reste distinct.
- Si une source autorisée par FR-010 révèle une adresse déjà réservée, la nouvelle adresse reste bloquée et aucune soumission ne part vers l’ancienne.
- Une panne pendant une correction conserve le nombre d’essais disponibles. Une source devenue périmée impose de réexaminer les conclusions qui en dépendent.
- Si aucun candidat ne reste après les exclusions, le plan s’arrête sans retraiter en boucle les mêmes fiches.

## Requirements *(mandatory)*

### Functional Requirements

#### Sélection des contacts et nombre d’emails autorisés

**FR-001 — Définir le plan d’envoi**

Dans Twenty, le consultant doit pouvoir choisir l’expéditeur, les jours et les plages horaires d’envoi, le fuseau horaire et le nombre maximal d’emails par jour. Ces réglages sont indépendants des campagnes. Si le plan est incomplet ou si le plafond quotidien est fixé à zéro, Enrich ne doit envoyer aucun email.

**FR-002 — Choisir le prochain contact**

Dans Twenty, le consultant peut sélectionner une personne ou plusieurs à la fois en passant leur champ indépendant « Statut de prospection » à « Prêt à envoyer ». La valeur par défaut est « Non sélectionné », y compris pour les fiches existantes à l’activation. Le champ « Dernier essai » et l’appartenance à une campagne ne valent jamais sélection. Un changement de statut ne supprime ni exclusions, ni historique, ni réservations.

Enrich démarre un seul nouveau parcours à la fois parmi les personnes « Prêt à envoyer ». La personne qui attend depuis le plus longtemps avec ce statut passe en premier. Si plusieurs personnes ont obtenu ce statut au même moment, Enrich les traite par ordre croissant d’identifiant.

À la prise en charge, conserver la date de sélection et rattacher « En traitement » au parcours réservé. Une reprise après « En attente » rétablit « En traitement » sur le même parcours si la sélection est toujours valide. Le consultant peut la retirer individuellement ou en masse en revenant à « Non sélectionné ». Une nouvelle sélection ne réactive pas une ancienne validation.

Deux personnes d’une même entreprise peuvent se suivre. Le statut « Prêt à envoyer » permet de commencer la préparation du message. L’envoi reste soumis à la validation du texte et aux contrôles finaux.

**FR-003 — Calculer le nombre d’envois encore possibles**

Pour chaque journée dans le fuseau horaire du plan, Enrich doit déduire du plafond quotidien une place par réservation active, par soumission au fournisseur, acceptée ou refusée, et par tentative dont la transmission reste incertaine. Une même tentative compte une seule fois, même si elle change d’état.

Par exemple, avec un plafond de cinq emails, un envoi accepté, un autre réservé et un troisième incertain, il reste deux places. Lorsque le fournisseur accepte l’envoi réservé, il reste toujours deux places.

Enrich libère la place dès qu’il est certain que le traitement s’est arrêté avant la transmission du message au fournisseur. Si le créneau se termine avant l’appel, libérer la place uniquement sur preuve durable de non-appel selon FR-019. En cas de doute, conserver la place au jour initial et appliquer FR-022. Enrich devra réserver une nouvelle place avant l’envoi. Quand il ne reste aucune place, la sélection reprend au prochain créneau où le plafond permet un envoi.

**FR-004 — Vérifier et réserver l’adresse du destinataire**

Twenty n’inscrit que des contacts disposant déjà d’une adresse email valide. Le parcours de prospection ne prévoit donc aucune recherche sans adresse initiale. Avant de commencer la recherche, Enrich doit réserver l’adresse email du contact. Cette réservation empêche de traiter la même adresse depuis une autre fiche. Pour comparer deux adresses, Enrich ignore les espaces au début et à la fin ainsi que les différences entre majuscules et minuscules.

L’adresse doit avoir été vérifiée avec un résultat positif. Enrich doit écarter les contacts désinscrits ou exclus, les adresses appartenant à un domaine interdit et celles auxquelles un email a déjà été envoyé. Tant qu’une tentative est en cours ou que son résultat reste incertain, l’adresse reste bloquée pour toutes les campagnes, même après un changement de jour.

Dans le cas de FR-024, la réservation globale de la boîte standard est provisoire jusqu’au contrôle dédié du Sender. Elle empêche une autre fiche de réserver cette adresse. Elle ne vaut pas autorisation de soumettre.

**FR-005 — Consigner le résultat avant de passer au contact suivant**

À chaque fin de traitement, arrêt ou suspension, Enrich doit enregistrer la date et le motif dans son propre historique et sur la fiche de la personne dans Twenty. Il peut ensuite passer au contact suivant. Un dossier suspendu ne peut être sélectionné de nouveau qu’après résolution du problème à l’origine de la suspension.

#### Recherche et mise à jour du dossier

**FR-006 — Vérifier l’identité de l’entreprise et conserver les sources**

Pour vérifier qu’une source concerne la bonne entreprise, Enrich doit comparer sa raison sociale, sa ville et son activité aux informations de Twenty. Si plusieurs entreprises portent le même nom et que le doute persiste, Enrich écarte les informations douteuses et conserve les valeurs existantes dans Twenty.

Pour chaque information retenue, Enrich conserve le lien vers la source et la date de consultation. Il indique aussi, lorsqu’elles sont connues, la date de publication et la date à laquelle le fait rapporté s’est produit.

**FR-007 — Rechercher les informations dans un ordre précis**

Enrich doit commencer par le site officiel de l’entreprise. Il utilise le plan du site ou, à défaut, les liens de navigation. Il consulte dans l’ordre les pages Contact, Présentation, Produits et services, Offres, Références, Actualités et Carrières pour relever les coordonnées, les activités et les marchés servis.

Même si le site fait apparaître une tâche crédible, Enrich examine ensuite les offres de recrutement au Maroc puis les actualités récentes de l’entreprise dans la presse. Cette recherche de presse complète la rubrique Actualités du site officiel. Enrich consigne les résultats de chaque étape, y compris les recherches infructueuses, et réexamine les pistes à la lumière des éléments recueillis.

Si ces trois étapes permettent d’identifier une tâche crédible, Enrich arrête la recherche. Sinon, il consulte dans l’ordre les programmes et listes d’exposants des salons professionnels, les appels d’offres, les études de cas publiées par des partenaires puis les publications des fédérations professionnelles. Il s’arrête dès qu’une tâche crédible se dégage ou que ces sources sont épuisées.

À tout moment, le plafond du dossier prévaut. Enrich conserve les résultats partiels et identifie les étapes non réalisées. Une limitation du compte gratuit relève de FR-009 et suspend la recherche à l’opération inachevée.

**FR-008 — Distinguer les faits confirmés des pistes à vérifier**

Enrich doit distinguer une participation annoncée à un salon d’une présence confirmée. Pour apprécier l’ancienneté d’un événement, il se fonde sur la date de publication.

Pour un autre contact de la même entreprise, Enrich peut réutiliser les informations encore à jour qui concernent toute l’entreprise. Il garde séparés les indices propres à chaque fonction. Seules les sources prévues par FR-010 peuvent justifier une correction. Un profil LinkedIn vérifié peut étayer les trois champs personnels autorisés. Toute affirmation sur l’entreprise dans l’email reste soumise à FR-015.

**FR-009 — Respecter les limites de l’offre gratuite de TinyFish**

Enrich doit respecter les quotas et les délais du compte gratuit pour chaque recherche et chaque consultation de page. Il conserve l’heure à partir de laquelle la prochaine demande est autorisée, même lorsqu’il change de contact ou reprend après une interruption.

Si TinyFish impose une attente, Enrich respecte le délai indiqué. En l’absence d’indication, il double le délai précédent à chaque nouvelle limitation. Si le solde gratuit ou les limites du compte sont inconnus, ou si le quota est épuisé, Enrich suspend les demandes jusqu’à vérification ou renouvellement.

Le dossier doit indiquer clairement si la recherche est en attente, si une panne l’a interrompue ou si elle s’est terminée sans résultat.

**FR-010 — Mettre à jour les fiches Twenty à partir de sources vérifiées**

Avant la décision commerciale, Enrich peut compléter un champ vide ou corriger une valeur obsolète. Pour l’email nominatif, seule la correction d’une adresse existante est concernée. Chaque champ exige sa propre preuve explicite et actuelle. Une seule des sources autorisées suffit en l’absence de contradiction.

| Fiche | Champs autorisés | Source admise |
| --- | --- | --- |
| Entreprise | Site web, ville, activité, téléphone standard, adresse email standard | Site officiel de l’entreprise uniquement |
| Personne | Fonction actuelle dans l’entreprise ciblée, URL du profil LinkedIn personnel, email professionnel nominatif | Site officiel de l’entreprise ou profil LinkedIn personnel vérifié |

Le site doit attribuer la valeur sans ambiguïté au contact concerné. Pour LinkedIn, ouvrir le profil individuel et vérifier l’identité et le rattachement actuel à l’entreprise ciblée dans les expériences professionnelles. Une correspondance de nom, un résultat de recherche ou un badge seul ne suffit pas. Le lien du profil vérifié peut lui-même être enregistré. Une information indisponible sur LinkedIn n’invalide pas une preuve officielle suffisante.

Ne retenir qu’une adresse professionnelle explicitement publiée pour cette personne dans l’entreprise ciblée. Exclure les adresses déduites, privées, génériques ou liées à un autre employeur. Les coordonnées du nouvel employeur ne remplacent jamais celles du contact pour ce parcours. Avant toute écriture personnelle, réunir les preuves des deux branches, statuer sur le départ selon FR-024 et confirmer l’éligibilité de la cible nominative selon FR-004. En cas de départ confirmé, ne pas appliquer de correction personnelle issue de ce parcours.

Conserver pour chaque modification la fiche, le champ, les valeurs avant et après, le type de source, son URL, la date de vérification et le motif. Si les preuves se contredisent ou si l’attribution reste ambiguë, conserver la valeur existante et signaler l’écart. Si le doute touche l’identité ou la cible d’envoi, suspendre le dossier pour examen.

Un changement d’adresse nominative avant engagement invalide la cible et les validations précédentes. Réserver la nouvelle adresse et refaire les contrôles de FR-004, dont la vérification positive de cette adresse exacte. Ne pas transférer le verdict de l’ancienne adresse. Avant de poursuivre, obtenir du vérificateur nominatif un nouveau résultat ok daté pour la nouvelle adresse et la révision courante. Un verdict invalid confirmé pour cette demande bloque le dossier. Dans tous les autres cas sans ok valide, notamment si la preuve manque, a expiré ou concerne une autre clé ou révision, suspendre pour examen sans envoi. Si la nouvelle adresse est bloquée, ne pas envoyer à l’ancienne. Toute transmission potentiellement engagée relève de FR-022.

#### Choix de la proposition commerciale et rédaction du message

Le mode commercial suit les règles de sélection du processus, du bénéfice et du niveau A, B ou C. En mode orientation_standard, appliquer les adaptations de FR-024 aux exigences FR-011 à FR-016. Le niveau C reste un premier email commercial nominatif à une personne dont la fonction est inconnue.

**FR-011 — Choisir un processus métier et expliquer la valeur de son amélioration**

Enrich retient un seul processus métier pertinent pour l’activité et la fonction connue. La décision indique le point de départ, le résultat visé et la façon dont les informations recueillies à une étape influencent les décisions suivantes. Les tâches repérées par le chercheur servent à évaluer la faisabilité en interne. La décision répond aux questions suivantes.

- Quelles données faut-il réunir en premier, comment les structurer pour relier les étapes et quels écarts faut-il faire vérifier ?
- Quelle règle métier l’agent IA devrait-il appliquer à ces données ?
- Quelle action pourrait-on lui confier et quel résultat faudrait-il vérifier ?
- Quelle décision resterait sous la responsabilité d’une personne ?

La disponibilité et la qualité des données internes de l’entreprise restent à confirmer. Enrich doit les présenter comme des hypothèses.

**FR-012 — Choisir un seul bénéfice à mettre en avant**

Enrich doit choisir le bénéfice que les informations du dossier permettent le mieux de justifier parmi les quatre possibilités suivantes.

1. Augmenter la capacité de traitement avec les mêmes moyens.
2. Développer les ventes.
3. Réduire les charges liées à l’activité.
4. Se différencier de la concurrence par la valeur apportée au client final.

La numérotation ne donne aucune priorité. Enrich écarte les tâches incompatibles avec les contraintes ou les responsabilités établies et les besoins déjà entièrement couverts. Il note sur deux le rapport entre la tâche et l’activité connue et sur deux le lien entre la tâche et le bénéfice. Un zéro sur un axe écarte la proposition. Les informations facultatives manquantes restent neutres à toutes les étapes. Chacun des quatre angles peut obtenir 4/4, quel que soit le niveau de personnalisation.

Enrich retient le meilleur total, puis, à score égal, la proposition qui dépend du moins de conditions non confirmées indispensables au bénéfice. Si plusieurs angles restent à égalité, Enrich les départage de façon reproductible à partir de l’identifiant immuable du parcours et de chaque angle finaliste. Chaque angle compte une seule fois. Ni l’ordre des propositions, ni les choix antérieurs, ni un objectif de répartition ne doivent influencer le résultat. Conserver les motifs, les finalistes et la décision.

Le premier email commercial doit expliquer ce que l’entreprise pourrait gagner en intégrant un système d’IA sur mesure au processus retenu. La formation et le conseil peuvent accompagner l’adoption de ce système.

**FR-013 — Vérifier que la décision permet de rédiger le message**

Avant la rédaction, Enrich doit enregistrer les raisons du choix commercial, les faits établis, les hypothèses, le niveau de personnalisation et la version du profil commercial à utiliser.

- Si aucun processus crédible ne se dégage ou si la décision est incomplète, Enrich inscrit « Décision inexploitable » et le motif dans Twenty. Il clôt le dossier sans rédiger de message.
- Si le profil commercial requis est indisponible, Enrich suspend uniquement le dossier concerné pour examen. Les autres contacts peuvent être traités.

**FR-014 — Partager la même version du profil commercial entre le décideur, l’auteur et le relecteur**

Quel que soit le bénéfice choisi, le décideur commercial, l’auteur et le relecteur indépendant doivent travailler à partir du même dossier, de la même version du profil commercial et des consignes propres au bénéfice retenu.

Enrich associe à chaque dossier la version active du profil commercial dès son ouverture. Une nouvelle version s’applique aux nouveaux dossiers. Un dossier en cours conserve sa version, y compris après une interruption ou une correction, tant qu’elle reste disponible.

Sur un dossier ouvert, si cette version est retirée avant tout engagement certain ou possible, suspendre le dossier pour examen et invalider la validation précédente. Après choix d’une version disponible, ouvrir une seule nouvelle révision du même parcours, même si le texte précédent était en V3. Conserver l’historique et le compteur technique. Recontrôler la cible, réévaluer la décision commerciale, rédiger une V1 avec deux corrections disponibles pour cette révision, puis refaire la revue et les contrôles avant envoi. Dès qu’un engagement est certain ou possible, appliquer FR-022 sans changer de profil. Si FR-019 a établi durablement la clôture sans appel et que la sélection reste active, cet engagement historique ne bloque plus le remplacement du profil retiré. Conserver la tentative close et exiger une nouvelle tentative pour tout départ ultérieur. Conserver la référence du profil de chaque message déjà envoyé sans déclencher de nouvel envoi.

**FR-015 — Adapter le message aux informations disponibles**

L’email doit avoir un objet non vide et un texte en français naturel de 120 mots maximum, hors signature. Dans le premier email commercial, l’objet et le corps portent sur un processus métier. Avant la demande finale, le lecteur doit comprendre le point de départ, le résultat visé et comment les données organisées en amont aident à décider en aval avec l’appui de l’IA. Une opération isolée ou une liste de fonctionnalités ne suffit pas. Le message explique un seul bénéfice et se termine par une seule demande. Toute affirmation sur l’entreprise doit s’appuyer sur une source officielle à jour. Les promesses de résultat sans fondement sont interdites. L’objet et le corps du premier email ne doivent jamais présenter la prestation comme gratuite, même indirectement.

| Ce que l’on sait | Comment présenter le processus | Que demander au destinataire ? |
| --- | --- | --- |
| Le site officiel confirme un fait pertinent et la fonction du destinataire est connue. | Relier ce fait au processus envisagé, sans supposer comment l’entreprise travaille en interne. | Proposer un aperçu de la façon dont les données et l’IA pourraient soutenir le processus métier concerné, ou inviter à en discuter. Choisir une seule demande. |
| La fonction et le secteur sont connus, sans fait précis sur l’entreprise. | Présenter un processus plausible dans ce métier. | Demander si son amélioration est pertinente pour le destinataire. |
| L’activité de l’entreprise est connue, mais la fonction du destinataire est inconnue. | Décrire le processus et le bénéfice assez précisément pour que le lecteur reconnaisse le métier concerné. | Demander à qui s’adresser, sans supposer que le destinataire est responsable du processus. |

**FR-016 — Contrôler le message complet et le faire relire**

Une fois le message assemblé, Enrich doit vérifier son objet, sa longueur, son destinataire et la présence de la demande finale. Un relecteur indépendant de l’auteur examine ensuite la fidélité aux sources, la continuité du processus et la contribution de l’IA dans le corps du message commercial, la cohérence avec le bénéfice choisi, la clarté du texte, l’absence de toute promesse de gratuité et la pertinence de la demande au regard du tableau de la FR-015.

Le même relecteur examine le message commercial successivement du point de vue du destinataire, selon les responsabilités documentées du Buyer Persona, puis du point de vue de la direction commerciale, selon le positionnement de l’offre. Il rend un seul verdict motivé. Les hypothèses sur le destinataire ne suffisent jamais à justifier un refus.

Même si le message commercial respecte les contrôles formels, le relecteur peut le refuser pour manque d’intérêt commercial démontrable. Il examine la réflexion ouverte par le message, la crédibilité de la démarche, la valeur perceptible pour le lecteur et la raison de poursuivre l’échange au niveau prévu par FR-015. Il doit localiser le défaut, expliquer sa conséquence pour le lecteur et indiquer une correction possible à partir du dossier. Une préférence de style ou une prédiction de réponse ne justifie aucun refus. Cette règle ne concerne pas la demande de remplacement en boîte standard.

Le relecteur doit expliquer pourquoi il accepte le message ou demande des corrections. Si l’erreur concerne l’identité du destinataire ou le contexte du message, Enrich suspend le dossier pour examen humain.

**FR-017 — Limiter les corrections à deux après le premier texte**

Dès la première revue et à chaque refus rédactionnel, le relecteur regroupe tous les défauts constatés. Chaque observation contient le passage ou l’emplacement de l’omission, la faiblesse identifiée, sa conséquence pour le lecteur et une directive de correction. Enrich transmet ces observations à l’auteur tant qu’il reste une correction. Celui-ci peut corriger le message deux fois au maximum par révision du parcours. Un refus rédactionnel ne crée jamais de révision. Chaque version corrigée repasse tous les contrôles et fait l’objet d’une nouvelle relecture indépendante.

Si la deuxième correction est refusée, Enrich inscrit « Erreur de rédaction » dans Twenty, conserve les dernières observations et clôt le dossier sans envoi. Une panne technique ne réduit pas le nombre de corrections restantes.

**Validation technique commune aux six rôles**

Enrich vérifie les entrées avant d’appeler un agent et ses sorties avant de les transmettre. Une entrée invalide empêche l’appel. Pour une réponse mal structurée, Enrich indique les champs en erreur et accorde au même agent deux corrections de format au maximum après sa réponse initiale. Le compteur est indépendant des corrections de rédaction de FR-017 et des reprises de FR-022. Il persiste après interruption pour la même réponse attendue.

Après deux corrections de format infructueuses, suspendre le dossier, consigner l’incident technique dans le journal et dans Twenty puis passer au contact suivant selon FR-005. Une incohérence d’identité ou de version relève de l’examen humain. Si le Sender a pu transmettre le message, appliquer FR-022 en priorité, sans rejouer l’envoi.

**FR-018 — Envoyer le message validé sans approbation humaine**

Une fois le message accepté par la revue indépendante et les contrôles finaux réussis, Enrich doit l’envoyer automatiquement, sans demander d’approbation humaine.

Toute modification de l’objet, du texte ou du destinataire annule les validations précédentes. Le message doit alors être validé de nouveau. Lorsqu’une personne résout une anomalie, le traitement reprend à l’étape des contrôles nécessaires. Son intervention ne permet d’en ignorer aucun.

#### Envoi et reprise après une interruption

**FR-019 — Vérifier les conditions d’envoi au dernier moment**

Pendant un créneau autorisé, Enrich doit vérifier de nouveau le plan d’envoi, le maintien de la sélection initiale et le statut « En traitement » dans Twenty pour ce même parcours, l’éligibilité du contact et le nombre de places restantes. Il doit aussi s’assurer que l’adresse, l’objet et le texte correspondent exactement à la version validée.

Si une désinscription applicable est enregistrée avant l’engagement, annuler le départ, libérer la place non engagée et afficher le motif dans Twenty. Cette règle couvre aussi la personne d’origine en mode orientation_standard. Arbitrer la désinscription et l’engagement dans le même ordre durable, indépendamment de la génération de sélection. Si cet ordre ne peut être garanti, désactiver le départ. Après engagement, conserver la tentative, appliquer FR-022 et interdire tout nouveau départ concerné.

Si le consultant retire la sélection avant engagement, annuler le départ et libérer la place sans écraser le choix du consultant. Si une transmission a déjà pu avoir lieu, conserver la tentative et appliquer FR-022. Pour chaque génération de sélection, le premier enregistrement durable entre retrait et engagement fait foi, même après la dernière lecture de Twenty. Un retrait enregistré en premier interdit tout appel. Un engagement enregistré en premier ne peut plus être annulé par un retrait, même si celui-ci précède l’appel. Informer le consultant de cette issue sans promettre l’annulation. Si cet ordre ne peut être garanti, désactiver le départ.

Avant de transmettre le message, Enrich réserve une place et enregistre la date et l’heure de la tentative. Si le créneau se termine ou si aucune place n’est disponible, Enrich attend le prochain créneau disposant d’une place et refait ces vérifications. Le départ est daté au lancement de l’appel fournisseur, dans le fuseau du plan, début inclus et fin exclue. Vérifier la plage à l’engagement puis au lancement. Si la plage réservée a expiré entre les deux, seul le processus qui vient de s’engager peut clore la tentative sans appel et libérer sa place dans une même transaction. Ne jamais réutiliser cette tentative. Après confirmation durable de cette clôture, une nouvelle tentative exige une sélection toujours active, une nouvelle place et tous les contrôles au prochain créneau. Une tentative ainsi close ne constitue plus un engagement en cours ni une transmission possible pour la suite du parcours. Après incident sans cette preuve, rapprocher uniquement.

**FR-020 — Vérifier les domaines interdits et les envois antérieurs**

Seul l’agent chargé de l’envoi est autorisé à transmettre l’email. Juste avant l’envoi, il doit effectuer deux contrôles dans cet ordre.

1. Comparer le domaine de l’adresse à la liste fournie par le consultant, sans distinguer les majuscules des minuscules. L’interdiction d’un domaine s’étend à tous ses sous-domaines.
2. Rechercher l’adresse exacte, après le traitement décrit dans la FR-004, dans le journal global d’Enrich et dans les messages envoyés de tous les comptes Thunderbird concernés. La recherche couvre les destinataires directs, les personnes en copie et, lorsque l’information est disponible, les personnes en copie cachée.

Tout envoi antérieur à cette adresse compte, même si l’objet, la fiche de contact ou la campagne étaient différents.

**FR-021 — Décider de l’envoi et enregistrer son résultat**

Si le domaine est interdit ou si un envoi antérieur est confirmé, Enrich bloque l’envoi et consigne le motif. Si la liste des domaines ou l’historique des envois est inaccessible, incomplet ou ambigu, Enrich suspend le dossier sans envoyer le message.

Lorsque tous les contrôles sont satisfaisants, l’agent transmet le message une seule fois via Thunderbird. Enrich conserve la référence reçue, l’heure et le résultat de la tentative. Il inscrit l’acceptation ou le refus confirmé du fournisseur sur la fiche de la personne dans Twenty. L’acceptation indique que le fournisseur a pris le message en charge. Enrich ne peut indiquer « livré » qu’après avoir reçu une preuve de livraison.

Dès le premier refus confirmé, Enrich consigne dans son historique et sur la fiche Twenty la date, le motif et la référence disponible. Si le refus concerne le destinataire, enregistrer « Refus lié au destinataire ». Si le refus concerne l’expéditeur, enregistrer « Incident expéditeur » sans dégrader la validité de l’adresse du contact. Si le fournisseur confirme le refus sans en préciser l’origine, consigner « Refus de cause indéterminée ».

Dans les trois cas, terminer la tentative sans renvoi et passer au contact suivant après confirmation du report selon FR-005. Aucun seuil de refus ni suspension automatique du compte par Enrich. Les restrictions imposées par le fournisseur restent applicables.

**FR-022 — Reprendre le traitement sans risquer un double envoi**

Après une interruption, Enrich doit reprendre à la dernière étape dont le résultat est certain. Il conserve les décisions et les validations qui restent valables.

- En cas de panne technique temporaire du Sender avant tout engagement certain ou possible, autoriser au maximum trois reprises automatiques du même parcours. Attendre successivement 5, 15 et 60 minutes à compter du dernier échec. Conserver le compteur et l’échéance après redémarrage ou changement de jour. Une suspension explicite, un blocage ou un refus ne déclenche aucune de ces reprises.
- Si le créneau est fermé ou le plafond atteint à l’échéance, reporter la reprise au prochain créneau disponible sans consommer d’essai supplémentaire. Refaire tous les contrôles avant départ. Après l’échec de la troisième reprise, suspendre le dossier, consigner le motif et passer au contact suivant conformément à FR-005.
- Si le message a peut-être déjà été transmis, Enrich demande confirmation au fournisseur sans renvoyer le message.
- Si le doute persiste, le dossier reste suspendu pour examen humain. L’adresse reste bloquée pour toutes les fiches et toutes les campagnes.
- Si le résultat est connu et que seule sa mise à jour dans Twenty a échoué, Enrich répète uniquement cette mise à jour avec la référence de la tentative initiale.

**FR-023 — Permettre au consultant de suivre chaque dossier dans Twenty**

Le consultant doit pouvoir consulter l’état du dossier et comprendre pourquoi le traitement a progressé, s’est arrêté ou a été suspendu. Il doit retrouver les preuves recueillies, la décision commerciale, les versions utilisées, les corrections, les conclusions des relectures et la chronologie des tentatives d’envoi.

Le champ « Statut de prospection » présente les dix valeurs suivantes. Le détail de prospection accessible depuis la fiche précise le motif, l’étape et les références.

| Statut | Signification |
| --- | --- |
| Non sélectionné | Valeur initiale ou sélection retirée |
| Prêt à envoyer | Sélection explicite en attente de prise en charge |
| En traitement | Parcours actif de la personne sélectionnée |
| En attente | Quota, créneau ou reprise technique prévue |
| Envoyé | Acceptation confirmée par le fournisseur, sans présumer la livraison |
| Bloqué | Départ interdit ou clôture sans envoi, avec motif précis, dont « Décision inexploitable » |
| À examiner | Intervention humaine requise, notamment pour une transmission durablement incertaine |
| Erreur de rédaction | Troisième version refusée après deux corrections |
| Refus destinataire | Refus confirmé lié au destinataire |
| Incident expéditeur | Refus confirmé lié à l’expéditeur |

Un refus confirmé de cause indéterminée apparaît sous « À examiner » avec son motif exact. Il clôt la tentative et permet de passer au contact suivant. Un résultat incertain reste distinct et impose FR-022.

Twenty doit permettre de distinguer les situations suivantes.

- **Avant l’envoi** — Message en préparation, attente liée au quota, reprise technique prévue avec son rang et son échéance, attente d’un créneau ou place réservée pour l’envoi.
- **En cas d’interruption** — Dossier suspendu ou traitement terminé sans envoi.
- **Après une tentative** — Résultat encore incertain, refus lié au destinataire, incident expéditeur, refus de cause indéterminée, acceptation du fournisseur ou mise à jour de la fiche encore en attente.

En mode orientation_standard, afficher le destinataire effectif, le motif de l’orientation et le résultat de la vérification sur le parcours de la personne sélectionnée. Préserver son adresse nominative dans Twenty.

Afficher séparément dans Twenty le résultat de l’invitation LinkedIn selon FR-025, son motif, la date de tentative et la référence lorsqu’elles existent. Une limite LinkedIn atteinte ne place jamais le parcours email en attente.

Enrich ne doit envoyer aucune relance automatique au contact.

**FR-024 — Demander un autre interlocuteur à l’entreprise initiale**

**Déclenchement.** Avant rédaction, activer orientation_standard uniquement si le profil LinkedIn identifié établit la fin du poste dans l’entreprise initiale et un poste actuel chez un autre employeur. Une absence de profil, une homonymie, une panne ou deux postes simultanés ne prouvent pas le départ. Un départ certain sans nouvel employeur établi nécessite un examen humain. Une incohérence découverte en revue reste soumise à FR-016. Si une soumission est déjà engagée ou possible, appliquer FR-022 sans réorientation.

**Cible.** Conserver la personne sélectionnée comme origine du parcours et neutraliser son profil commercial individuel. Annuler la cible nominative non engagée, invalider le texte et ses validations. Ne pas envoyer d’email à la personne partie ni prospecter le nouvel employeur. Une désinscription ou une exclusion du contact, de l’entreprise ou de la cible interdit cette orientation.

Avant rédaction, réserver une seule boîte générale explicitement publiée sur le site officiel actuel de l’entreprise initiale. Suspendre pour examen si la boîte est absente, ambiguë ou si le nom recherché ou le sujet métier ne sont pas établis. Ne jamais deviner une adresse ni revenir à l’adresse nominative.

**Message.** Le décideur fournit le nom attesté, le sujet métier étayé par l’activité de l’entreprise et les références correspondantes, sans classement des angles. Rédiger en français, avec un objet, au plus 120 mots hors signature et une seule demande de mise en relation. Ne mentionner ni LinkedIn ni le départ. Aucune offre ni promesse de bénéfice. La boîte standard ne déclenche aucune invitation. Le profil personnel identifié relève séparément de FR-025. Maintenir la version du profil commercial, les contrôles formels, la revue indépendante et les règles de correction et d’envoi de FR-017 et FR-018.

Exemple fictif

> **Objet — Développement commercial**
>
> Bonjour,
>
> Je souhaitais joindre Mme Amrani au sujet du développement commercial et des possibilités offertes par l’intelligence artificielle.
>
> Pourriez-vous m’indiquer à qui je pourrais m’adresser à sa place ?

**Vérification et départ.** Le Sender vérifie la boîte standard exacte pour la révision en cours. Seul un résultat ok sans ambiguïté permet de poursuivre. Un résultat invalid bloque. Un résultat unknown, manquant, contradictoire ou indisponible suspend. Un verdict catch_all impose un examen humain, sans relance automatique du contrôle. Après examen, exiger un nouveau verdict ok cohérent. Pour les adresses nominatives, conserver le contrôle positif de FR-004.

Appliquer FR-002 à FR-005 et FR-019 à FR-023 au parcours avec la boîte standard comme destinataire effectif. Recontrôler les exclusions, le domaine, les antécédents globaux, la sélection du contact d’origine, le créneau et la capacité. Décompter une seule place pour le départ effectif.

**FR-025 — Inviter le contact dès identification de son profil LinkedIn**

Dès que le profil personnel du contact est identifié sans ambiguïté, demander une invitation automatique sans note si LinkedIn le permet. L’identification suffit. Ne pas attendre la confirmation du poste actuel, la décision commerciale, la rédaction, la revue ni le résultat de l’email. Cette règle s’applique aussi lorsque le contact identifié a changé d’employeur. Un profil absent ou ambigu ne fournit aucune cible.

Respecter la disponibilité effective du compte LinkedIn. Si la limite est atteinte, ignorer l’invitation pour ce contact et poursuivre le parcours normal, sans attente, file de rattrapage ni nouvelle tentative le lendemain. Le plafond email de FR-001 reste indépendant. Ne fixer aucun nombre d’invitations dans Enrich.

Ne pas répéter une demande déjà engagée en cas de reprise, de doublon ou de réponse perdue. Ne joindre aucun message et ne relancer personne. Une indisponibilité ou un refus LinkedIn n’interrompt pas le traitement de l’email. Tant qu’une intégration compatible avec l’automatisation sans approbation individuelle n’est pas disponible, laisser cette action désactivée.

### Key Entities

- **Plan d’envoi** — Expéditeur, calendrier local, plafond et solde du jour, indépendants de la campagne d’origine.
- **Parcours** — Une personne sélectionnée, son entreprise initiale, le mode, le destinataire effectif, l’adresse réservée, les étapes datées, leur issue et le motif de reprise ou d’arrêt.
- **Dossier de référence** — Preuves communes à l’entreprise, éléments propres au poste, historique des modifications et points à vérifier.
- **Décision commerciale** — Processus, début, résultat visé, données reliant les étapes, angle, justification, niveau de personnalisation et profil versionné qui guident chaque version du message.
- **Message et revue** — Objet, corps, destinataire, observations et verdict propres à chaque version.
- **Tentative** — Départ unique lié à l’adresse, au message validé et au jour du plan, avec sa réservation, ses références et ses confirmations.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** — Sur une recette de 100 fiches dont 20 doublons répartis entre plusieurs campagnes, aucune adresse ne reçoit deux soumissions. Aucun départ hors plage, en dépassement du plafond ou à destination d’une adresse exclue. Vérifier le solde du scénario 9 de la première histoire pour chaque origine de refus de FR-021, puis après reprise. Vérifier la réservation préalable du scénario 8. Fermer la plage entre engagement et appel. Exiger zéro appel et libération sur clôture durable sans appel, ou maintien de la place et rapprochement seul si la preuve manque.
- **SC-002** — Sur 12 dossiers exploitables couvrant les quatre angles et les trois niveaux d’information, les 12 messages validés respectent leur niveau de preuve et comportent une seule demande. Au moins 10 sur 12 permettent à deux lecteurs métier d’identifier indépendamment le même processus et le même bénéfice à partir du corps seul, puis la même suite attendue à la lecture de la demande finale.
- **SC-003** — Sur onze corrections valides et distinctes, appliquer et tracer les cinq champs entreprise confirmés par le site et les trois champs personnels testés séparément avec chacune des deux sources. Refuser toute correction fondée seulement sur la presse, un homonyme, un profil ambigu, un email reconstitué ou une contradiction non résolue. Vérifier la nouvelle réservation et les contrôles FR-004 après changement d’adresse. Avec une proposition personnelle déjà prête, retarder la preuve du départ. Vérifier zéro écriture personnelle, même transitoire, avec ou sans nouvel employeur établi.
- **SC-004** — Sur un cycle complet de limitation, épuisement et renouvellement du quota, zéro dépense et zéro conclusion d’absence de résultat imputable à l’attente.
- **SC-005** — Reproduire les trois interruptions du test indépendant de l’histoire 4 — avant engagement, après appel avec réponse perdue, puis après confirmation avant report dans Twenty. Dans chaque cas, aucune resoumission et aucune perte de référence connue. Une fois les reports rétablis, le consultant retrouve en moins de deux minutes par dossier son état et la raison du départ ou du blocage.
- **SC-006** — Sur dix dossiers valides sans anomalie, avec dix places et un créneau suffisant, les dix départs se font sans approbation humaine. Aucun texte refusé ou modifié depuis validation ne part. Retirer le profil en V1, V2 puis V3 sur trois dossiers ouverts. Rejouer chaque résolution et vérifier une seule nouvelle révision, un nouveau texte V1 et le maintien des reprises techniques déjà consommées.

- **SC-007** — Tester FR-024 séparément des 12 cas commerciaux de SC-002. Avec départ confirmé, boîte unique, verdict ok et contrôles satisfaits, obtenir une seule demande d’orientation à l’entreprise initiale. Pour une boîte absente, ambiguë, exclue, déjà contactée, partagée avec un parcours engagé ou sans verdict positif, obtenir zéro nouvelle soumission. Vérifier le motif dans Twenty. Après une tentative incertaine, rapprocher uniquement la tentative initiale.

- **SC-008** — Simuler un profil identifié alors que la vérification du poste et l’analyse des publications sont encore en attente, un contact identifié ayant changé d’employeur, une identité ambiguë, une limite atteinte, un redémarrage après perte de réponse et une intégration indisponible. Les deux premiers cas permettent chacun une invitation sans note si la capacité est disponible. Aucun envoi à un homonyme, aucune répétition et aucun rattrapage après épuisement du quota. Vérifier que le parcours email suit ses propres règles dans chaque cas.

## Assumptions

Le consultant a confirmé le départ automatique des emails validés. Les cas d’examen humain restent soumis aux règles ci-dessus.

- L’ancienneté du statut détermine l’ordre de passage. Si sa date manque, classer la fiche après celles qui sont datées. Aucune limite par entreprise ne s’ajoute au plafond journalier. La comparaison et la vérification positive suivent les [règles de la recherche par secteur](../001-recherche-par-secteur/spec.md).
- Le parcours de recherche de la FR-007 est retenu avec un plafond de 20 recherches ou consultations nouvelles par dossier, dans la limite du solde gratuit réel. Les délais et quotas viennent du compte actif. Les informations officielles sont revérifiées après 30 jours, les offres d’emploi sont retenues sur 90 jours et les autres événements sur 12 mois. Un fait non daté ne peut être présenté comme récent.
- La liste des champs de la FR-010 est limitative. La boîte standard ne remplace jamais l’adresse nominative dans la fiche personne. Elle sert de destinataire uniquement selon FR-024. Le consultant fournit la liste des domaines interdits et le périmètre complet des comptes utilisés pour sa prospection, y compris les comptes précédemment utilisés. L’absence de périmètre confirmé suspend les départs.
- La V1 limite le corps à 120 mots hors signature et autorise deux corrections rédactionnelles. Les volumes de recette sont validés.
- Conserver les dossiers clos pendant 12 mois puis supprimer les pièces de travail. Conserver séparément le minimum nécessaire au blocage des doublons et désinscriptions pendant toute la durée de la prospection. Aucun dossier incertain ne doit expirer automatiquement.
- Le suivi des réponses, les séquences de relance et les changements au processus d’import des campagnes restent hors périmètre.
