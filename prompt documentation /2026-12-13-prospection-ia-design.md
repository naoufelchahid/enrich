# Prospection IA auprès des PME marocaines

**v0.4 · 14 décembre 2026 · Document de cadrage pour la rédaction des spécifications**

## 1. Finalité

Enrich prépare et envoie, au nom d’un consultant, un premier email personnalisé à chaque contact éligible sélectionné dans Twenty. Le message vise à ouvrir une discussion sur une tâche métier que l’entreprise pourrait confier en partie à un système agentique sur mesure.

Enrich traite **un seul contact à la fois**. Il enregistre le résultat de l’envoi ou le motif d’arrêt dans Enrich et Twenty avant de passer au contact suivant. Une même adresse reçoit au plus un email, toutes campagnes confondues, sans relance automatique.

## 2. Positionnement commercial

L’offre comprend trois prestations qui concourent à une même finalité.

- **Formation à l’IA** — préparer les équipes à utiliser et à superviser le futur système.
- **Conseil et conduite du changement** — définir les processus concernés, les responsabilités et les conditions d’adoption.
- **Conception et déploiement de systèmes agentiques sur mesure** — permettre à un agent IA d’exécuter une partie d’une tâche métier à partir de données organisées, dans les limites fixées par l’entreprise.

La formation et le conseil peuvent intervenir en amont selon les besoins de l’entreprise. Le premier email présente le système agentique sur mesure à travers le bénéfice métier attendu.

Un seul des quatre angles commerciaux guide la présentation du système agentique.

| Angle | Bénéfice recherché |
|---|---|
| Gains de productivité | Accroître la capacité de traitement à ressources constantes. |
| Levier de croissance | Développer les possibilités de vente. |
| Optimisation des charges | Réduire les dépenses liées à l’activité. |
| Avantage concurrentiel | Différencier la valeur apportée au client final. |

Les données organisées constituent le socle commun aux quatre angles. La conception du système envisagé relie les informations nécessaires, les règles métier, les actions confiées à l’agent et les décisions qui restent sous contrôle humain. La disponibilité et la qualité des données internes du prospect restent à confirmer.

## 3. Architecture et responsabilités

Enrich orchestre un **graphe Zeroshot par contact**. QueueCtl planifie les tâches et leurs reprises sans exécuter deux parcours en parallèle. Enrich conserve l’état du traitement et applique en Python les règles de gestion et les contrôles automatisés.

Cinq agents interviennent dans le même graphe.

| Agent | Responsabilité |
|---|---|
| Recherche | Constituer un dossier fiable sur l’entreprise et le contexte professionnel du contact. |
| Stratégie commerciale | Identifier une tâche pertinente et recommander un angle en justifiant le lien entre la tâche, le système envisagé et le bénéfice attendu. |
| Writer | Rédiger le message et le corriger à partir des observations reçues. |
| Reviewer | Examiner le message dans une session indépendante et motiver son acceptation ou les corrections demandées. |
| Sender | Contrôler les domaines interdits et les envois antérieurs, puis envoyer le message validé via le MCP Thunderbird. |

Un seul Writer et un seul Reviewer couvrent les quatre angles. Enrich leur transmet le même profil commercial versionné et le même dossier de référence. L’angle détermine les consignes propres au bénéfice retenu. Le niveau d’information disponible détermine ce que le message peut affirmer et la nature de la question posée.

Le Sender est le seul composant autorisé à envoyer un email. Il intervient après validation du message et contrôle final des conditions d’envoi.

## 4. Parcours d’un contact

### Sélection et éligibilité

**L’envoi fonctionne indépendamment des campagnes.** Le plan d’envoi fixe l’expéditeur, les jours, les créneaux, le fuseau horaire et le budget journalier en nombre d’emails.

Enrich sélectionne dans Twenty uniquement les contacts au statut **« Prêt à envoyer »**, dans la limite du budget restant. Ce statut autorise le début du parcours. Le message doit encore être rédigé et validé. Pour calculer le solde, Enrich déduit du budget les envois acceptés et les départs réservés ou incertains du jour, sans compter deux fois une même tentative.

Enrich prend un contact à la fois et réserve son adresse normalisée pour toutes les fiches qui la partagent. Il contrôle l’adresse vérifiée, les exclusions, les désinscriptions, les domaines interdits et l’historique des envois. Un arrêt avant envoi libère la place pour un autre contact. La sélection cesse dès que le budget est épuisé ou qu’il ne reste aucun contact éligible.

### Recherche et personnalisation

#### Parcours de recherche proposé, à valider

L’agent compare la raison sociale, la ville et l’activité avec les données de Twenty pour écarter les homonymes. Il conserve pour chaque élément l’URL, la date de consultation et, si disponibles, les dates de publication et de l’événement.

1. **Site officiel de l’entreprise.** Identifier le domaine et le plan de site (sitemap). Si le sitemap est absent, suivre les liens de navigation. Consulter dans l’ordre les pages Contact, À propos, Produits et services, Offres, puis Références, Actualités et Carrières. Relever les coordonnées, les activités et les marchés servis.
2. **Recrutement au Maroc.** Rechercher les annonces récentes sur ReKrute, Emploi.ma et les sites spécialisés du secteur. Relever les postes, les missions récurrentes et les compétences demandées pour formuler des hypothèses sur les besoins en ressources.
3. **Salons professionnels.** Consulter les programmes et les listes d’exposants des éditions récentes. Distinguer une présence confirmée d’une participation annoncée et relever les offres présentées.
4. **Presse récente.** Rechercher les lancements, ouvertures de sites, partenariats et investissements. Comparer la date de publication à celle du fait pour écarter les reprises d’anciennes annonces.
5. **Pistes complémentaires proposées.** Examiner les appels d’offres publics, les études de cas de partenaires et les publications des fédérations professionnelles pour repérer des projets ou des contraintes métier à vérifier.

Après consultation du site officiel, l’agent poursuit les étapes dans cet ordre jusqu’à identifier une tâche crédible ou atteindre le budget de recherche. Il peut réutiliser les sources encore à jour du dossier commun de l’entreprise. Les informations propres à une fonction restent distinctes.

#### Respect de l’offre gratuite TinyFish

Enrich espace chaque requête Search ou Fetch selon les limites du compte gratuit. Il conserve le prochain instant autorisé entre les requêtes, y compris lors des reprises et des changements de contact. En cas de réponse HTTP 429, il respecte `Retry-After` ou augmente progressivement le délai si cette indication manque. Si le solde gratuit est inconnu ou épuisé, il suspend les appels jusqu’à vérification ou renouvellement, sans engager de frais. Une panne ou une attente de quota reste distincte d’une absence de résultat.

#### Mise à jour des fiches Twenty

Après la recherche, **le site officiel de l’entreprise est l’unique source de vérité**. Avant la décision commerciale, Enrich complète les champs manquants et actualise les données obsolètes uniquement si le site confirme la nouvelle valeur. Il conserve l’ancienne valeur, la nouvelle, l’URL et la date de vérification. Toute nouvelle adresse repasse les contrôles d’éligibilité.

Les sources externes orientent les recherches et les hypothèses. Elles ne suffisent ni pour modifier une fiche ni pour affirmer un fait dans le message. Si le site est inaccessible, ambigu ou silencieux sur un champ, Enrich conserve la valeur existante et signale le point à vérifier.

#### Personnalisation

La personnalisation dépend des informations fiables disponibles.

- **Fait vérifié sur l’entreprise et fonction connue** — un fait propre à l’entreprise peut étayer la tâche proposée.
- **Fonction et secteur connus sans fait spécifique exploitable** — la tâche est présentée comme une possibilité liée au métier.
- **Activité connue et interlocuteur à identifier** — le message situe brièvement la tâche et le bénéfice envisagé pour demander une orientation vers la personne compétente.

Si aucune tâche crédible ne se dégage, l’agent le signale à l’étape de décision commerciale.

### Décision commerciale

À partir du dossier, l’agent Stratégie commerciale recommande une seule combinaison de tâche et d’angle. Il précise les informations dont le système aurait besoin, l’action envisagée, le résultat à vérifier et la part de contrôle humain. Il distingue les éléments sourcés des hypothèses sur le fonctionnement interne de l’entreprise.

Enrich vérifie que la décision est complète et que le profil correspondant existe. Il conserve la justification et la version du profil avant de lancer la rédaction. Si la décision est inexploitable, notamment faute de tâche crédible, Enrich inscrit le statut **« Décision inexploitable »** dans Twenty, consigne le motif et passe au contact suivant sans rédaction ni envoi. Un profil indisponible suspend uniquement le dossier concerné pour examen humain.

### Rédaction et validation

Le Writer produit un objet et un email bref en français naturel. Le message relie une tâche à un bénéfice du système agentique et se termine par une seule demande adaptée au destinataire. Il évite les affirmations non vérifiées sur l’entreprise et les promesses de résultat sans fondement.

Enrich assemble le message définitif et contrôle sa conformité formelle. Le Reviewer vérifie la fidélité aux sources, la cohérence avec l’angle retenu, la clarté et la pertinence de la demande. Pour une demande d’orientation, il vérifie que la tâche permet d’identifier le bon interlocuteur sans supposer les responsabilités du destinataire.

Les défauts rédactionnels donnent lieu à une boucle de correction limitée. Chaque version corrigée repasse les contrôles et la revue. Si la boucle se termine sans validation, Enrich inscrit le statut **« Erreur de rédaction »** dans Twenty, conserve les dernières observations et passe au contact suivant sans envoi. Une erreur de destinataire ou de contexte entraîne un examen humain. Toute modification du texte ou du destinataire invalide les validations précédentes.

### Envoi et traçabilité

Après validation du message, Enrich attend un créneau disponible. Il vérifie à nouveau le statut Twenty, l’éligibilité, le destinataire, la version validée et le solde journalier. Il réserve le départ et enregistre la tentative avant toute soumission.

Juste avant l’envoi, l’agent Sender effectue les contrôles suivants.

1. Comparer le domaine du destinataire à la liste des domaines interdits fournie par l’utilisateur. Il est proposé d’inclure les sous-domaines et d’ignorer les différences de casse.
2. Rechercher l’adresse exacte normalisée dans le journal global d’Enrich et, via le MCP Thunderbird, dans les messages envoyés de tous les comptes concernés. Vérifier également les destinataires en copie et en copie cachée lorsque ces données sont disponibles. Tout email déjà envoyé à cette adresse interdit un nouvel envoi, quels que soient la fiche, la campagne et l’objet.
3. En cas de domaine interdit ou d’envoi antérieur, bloquer le départ, consigner le motif dans Twenty et passer au contact suivant. Si la liste ou l’historique est inaccessible, incomplet ou ambigu, suspendre ce dossier sans envoyer.
4. Une fois les contrôles réussis, soumettre le message validé une seule fois via le MCP Thunderbird et enregistrer la référence retournée.

Enrich distingue l’acceptation par le fournisseur de la livraison effective. Il conserve le résultat horodaté et les références de la tentative, puis reporte le résultat confirmé sur la fiche de la personne dans Twenty.

## 5. Continuité du traitement

Enrich conserve pour chaque parcours les sources, la décision commerciale, les versions utilisées, les corrections, les validations et les événements d’envoi. Chaque arrêt ou suspension est motivé.

Une reprise repart du dernier état fiable. Elle préserve les décisions et validations encore valides. Une panne technique ne consomme aucune correction rédactionnelle. Si le créneau se ferme ou si le budget est épuisé, Enrich attend le prochain créneau disposant d’un solde et renouvelle les contrôles avant envoi.

En cas de résultat incertain après soumission, Enrich recherche une confirmation auprès du fournisseur sans relancer l’envoi. Si le doute persiste, le traitement reste suspendu pour examen humain. Une adresse associée à une tentative en cours ou incertaine reste bloquée pour toutes les fiches, même après un changement de jour. Si seul l’enregistrement dans Twenty échoue, Enrich rejoue uniquement cette écriture avec les références de la tentative initiale.

## 6. Décisions à préciser dans les spécifications

- L’ordre de sélection des contacts prêts et les règles de sélection de plusieurs personnes d’une même entreprise.
- La validation du parcours de recherche, la fraîcheur des sources, les champs modifiables dans Twenty, les délais et quotas gratuits du compte TinyFish et la conservation des données.
- Les règles de décision commerciale, les contrats de données et la gestion des versions des profils.
- Les critères de validation, les limites de correction et les modalités d’approbation humaine avant envoi.
- Les états du traitement, les réservations concurrentes, la planification et les garanties de reprise avec QueueCtl, Zeroshot, le MCP Thunderbird et Twenty.
- Le périmètre de l’historique Thunderbird et l’application de la liste des domaines interdits aux sous-domaines.
