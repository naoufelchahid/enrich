# Prompt pour Spec Kit Specify — Couverture des entreprises d’une rubrique Kerix

Rédige en français la spécification fonctionnelle de cette méthode pour Enrich. Prends les règles métier ci-dessous comme décisions acquises. Décris les parcours, les transitions observables, les exceptions et les critères d’acceptation. Utilise le vocabulaire du projet : campagne, cible, brief, admission, brouillon, créneau, worker et fiche Twenty. Distingue le fonctionnement attendu en production, les fournisseurs proposés dans la maquette et les prérequis d’intégration. Le livrable de cette étape est la spécification.

## Problème

L’opérateur part d’une rubrique d’entreprises. Il veut savoir pour combien d’entre elles il dispose réellement d’une personne joignable, qui contacter en priorité et pourquoi les autres restent sans contact fiable. Une recherche sans résultat chez un premier fournisseur ne prouve pas l’absence de contact. À l’inverse, une adresse trouvée, un intitulé de poste prestigieux ou une boîte générique ne suffisent pas à établir une admission. Relancer des acteurs pour toutes les entreprises à chaque tentative renchérit la campagne et risque de payer plusieurs fois pour le même résultat.

## Solution attendue

Prendre la rubrique Kerix comme population de référence. Confirmer le domaine de chaque entreprise, rechercher les personnes pertinentes en cascade, faire hiérarchiser les candidats par un agent natif Zeroshot et vérifier leurs emails professionnels. Dès qu’une entreprise dispose d’un contact nominatif fiable, décideur ou de repli, la retirer des prochains lots payants. Afficher la couverture réelle et les dossiers restant à traiter dans Twenty. En aval, seuls les contacts admis peuvent entrer dans la préparation des brouillons.

**Mesure principale** = nombre d’entreprises distinctes avec un décideur vérifié ou un contact de repli vérifié, divisé par le nombre d’entreprises distinctes dans la rubrique Kerix figée au départ. Une entreprise compte une seule fois, quels que soient son nombre de contacts, d’adresses et de passages. Le repère de 50 % sert à lire la qualité de la couverture. Il ne déclenche ni arrêt ni relance et ne constitue pas une garantie de résultat. La disponibilité réelle des contacts détermine le taux obtenu.

## Parcours utilisateur

1. En tant qu’opérateur, je veux choisir la rubrique Kerix et le brief de campagne afin de connaître la population et le sujet sur lequel chercher un décideur.
2. En tant qu’opérateur, je veux figer et dédupliquer la liste de départ afin de comparer les passages sur le même dénominateur.
3. En tant qu’opérateur, je veux récupérer le site depuis Kerix et rechercher en lot les seuls domaines manquants afin de conserver les entreprises identifiables.
4. En tant qu’opérateur, je veux garder la trace d’une entreprise au domaine inconnu afin d’expliquer son absence de contact dans le bilan.
5. En tant qu’opérateur, je veux qu’un acteur de secours puisse découvrir une autre personne ou compléter une identité connue afin de récupérer les dossiers laissés sans solution au premier passage.
6. En tant qu’opérateur, je veux voir sur quelles preuves reposent l’identité et le poste actuel afin d’éviter les homonymes et les anciens employeurs.
7. En tant qu’opérateur, je veux que l’agent classe les personnes selon leur pouvoir de décision sur le sujet du brief afin de choisir le meilleur destinataire disponible.
8. En tant qu’opérateur, je veux pouvoir retenir une personne nommée de l’entreprise comme contact de repli afin de couvrir l’entreprise même quand aucun décideur vérifié n’est disponible.
9. En tant qu’opérateur, je veux vérifier une seule adresse par entreprise et par passage afin de concentrer les dépenses sur les dossiers encore sans contact.
10. En tant qu’opérateur, je veux réserver le second avis aux cas où il peut changer l’admission afin de résoudre les incertitudes sans repayer une validation acquise.
11. En tant qu’opérateur, je veux conserver les adresses génériques dans Twenty avec une exclusion d’envoi afin de garder l’information sans les confondre avec des personnes enrichies.
12. En tant qu’opérateur, je veux reprendre une campagne interrompue depuis les résultats acquis afin d’éviter les redémarrages facturés et les admissions en double.
13. En tant qu’opérateur, je veux voir les cinq catégories dans un camembert Twenty et ouvrir chacune d’elles afin de connaître le dernier passage, le motif et la prochaine action pour chaque entreprise.
14. En tant qu’opérateur, je veux inspecter les nœuds, leurs instructions, leurs entrées, leurs sorties et leurs branches dans l’éditeur Zeroshot afin de comprendre qui classe, qui vérifie et qui décide du passage suivant.
15. En tant qu’opérateur, je veux que seuls les destinataires admis passent à la rédaction et que seul un brouillon approuvé pour sa version puisse être remis au worker afin de préserver les garanties d’expédition.

## Décisions de fonctionnement

### 1. Constituer la campagne et confirmer les domaines

- Lire toute la rubrique Kerix, y compris ses pages suivantes. Figer les entreprises distinctes au lancement en conservant la référence de leur fiche Kerix. Un acteur externe peut proposer des contacts pour ces entreprises ; ses résultats n’agrandissent pas la population de départ.
- Charger les admissions, les candidats, les sources et les verdicts réutilisables avant de former un lot payant. Pour une entreprise déjà couverte, réutiliser le contact vérifié.
- Prendre le domaine officiel depuis Kerix lorsqu’il est disponible. Pour les entreprises sans domaine confirmé, former **un passage SERP Apify distinct**, avec des recherches groupées par nom, ville et activité. L’acteur Google Search Results Scraper d’Apify est celui proposé. Rapprocher les résultats des éléments d’identité de la fiche et conserver la source.
- Si aucun site officiel n’est identifiable, ou si des homonymes empêchent de trancher, enregistrer « Aucun domaine confirmé ». Écarter cette entreprise de la recherche de contacts tout en la gardant dans le dénominateur et le dashboard. Un incident technique doit rester distinguable d’une recherche terminée sans résultat.

### 2. Répartir le travail entre acteurs Apify et agents Zeroshot

Un **acteur Apify** est un fournisseur de recherche ou de vérification appelé par lot. L’**agent de classement** est appelé directement par Zeroshot, avec une liaison native de type agent et des instructions inspectables. Il intervient sur les candidats fournis. Il ne certifie pas la délivrabilité, ne décide pas de dépenser davantage pour obtenir un meilleur poste et ne modifie pas les plafonds. Les filtres de lots, les admissions, les compteurs et le bilan suivent des règles déterministes.

| Nœud ou décision visible dans Zeroshot | Entrée et règle | Sortie ou branche |
|---|---|---|
| Figer la rubrique et reprendre les résultats | Rubrique Kerix, campagne, brief, données déjà acquises | Entreprises uniques, population de référence, entreprises déjà couvertes et reste à traiter |
| Compléter les domaines par SERP | Uniquement les entreprises sans domaine confirmé qui restent à traiter | Domaine avec preuve, dossier à reprendre en cas d’incident ou exclusion motivée |
| Recherche 1 — découverte | Lot d’entreprises éligibles sans candidat exploitable à vérifier. PipelineLabs est l’acteur proposé pour découvrir des personnes et leurs coordonnées | Candidats, profils publics, emails proposés et adresses génériques, rattachés à l’entreprise de départ |
| Préparer puis hiérarchiser les candidats | Brief, entreprise, identité, fonction actuelle et sources ; uniquement des candidats existants | Classement motivé par entreprise, meilleur décideur potentiel puis contacts de repli, autres candidats en réserve |
| Vérification 1 — BounceVerify | Un lot contenant au plus une adresse nominative qualifiée par entreprise | Verdict brut et normalisé ; admission immédiate si accepté ; dans les autres cas, motif et reste à traiter |
| Décider du repli | Regarder les entreprises encore sans contact fiable, leurs candidats en réserve et les passages disponibles | Si aucune entreprise éligible ne reste, passer au bilan. S’il existe déjà une autre adresse qualifiée, la réserver pour vérification sans payer une recherche supplémentaire |
| Recherche 2 — enrichissement de profils | Pour les entreprises restantes sans autre adresse qualifiée, grouper les URL de profils exploitables. HarvestAPI est l’acteur proposé | Candidats ou nouvelles adresses avec preuves. Une absence d’URL ou de correspondance laisse le dossier disponible pour le repli suivant |
| Recherche 3 — découverte ou recherche d’email | Pour les entreprises encore sans solution, travailler par lot sur leur domaine officiel ou sur une identité connue. Coregent Work Email Finder est l’acteur proposé | Personne découverte ou email proposé. Le mode par domaine couvre aussi l’entreprise sans profil LinkedIn connu |
| Reclasser puis vérifier en dernier passage | Agent natif sur les candidats disponibles ; un seul lot de vérification, au plus une adresse par entreprise encore non couverte | Nouvelle adresse qualifiée en priorité ; à défaut, second avis indépendant sur l’adresse indéterminée. Appliquer les règles de verdict ci-dessous |
| Admettre, projeter dans Twenty et calculer le bilan | Entreprises de départ, preuves, classements, verdicts et journal des lots | Une catégorie par entreprise et par campagne, un destinataire retenu si admis, listes de travail et taux de couverture |

Un lot sans entrée exploitable ne démarre aucun acteur. Une entreprise dont le profil, le nom ou l’email manque ne bloque pas le traitement des autres.

### 3. Choisir le destinataire

- L’agent hiérarchise selon le pouvoir de décision sur le sujet du brief et motive son choix par la fonction actuelle, le lien avec l’entreprise et une source. Un directeur d’usine peut être mieux placé qu’un directeur général pour une offre liée à la production. Lorsque le pouvoir de décision est incertain, une personne identifiée peut être classée comme repli.
- Un profil LinkedIn professionnel ou une page officielle de l’entreprise peut établir l’identité et la fonction. LinkedIn est facultatif. Une personne sans profil LinkedIn doit aussi pouvoir être admise et reliée à la bonne fiche Twenty. Un nom identique ou une adresse sur le même domaine, sans preuve de rattachement de la personne, ne suffit pas.
- Vérifier en priorité l’adresse nominative du candidat le mieux classé. S’il existe déjà un décideur vérifié parmi les résultats réutilisables, le retenir en priorité. Si le seul contact fiable est un non-décideur, le retenir comme **contact de repli vérifié** et arrêter les dépenses pour cette entreprise. Plusieurs contacts disponibles ne donnent qu’une seule entreprise enrichie.
- Une adresse de service telle que `contact@`, `info@` ou `accueil@` peut être conservée dans Twenty avec la mention **« Adresse générique — hors envoi »**. Elle n’est jamais un destinataire, ne compte pas comme contact enrichi et laisse l’entreprise éligible aux replis restants.

### 4. Plafonner les passages et interpréter les verdicts

Prévoir **au maximum trois passages de recherche de contacts et deux passages de vérification**, premier passage inclus dans chaque plafond. Le lot SERP de résolution des domaines est distinct. Regrouper les dossiers par acteur et passage afin de limiter les frais de démarrage. Ces plafonds sont des maxima : aucun appel par entreprise isolée par défaut, aucun passage obligatoire pour un lot vide, aucune répétition d’un appel déjà abouti pour le même besoin. Avant **chaque** appel payant, retirer les entreprises couvertes et réutiliser les résultats acquis. La seconde vérification ne concerne que les entreprises toujours sans contact fiable, à raison d’une seule adresse chacune.

| Observation | Décision obligatoire |
|---|---|
| Email professionnel nominatif rattaché à la bonne personne et à son employeur actuel, vérification positive et aucun risque disqualifiant | Admettre la personne. Sortir immédiatement l’entreprise de tous les lots payants restants. |
| Première adresse explicitement invalide | Écarter cette adresse. Vérifier une autre adresse nominative qualifiée si disponible ; sinon chercher un autre candidat dans les passages restants. |
| Premier verdict inconnu, réponse manquante ou ambiguë, délai fournisseur dépassé | Si une autre adresse nominative qualifiée est disponible pour l’entreprise, la privilégier au dernier passage. À défaut, demander un second avis indépendant sur la même adresse. Ne soumettre qu’une seule de ces deux adresses. |
| Domaine catch-all | Une réponse sur le domaine seul ne prouve pas que la boîte individuelle existe. Garder le dossier sans admission tant qu’il manque une preuve propre à la boîte ; appliquer la même priorité à une autre adresse qualifiée. |
| Verdicts explicites contradictoires | Ne pas admettre cette adresse par vote ou en choisissant le verdict favorable. Conserver les deux éléments et rechercher une alternative dans la limite des passages disponibles. |
| Adresse jetable, personnelle/gratuite, ambiguë ou liée à un ancien employeur | Écarter cette adresse de l’admission. Un autre candidat peut être retenu. |
| Adresse générique | Conserver hors envoi, même déclarée délivrable. Poursuivre uniquement pour trouver une personne nominative. |
| Passages épuisés sans résultat fiable | Conserver les preuves, le dernier verdict, le motif et la catégorie de l’entreprise. Clore le parcours automatique pour cette campagne. |

Le deuxième vérificateur doit employer un moteur effectivement distinct du premier. La maquette envisage l’acteur MambaLabs avec un fournisseur nommé, par exemple NeverBounce ou ZeroBounce. Enregistrer l’acteur et le moteur effectif. La mention « verified » d’un acteur de recherche ne vaut ni admission ni avis indépendant. La spécification devra conserver la différence entre email **trouvé**, candidature **qualifiée** et email **vérifié**.

### 5. Reprendre sans démarrages ni admissions en double

Conserver l’instantané de campagne, les passages consommés, le contenu des lots, l’identité de l’acteur et du fournisseur effectif, le run Apify, son jeu de résultats, les preuves, le verdict par adresse et la décision d’admission. Après interruption, lire le run ou le jeu de résultats déjà produit avant toute nouvelle dépense. Si le démarrage a peut-être réussi mais que sa réponse s’est perdue, rapprocher cette soumission avant de la relancer. Une ligne fournisseur manquante, inexploitable ou dupliquée ne devient pas une validation positive. Une panne de synchronisation Twenty se reprend à partir du résultat acquis, sans nouvelle recherche ni nouvelle vérification. Une source qui n’a rien trouvé pour une entreprise ne fait pas échouer toute la campagne.

### 6. Rendre les résultats lisibles dans Twenty

Twenty est l’interface opérateur. Le module présente le camembert et une ligne par couple campagne–entreprise, même en l’absence de domaine ou de fiche personne admise. Attribuer **exactement une** des catégories suivantes :

| Part du camembert | Règle de classement |
|---|---|
| **Décideur vérifié** | Au moins un décideur dispose d’une adresse nominative vérifiée. Cette catégorie prime lorsqu’un contact de repli ou une boîte générique existe aussi. |
| **Contact de repli vérifié** | Au moins une personne de l’entreprise dispose d’une adresse nominative vérifiée et aucun décideur vérifié n’est disponible. |
| **Adresse générique uniquement** | Le domaine est confirmé, aucun contact nominatif n’a été vérifié et une adresse générique est conservée hors envoi. |
| **Aucun contact vérifié sur le domaine** | Le domaine est confirmé, aucun contact nominatif n’a été vérifié et aucune adresse générique n’est disponible. |
| **Aucun domaine confirmé** | Kerix et la recherche SERP n’ont pas permis de confirmer le domaine officiel. |

Au-dessus du graphique, afficher le nombre enrichi, le nombre d’entreprises de départ et le pourcentage. Le numérateur est la somme des **deux premières** parts. Le clic sur **chacune des cinq** parts filtre la liste de travail et affiche l’entreprise, le dernier passage, le motif et la prochaine action. Par exemple, « email indéterminé, en attente du second lot » et « deux vérifications consommées, passages épuisés » peuvent partager la même catégorie de couverture tout en exigeant des actions différentes. Le camembert compte des entreprises ; il n’affiche aucun volume d’adresses génériques comme résultat d’enrichissement.

### 7. Relier la couverture au graphe de préparation des brouillons

L’enrichissement se termine par l’admission d’une identité professionnelle liée à l’employeur actuel, à son adresse nominative vérifiée et à sa fiche Twenty. Une admission rend la personne éligible à la préparation ; elle ne vaut pas autorisation d’expédier un texte. Dans le remplacement du graphe LangGraph, conserver le fonctionnement éditorial déjà discuté :

1. **Recherche métier.** Un agent natif Zeroshot consulte avec Browsentic le site de l’employeur, le profil professionnel s’il est accessible et au plus une page métier supplémentaire. Garder les faits, URL et extraits consultés. Si la recherche est désactivée, utiliser le profil seul. Une recherche insuffisante bloque en version zéro avec motif ; un navigateur indisponible produit un incident technique distinct.
2. **Rédaction et correction.** Un agent natif applique le brief, la structure de campagne, les consignes de rédaction et d’humanisation, puis cite les chemins de preuve dans le profil ou la recherche. Il conserve sa session pour les corrections et incrémente la version à chaque rédaction.
3. **Relecture.** Un agent natif distinct ouvre une session indépendante par version. Il vérifie identité, faits et promesses et rend un verdict motivé : approuvé, à corriger ou bloqué.
4. **Contrôle des preuves.** Un contrôle déterministe vérifie objet, corps et chemins des preuves, y compris après une relecture favorable. Une preuve invalide renvoie le brouillon en correction. Une première rédaction et deux corrections donnent **trois versions maximum**. Si la troisième exige encore une correction, rendre le dernier brouillon et le motif sans approbation. La recherche sourcée est réutilisée pour les révisions.
5. **Remise au worker.** Seul un brouillon approuvé pour la version exacte peut poursuivre. Le worker garde ses contrôles d’éligibilité et de créneau, les réservations SQLite, les reçus, le traitement des transmissions incertaines et la synchronisation vers Twenty. Une adresse générique n’entre jamais dans ce circuit.

## Décisions de test et critères de recette

**Point de test principal proposé : la campagne vue depuis Twenty, du choix d’une rubrique jusqu’au bilan et à la remise éventuelle au worker.** Fournir une rubrique et des réponses fournisseurs contrôlées ; observer les entreprises, les lots effectivement demandés, les admissions, les destinataires exclus et les listes affichées. Utiliser les interfaces existantes de collecte, de qualification, de vérification, d’import et de remise au worker comme points de simulation. Reprendre les cas existants de qualification de l’employeur, reprise Apify, réimport CRM, preuve invalide, révision et reprise d’expédition. Tester les résultats et effets externes, indépendamment du nombre de fonctions internes.

- **Dénominateur et cinq parts.** Une rubrique contient 100 entreprises distinctes après dédoublonnage. Parmi elles, 32 ont un décideur vérifié, 13 un repli vérifié, 10 seulement une adresse générique, 25 un domaine sans contact vérifié ni générique et 20 aucun domaine. Le résultat attendu est **45 entreprises enrichies sur 100, soit 45 %**. Les 80 domaines confirmés ne deviennent pas le dénominateur. Cliquer une part retourne précisément ses entreprises.
- **Seuil indicatif.** Une campagne dépassant 50 % au premier passage traite encore les dossiers éligibles dans les plafonds disponibles. Une campagne qui finit au-dessous fournit son vrai taux et ses motifs.
- **Domaine manquant.** Seuls les domaines manquants passent en SERP. Un site officiel confirmé ouvre l’accès aux trois recherches de contacts ; un homonyme non résolu reste dans la base sans déclencher de recherche de contacts.
- **Priorité et arrêt.** Avec un décideur A puis un contact B, vérifier A seulement au premier passage. Si A est accepté, B ne déclenche aucune dépense. Si A est invalide et B qualifié, utiliser B au second passage. Un B vérifié suffit à couvrir l’entreprise et à clore ses dépenses.
- **Second avis limité.** Si A est indéterminé et B disponible, soumettre B seul. Sans B ni autre adresse qualifiée disponible au dernier passage, soumettre A seul au moteur indépendant. Refuser une admission sur catch-all non résolu, verdict contradictoire ou donnée manquante.
- **Générique et absence de LinkedIn.** Une boîte de service reste hors envoi et hors numérateur. Son existence n’empêche pas le repli. Une personne nommée par une page officielle, employée actuellement et dont l’email nominatif est vérifié peut couvrir l’entreprise et être admise dans Twenty sans profil LinkedIn.
- **Facturation et reprise.** Après coupure, un run connu est relu. Une entreprise déjà couverte, une adresse déjà validée et un dossier sans entrée exploitable ne rejoignent pas un lot payant inutile. Le journal des appels prouve au plus trois passages de recherche et deux de vérification par entreprise, une adresse par entreprise et par passage de vérification, aucun démarrage pour un lot vide. Une erreur sur un dossier n’empêche pas le bilan des autres.
- **Frontière éditoriale.** Un contact générique ne reçoit aucun brouillon ; une admission nominative valide peut entrer en rédaction. Une correction de preuve renouvelle la revue, une troisième version non approuvée reste hors expédition, et un incident d’envoi ou de synchronisation conserve son état pour reprise.

## Hors périmètre

La mesure porte sur la couverture en contacts fiables, indépendamment des réponses commerciales et du volume de messages envoyés. L’entretien n’a fixé ni minimum garanti d’entreprises enrichies, ni quota de contacts par poste, ni plafond monétaire supplémentaire. Le brief sert à hiérarchiser les personnes disponibles. Les passages payants visant uniquement à remplacer un contact fiable par un destinataire mieux classé sont exclus.

## Notes pour la spécification

Les profils de proposition locaux sont nommés « enrich-couverture-kerix » et « enrich-brouillons-proposition ». Le modèle Codex utilisé dans la démonstration, les entreprises fictives et le choix final du moteur secondaire sont des éléments de maquette. Les exigences durables sont le recours à de vrais agents natifs pour les rôles définis, l’indépendance du second vérificateur, les règles de couverture et les bornes de dépense en passages. La maquette illustre le futur tableau de bord Twenty ; sa validation ne vaut pas validation d’une intégration en production.

La constitution du projet impose actuellement LangGraph pour l’orchestration en arrière-plan. La spécification doit rendre visible l’écart avec la cible Zeroshot. Avant intégration, prévoir l’amendement du principe concerné et un ADR, tout en respectant les principes relatifs à Twenty, aux modules, au développement des agents avec Codex Server App et au TDD. La production de ce prompt ne vaut ni amendement ni décision de déploiement.
