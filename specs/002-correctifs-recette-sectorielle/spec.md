# Feature Specification — Recherche par secteur · Correctifs de recette et interface Twenty

**Dossier** `002-correctifs-recette-sectorielle`  
**Création** 11 décembre 2026  
**Statut** Spécification corrective prête pour la planification

La correction s’applique au parcours livré par la [spécification 001](../001-recherche-par-secteur/spec.md). Elle réunit la refonte du parcours intégré à Twenty 2.26.0 et les cinq anomalies du [registre de recette](../../prompt%20documentation%20/anomalies-recette.md). La [maquette des campagnes](../../prompt%20documentation%20/maquette-campagnes.html) guide la présentation de la fiche et du bilan. La page de liste actuelle est conservée. Son onglet reste épinglé à gauche, la fiche et le bilan s’ouvrent à droite.

Le point de départ est le [formulaire livré](../../apps/twenty/src/components/CampaignForm.tsx), ouvert depuis [l’historique](../../apps/twenty/src/components/CampaignList.tsx). Il comporte quatre groupes, des listes de cases repliables et deux listes de revenu. La [fiche actuelle](../../apps/twenty/src/components/CampaignDetailView.tsx) rassemble suivi, chronologie, critères et [résultats](../../apps/twenty/src/components/CampaignResults.tsx).

## Clarifications

### Session 2026-12-11

- Q: Quelle est la portée du correctif ANO-001 ? → A: Analyser le blocage observé et corriger la reprise d’import pour toutes les campagnes futures. ELECTRICAL sert de cas d’essai de non-régression.

- Q: Où afficher la campagne d’origine des contacts et des entreprises ? → A: Dans la vue de suivi de chaque objet. Les tableaux Apify reprennent strictement les champs reçus.

## User Scenarios & Testing

### 1. Diagnostiquer le blocage et fiabiliser la reprise des imports (P1 · ANO-001)

Le défaut à prévenir est le blocage durable du lot après une écriture dont le résultat est incertain. L’essai historique signale le symptôme. Le diagnostic doit distinguer le déclencheur de l’interruption, encore inconnu, du comportement de reprise observé.

**Diagnostic attendu.** Reconstituer la séquence entre la création incertaine, sa vérification dans Twenty et le traitement des lignes suivantes. Le registre établit qu’une écriture peut rester en attente et que sa confirmation tardive ne relance pas la suite du lot. Le déclencheur de l’interruption initiale demeure inconnu. Consigner les observations qui expliquent le blocage et reproduire ce comportement avant d’évaluer la correction.

**Recette indépendante.** Créer une nouvelle campagne avec des contacts et entreprises de test. Vérifier d’abord qu’un import ordinaire se termine. Sur des lots indépendants, reproduire les six situations ci-dessous. Lorsqu’une confirmation arrive pendant les tentatives automatiques, vérifier que les lignes suivantes sont traitées sans intervention. Une confirmation tardive sur la troisième entreprise doit permettre de rattacher le contact et de traiter la ligne suivante. Lorsque l’incertitude persiste, vérifier que la fiche explique comment reprendre.

| Situation à la reprise | Résultat observable |
| --- | --- |
| Twenty a créé l’entreprise et la confirmation a été perdue | La reprise retrouve l’entreprise, y rattache le nouveau contact et traite la suite une seule fois. |
| L’entreprise est confirmée absente | La reprise réutilise l’identifiant réservé et les données conservées. Une seconde interruption au même point permet encore de reprendre. |
| Une fiche d’une autre identité réservée correspond au domaine ou à l’identifiant LinkedIn de l’entreprise | Une correspondance certaine permet de réutiliser la fiche. Des indices contradictoires ou plusieurs correspondances sont signalés avant tout rattachement. |
| Twenty refuse définitivement une ligne | Le bilan désigne la ligne et le motif. Les lignes admissibles suivantes sont traitées. |
| Twenty reste indisponible ou le résultat demeure incertain | À la limite de tentatives, la fiche affiche l’opération incertaine, les lignes encore à traiter et l’action de reprise. |
| Le service redémarre ou certains contacts ont été importés manuellement | La reprise reconnaît les créations confirmées et les préexistants, poursuit le lot et conserve un résultat unique par contact admissible. |

### 2. Qualifier un prospect et suivre ses envois (P2 · ANO-003)

La personne qui prépare une prospection doit retrouver le secteur, la localisation, l’origine et l’état d’envoi directement dans Twenty.

**Recette indépendante.** Utiliser une entreprise commune à deux campagnes, deux contacts, une ligne partiellement renseignée et une ancienne fiche enrichie à la main.

1. Comparer les champs People et Companies selon FR-004 et les valeurs attendues de SC-002 pour chaque création ou réutilisation. Une valeur absente laisse le champ vide à la création.
2. Dans chaque vue de suivi, filtrer par nom de campagne puis ouvrir la campagne depuis le résultat. Au passage dans la seconde campagne, l’entreprise conserve son origine initiale.
3. Enregistrer un envoi réussi pour un seul contact. Lui seul reçoit une date et le statut « Envoyé ». Un premier échec sur l’autre donne « Échec » et une date vide. La désinscription reste visible.
4. Lancer le rattrapage depuis les données conservées. Vérifier les champs récupérables, la conservation des saisies manuelles et le signalement d’une origine impossible à établir.

### 3. Comprendre les résultats d’une campagne (P2 · ANO-005)

La personne qui consulte une campagne doit voir combien de contacts sont exploitables, combien ont été créés et comment se répartissent les verdicts e-mail. Chaque carte nomme la population qui sert au calcul.

**Recette indépendante.** Utiliser une campagne de test terminée avec 50 lignes reçues, 30 avec e-mail, 12 valides et 9 créations confirmées. Comparer ces résultats aux légendes, arrondies à une décimale quand nécessaire.

| Carte | Deux chiffres principaux | Répartition attendue |
| --- | --- | --- |
| Taux de contacts exploitables | 50 reçus, 12 avec e-mail valide | Sur 50 reçus, 12 valides (24 %), 18 avec e-mail non validé (36 %), 20 sans e-mail (40 %). |
| Bilan d’import | 50 reçus, 9 importés | Sur 50 reçus, 9 créations confirmées (18 %), 41 sans nouvelle fiche (82 %). |
| Couverture e-mail | 30 avec e-mail, 12 valides | Sur 30 avec e-mail, 12 valides (40 %), 6 catch-all (20 %), 3 invalides (10 %) et 9 inconnus (30 %). |

### 4. Passer d’une campagne à une autre (P2 · ANO-006)

La personne qui compare des campagnes doit retrouver l’historique depuis le détail ou le bilan et savoir quelle campagne elle consulte.

**Recette indépendante.** Au clavier, ouvrir une fiche depuis la liste, lire ses critères, ouvrir son bilan, revenir via « Campagnes sectorielles » et ouvrir le bilan d’une seconde campagne. Vérifier le nom de la campagne, l’onglet actif et le focus à chaque changement. Répéter sur écran étroit et large avec un bilan vide et un bilan renseigné.

### 5. Retrouver un espace de travail débarrassé de Kerix (P2 · ANO-004)

Le responsable de Contexte Lab demande le retrait complet de « Campagne Kerix ». La recette inclut un redéploiement pour détecter la réapparition du module.

**Recette indépendante.** À partir d’un espace contenant Kerix et une campagne sectorielle avec résultats, relever les éléments exclusifs et partagés. Après décision sur les données et retrait, vérifier la navigation, l’ancien lien direct, les champs sélectionnables et les dépendances recensées. Refaire ces contrôles après redéploiement, puis ouvrir la campagne sectorielle, ses résultats et les relations entre contacts et entreprises.

### 6. Saisir, corriger et lancer une campagne (P1)

**R1 · Parcours de référence.** Dans le module intégré, réaliser une fois ce parcours à la souris en largeur large, puis entièrement au clavier en largeur étroite. Mesurer la zone de contenu de l’app avec la navigation Twenty présente. Employer les mêmes valeurs aux deux passages et un nom de campagne distinct.

1. Depuis « Campagnes sectorielles », ouvrir « Nouvelle campagne ». Vérifier les valeurs initiales « Prospects » et 100. Nommer la campagne « Recette secteurs large » ou « Recette secteurs étroite ». Laisser le volume à 100.
2. Ouvrir « Secteurs à inclure ». Cocher `construction` et `real estate`, puis rechercher `computer soft` et cocher `computer software`. Le compteur affiche trois sélections malgré le filtre. Fermer, lire les trois étiquettes, rouvrir et vérifier les trois coches. Retirer uniquement `real estate`. Le compteur passe à deux.
3. Dans « Secteurs à exclure », cocher `internet`. Saisir deux villes à inclure, Casablanca puis Rabat, chacune sur sa ligne. Choisir un revenu minimum de 10M et maximum de 5M. Activer « Lancer la campagne ». Lire l’erreur au maximum et vérifier les deux secteurs inclus, l’exclusion et les deux villes.
4. Porter le maximum à 25M. Lancer et tenter immédiatement une deuxième activation (double clic ou deux pressions sur Entrée). Observer le retour de lancement puis ouvrir la fiche. Dans l’historique, une seule nouvelle campagne correspond à cet essai.
5. Relire sur cette fiche le nom de l’essai, 100 contacts, les deux villes, les bornes 10M et 25M, les seuls secteurs inclus `construction` et `computer software` et le seul secteur exclu `internet`. Aucune mention de `real estate`, du filtre de recherche ou de 5M parmi les critères retenus. Les autres filtres restent vides.

**R2 · Validation et récupération.** Essayer successivement un volume vide, 0, −1 et 1,5. Chaque soumission place le focus sur le premier champ en erreur, indique « Saisissez un nombre entier positif » sous le volume et laisse tous les autres champs renseignés. Un volume de 1 et deux bornes égales passent la validation. Tester aussi chaque borne seule. Avec une réponse de lancement incertaine, lire le message, réessayer la même demande puis retrouver une seule fiche. Avec un refus définitif, lire le motif et l’étape, sans invitation à rejouer cette demande.

### 7. Retrouver une campagne et interpréter ses résultats (P2)

**R3 · Liste et panneau droit.** Relever la présentation de la liste existante, puis ouvrir une campagne avec la commande actuelle. Vérifier que « Campagnes sectorielles » conserve sa place tout à gauche de la barre d’onglets quand la fiche puis le bilan s’ouvrent à droite. Au clavier, revenir à la liste, ouvrir une seconde fiche puis son bilan et contrôler le nom affiché. Comparer les colonnes, lignes, actions et leur disposition dans la liste avant et après.

**R4 · Bilan.** Sur la campagne du scénario 3, retrouver les trois cartes dans le panneau droit. Lire les chiffres et légendes sans survol et expliquer pourquoi 12 valides représentent 24 % des reçus et 40 % des contacts avec e-mail. Ouvrir un contact créé. Contrôler aussi le dénominateur nul, les mesures en attente et les catégories « Autres » et « Non vérifiés » avec des jeux adaptés.

**R5 · Actions de suivi.** Depuis la fiche d’une campagne dont l’admission est incertaine, retrouver « Réessayer le lancement ». Depuis une fiche dont l’import est interrompu et récupérable selon le scénario 1, lire le motif, l’opération incertaine et le reste à traiter, puis activer « Reprendre l’import ». Pendant la reprise, lire son état et constater qu’une deuxième activation est sans effet. Une fois la reprise confirmée, vérifier les compteurs et les liens selon le scénario 1. Un refus définitif de ligne expose son motif dans le bilan et permet de distinguer les lignes suivantes traitées.

### 8. Qualifier les fiches dans le CRM (P2)

**R6 · Vues natives.** Comparer les en-têtes des deux tableaux Apify à FR-020, puis comparer les cellules aux valeurs attendues selon SC-002, y compris une valeur absente à la création et une cellule vide sur une fiche réutilisée. Contrôler la ville de la personne et la ville de l’entreprise séparément. Dans les vues de suivi People et Companies, filtrer par origine et ouvrir la campagne. Vérifier l’envoi individuel et l’origine d’une entreprise présente dans deux campagnes selon le scénario 2.

### Edge Cases

- Une lecture infructueuse isolée ne prouve pas le résultat de la création initiale. Une identité contradictoire reste incertaine.
- Deux reprises de la même campagne doivent aboutir aux mêmes fiches, liens et compteurs qu’une seule reprise.
- Une tentative d’envoi échouée après un succès conserve la date du dernier succès.
- Tester séparément la vérification en attente, le dénominateur nul et une catégorie mesurée à zéro. Ajouter des contacts « Autres » et « Non vérifiés » au jeu de couverture pour vérifier leur prise en compte.
- Une dépendance utilisée à la fois par Kerix et par la recherche sectorielle doit continuer à servir le parcours sectoriel.

**R7 · Listes multiples.** Partir sans secteur, rechercher un terme absent puis effacer la recherche. Cocher six secteurs dont « information technology & services ». Fermer, vérifier trois étiquettes et « +3 autres », développer toutes les valeurs, retirer la cinquième et vérifier « +2 autres » après repli. Retirer ensuite la dernière valeur restante après avoir décoché les autres. Le texte vide réapparaît. Refaire avec un filtre actif dans une seule des listes inclusion/exclusion et vérifier leur indépendance.

**R8 · Hauteur du formulaire.** Faire défiler jusqu’au dernier bouton, ouvrir puis refermer un sélecteur, ajouter puis corriger une erreur. Dans chaque état, le bas du contenu suit la dernière commande avec au plus 24 px de marge interne. Aucun défilement supplémentaire ne traverse un panneau vide sous le formulaire. Mesurer dans le module, en excluant l’espace libre de la fenêtre Twenty si la page est plus courte que l’écran.

**Lisibilité et clavier (suite de R8).** Tester les écrans de l’app à 960 px et 360 px de largeur utile, à zoom normal, puis dans le panneau Twenty à sa largeur réellement disponible. Consigner cette largeur pour chaque capture. Contrôler formulaire, sélecteur ouvert, onglet épinglé, fiche, bilan vide et rempli. Parcourir dans les deux sens, avec Tab et Maj+Tab, les commandes de chaque écran. Vérifier la visibilité du focus, le retour à la fermeture, la lecture intégrale du plus long libellé du catalogue, d’une erreur, des boutons et des légendes. Aucun chevauchement, défilement horizontal de l’app, panneau vide réservé ni commande accessible uniquement au survol. Les libellés et symboles permettent aussi de distinguer les statuts et les deux sens de critères en niveaux de gris.

## Requirements

### Functional Requirements

- **FR-001** — Pour toute campagne sectorielle, une interruption conserve les écritures confirmées et les lignes restantes. Dès qu’une écriture incertaine est résolue pendant les vérifications automatiques, le traitement continue sur le reste du lot. Après suspension, la fiche permet la reprise depuis les données conservées, y compris après redémarrage, sans nouvelle collecte. À chaque reprise, vérifier d’abord l’issue des écritures et le reste du lot qualifié. Après redémarrage, conserver les résultats déjà établis et poursuivre dans l’ordre source.
- **FR-002** — La reprise applique les règles de correspondance, de nouvelle tentative et de refus du scénario 1. Après trois cycles de vérification infructueux sur la même incertitude, suspendre le lot. Un redémarrage conserve le nombre de cycles déjà consommés. À cette limite, l’utilisateur voit le motif de suspension et peut reprendre après résolution.
- **FR-003** — Le bilan distingue créations confirmées, fiches déjà présentes, refus motivés, opérations incertaines et contacts restant à traiter. Les doublons de lot restent décomptés séparément. Une création déjà confirmée garde son attribution même après rejeu. Lorsqu’un import ordinaire réutilise une fiche People ou Companies, il conserve ses valeurs initiales, y compris les champs vides, et ses rattachements existants. Tout écart de rattachement constaté en recette est signalé.
- **FR-004** — À la création, chaque valeur Leads Finder figure dans la colonne de son objet selon FR-020. En cas de réutilisation, appliquer FR-003. Alimenter les champs métier équivalents déjà présents, dont « City » sur People et « Activity Sector » sur Companies. La taille de l’entreprise est filtrable.
- **FR-005** — Les vues de suivi People et Companies présentent « Campagne d’origine », filtrable par nom et ouvrant la campagne de création. Le rattrapage explicite prévisualise les champs vides dont la valeur est démontrable à partir des données conservées et signale les origines indéterminables. Il écrit uniquement si Twenty garantit que le champ est encore vide au moment de l’écriture. Une saisie intervenue depuis la prévisualisation est conservée et le champ est signalé comme « ignoré — renseigné entre-temps ». Si la garantie est indisponible, le champ reste en prévisualisation seule avec le motif. Il ne nécessite aucune nouvelle collecte.
- **FR-006** — La vue d’envoi People affiche la désinscription, le statut du dernier essai (« À envoyer » avant le premier essai, puis « Envoyé » ou « Échec ») et la date du dernier envoi effectif par contact. Avant toute réutilisation de « Campaign Status », vérifier son usage et préserver le sens de ses valeurs existantes.
- **FR-007** — Les tableaux Apify exposent les seules colonnes source inventoriées en FR-020. Les champs de suivi se consultent dans les vues de suivi. Masquer un champ dans une vue conserve ses données. Les suppressions relèvent exclusivement de FR-008.
- **FR-008** — Avant le démontage, identifier la source de déploiement de Kerix, inventorier navigation, page, champs, relations, vues, commandes, fonctions, automatisations, données renseignées et dépendances partagées. Consigner avec l’utilisateur le sort des données avant toute suppression. Retirer les éléments exclusifs de l’installation et de sa source de déploiement, notamment « ICE Kerix », « Lien Kerix », « Dossier Kerix » et « Dossiers Couverture Kerix » sur Companies, et « Dossiers Couverture Kerix » sur People. Les fiches, relations hors Kerix et résultats sectoriels restent accessibles.
- **FR-009** — Le bilan présente les trois cartes du scénario 3, chacune avec ses deux chiffres principaux, son dénominateur et une légende associant libellé, effectif et pourcentage à chaque part. La couverture inclut « Autres » et « Non vérifiés » si renseignés. Une mesure en attente est identifiée. Pour un dénominateur nul, un message explique l’absence de répartition. La section « Couverture des données reçues » est retirée.
- **FR-010** — Depuis la fiche et le bilan, l’onglet de liste épinglé à gauche permet de retrouver les campagnes. Le panneau droit désigne la vue active et offre des actions identifiables au repos et au clavier. Un même statut ou verdict garde sa couleur et son libellé.
- **FR-011** — La fiche présente en texte lisible les critères renseignés. Le bilan affiche en tête la date et l’heure du démarrage effectif ou la mention d’attente avant démarrage. Il indique l’état et l’étape d’interruption pour un résultat partiel. Cette présentation remplace la chronologie et la répétition des critères. La hauteur suit le contenu, sans panneau vide réservé, avec des légendes lisibles sur les deux largeurs de recette.

**FR-012 · Direction visuelle du formulaire, de la fiche et du bilan (R1 à R5, R7, R8).** Fond de page gris-vert #F4F6F5, cartes et champs blancs #FFFFFF, texte principal #182D2E, texte secondaire #526764. Bordure de carte de 1 px #D4DFDA, rayon de 16 px. Les champs et boutons secondaires ont un contour de 1 px #71847C et un rayon de 8 px. Espacer de 4 px le libellé du champ, de 8 px les actions voisines, de 16 px les champs et de 24 px les groupes. Marge intérieure de carte de 24 px en large et 16 px en étroit. Utiliser DM Sans si disponible, sinon la sans-serif du système. Titre de page 32 px (24 px en étroit), gras 700. Titres de section 18 px/650, libellés 15 px/600, texte de saisie 16 px, aides et légendes 14 px avec interligne de 1,5. Les chiffres principaux sont en 28 px gras, alignés par rang en lecture comparative. Contraste minimal du texte actif 4,5:1, témoin de focus visible sur toute surface.

| Action | Au repos | Au survol |
| --- | --- | --- |
| Principale · « Lancer la campagne » dans le formulaire | Fond vert profond #164B42, texte blanc semi-gras, hauteur minimale 44 px, marges horizontales 16 px | Fond #123B38 |
| Secondaire · « Ouvrir le bilan », actions de reprise | Fond blanc, texte #14594F, contour visible, même hauteur | Fond #DDEBE5 et contour vert profond |
| Discrète · retour, fermeture, retrait d’une valeur | Fond transparent, texte #14594F souligné ou croix nommée dans l’étiquette, zone activable de 44 px | Fond #EDF4F0, soulignement ou croix maintenus |

Pour les trois niveaux, le focus ajoute un anneau de 3 px #14594F séparé du contrôle par 2 px blancs. À l’activation, le bouton garde son emplacement. Si l’action dure, conserver sa silhouette, afficher un texte de progression (« Lancement en cours… », « Reprise en cours… »), annoncer l’état et bloquer la répétition jusqu’au résultat. Une action immédiate donne son résultat directement (p. ex. disparition de la seule étiquette retirée). Un bouton indisponible a un fond #E7ECE9, du texte #52615B, aucune réaction au survol ni à l’activation. Le motif d’indisponibilité temporaire est lisible à proximité ou sur le bouton.

**FR-013 · Statuts (R2 à R5, R8).** Badge arrondi, texte 14 px semi-gras, marges 4 × 10 px, retour à la ligne autorisé. « En attente » et « En cours » en bleu-gris #34495E sur #EAF0F5, « Terminée » en vert #214F40 sur #E1ECE7. « Admission à confirmer » et « Import interrompu · reprise possible » en ambre #774800 sur #FFF0D3. Refus définitif en rouge #8C2525 sur #FCE9E8, avec objet et motif du refus. Afficher l’état métier exact, notamment « Terminée avec erreurs d’import », « En échec » et « En échec — réconciliation en cours ». Ajouter l’étape et le motif disponibles. Signaler séparément l’incertitude des écritures en cours de vérification et, sur la campagne suivante, la raison de l’attente. Le rouge d’un refus de ligne porte sur cette ligne. Le texte de campagne décrit l’issue du lot.

**FR-014 · Champs de la nouvelle campagne (R1, R2, R7, R8).** Une carte par groupe, toujours dans l’ordre ci-dessous. Les champs de saisie et les déclencheurs simples ont une hauteur minimale de 44 px, un fond blanc et les contours arrondis de FR-012. Une ligne de choix est activable sur toute sa largeur. La case vide a un contour visible, la case sélectionnée présente une coche blanche sur fond vert, le focus entoure la ligne. La barre de lancement suit immédiatement le dernier groupe. À partir de 760 px de contenu, aligner les champs associés sur deux colonnes de même largeur, inclusion avant exclusion, minimum avant maximum. Sous 760 px, tout empiler dans le même ordre. Garder l’aide, l’erreur et les étiquettes sous leur champ. Chaque libellé reste visible après saisie. Dans chaque paire de filtres, ajouter « + À inclure » et « − À exclure » comme repères textuels, jusque dans le récapitulatif. Une exclusion est un critère valide et utilise la surface neutre des champs.

| Groupe | Champs et présentation | Vérification au premier affichage et après saisie |
| --- | --- | --- |
| Recherche | Nom de la campagne (texte), Nombre de contacts (numérique). Aide « Entier positif, à partir de 1 ». | « Prospects » et 100 préremplis. Un nom effacé prend « Prospects » au lancement. Un autre nom et un entier positif représentable exactement sont conservés selon les limites de 001 et du formulaire. |
| Contact | Postes à inclure / Postes à exclure en saisie libre multiligne. Ancienneté et Fonctions en choix multiples sur listes fermées. Statuts e-mail en trois cases directement visibles. | Aucun filtre initial. Cocher deux fonctions et deux statuts, puis en retirer un dans chaque groupe conserve l’autre. Les trois valeurs e-mail correspondent à validated, not_validated et unknown. |
| Localisation | Pays et régions à inclure / à exclure en choix multiples fermés. Villes à inclure / à exclure en saisie libre multiligne. | Chaque liste géographique propose le catalogue existant (morocco). Chaque ville occupe sa propre ligne, dans le sens choisi. |
| Entreprise | Secteurs à inclure / à exclure en choix multiples recherchables. Domaines en saisie libre multiligne, Effectif en choix multiples. Mots-clés à inclure / à exclure en saisie libre multiligne. Revenu minimum et Revenu maximum en deux listes simples. Financement en choix multiples. | Aucune sélection initiale. Effectif et financement admettent plusieurs valeurs du catalogue. Chaque borne affiche « Sans limite » par défaut et permet de revenir à cet état. |

Pour chaque saisie libre multiple, montrer en permanence « Une valeur par ligne », offrir au moins deux lignes visibles et accepter un collage multiligne. Les lignes vides sont ignorées. Les virgules dans une ligne appartiennent à sa valeur. Les listes fermées, y compris les deux bornes, proposent toutes et uniquement les valeurs autorisées du [catalogue de référence](../../prompt%20documentation%20/001/apify-leads-finder-input.schema.json). Conserver leur orthographe métier et l’ordre de grandeur des revenus. Sans choix, une liste multiple reste vide et une borne facultative est omise. Une seule borne suffit. Aucun montant libre ni devise supposée.

**FR-015 · Choix multiples (R1, R7, R8).** Pour les secteurs, afficher au repos le libellé persistant, un déclencheur avec chevron et « Choisir des secteurs » si la liste est vide. Après sélection, indiquer le nombre et afficher sous le déclencheur les valeurs choisies dans l’ordre de sélection. Chaque étiquette a un fond #EDF4F0, du texte #182D2E et une commande « Retirer [valeur] ». Après trois étiquettes, « +N autres » développe le reste sur place, « Réduire » replie. Les libellés longs s’enroulent et la commande de retrait reste distincte. L’étiquette, le compteur et la case reflètent immédiatement chaque changement.

À la souris, cliquer sur le déclencheur ouvre un panneau à la largeur du champ, avec recherche « Rechercher un secteur », compteur total sélectionné, liste de cases et commande « Fermer ». Cliquer sur le libellé ou la case bascule cette seule option et garde le panneau ouvert. La recherche par fragment du libellé ignore la casse. Une recherche vide montre tout le catalogue. « Aucun secteur trouvé » et « Effacer la recherche » permettent de repartir sans modifier les coches. Les listes longues défilent verticalement dans le panneau, la recherche et la fermeture restent accessibles. Fermer conserve immédiatement les choix. Rouvrir présente une recherche vide et les coches conservées. La liste d’exclusion possède sa propre recherche et ses propres choix.

Au clavier, Tab atteint le déclencheur, Entrée ou Espace ouvre, le focus arrive sur la recherche. Tab passe aux résultats, les flèches haut/bas déplacent le focus entre options, Espace coche ou décoche, Maj+Tab permet de revenir à la recherche. Échap ou « Fermer » ferme et rend le focus au déclencheur. Tab permet de sortir du sélecteur sans piège. Hors du panneau, atteindre une commande « Retirer [valeur] » et l’activer retire cette seule étiquette. Le focus passe au retrait suivant, ou au déclencheur si la dernière commande disparaît. Les états ouvert, coché et le total sont perceptibles au clavier et annoncés aux aides de lecture.

Pour les trois statuts e-mail et le pays disponible, employer des cases visibles à sélection directe, sans recherche. Pour Ancienneté, Fonctions, Effectif et Financement, utiliser une liste repliable avec cases, compteur et étiquettes selon les mêmes règles. À l’ouverture sans recherche, le focus arrive sur la première case cochée ou, à défaut, la première option. Dans une liste directe, Tab et Espace suffisent pour atteindre et basculer chaque case.

**FR-016 · Validation et lancement (R1, R2).** En état prêt, placer « Lancer la campagne » à la fin du formulaire, à côté du retour discret (commandes empilées en étroit). Une soumission invalide souligne le champ fautif, montre un message préfixé « Erreur » sous ce champ et y associe l’aide à la lecture. Pour les bornes inversées, afficher au maximum « Le maximum doit être supérieur ou égal au minimum ». Montrer chaque erreur, amener le focus à la première et conserver toutes les saisies. Une correction lève l’erreur correspondante. Pendant un lancement valide, conserver les critères soumis et remplacer le libellé par « Lancement en cours… ». Après admission, ouvrir la campagne concernée. Si le résultat est incertain, afficher « Lancement à vérifier » en ambre avec la prochaine action explicite. « Réessayer le lancement » reprend la même demande avec ses critères et son identifiant. Une admission incertaine reste consultable sous « Admission à confirmer ».

**FR-017 · Onglet de liste épinglé (R3, R8).** Conserver la page de liste, ses commandes, ses lignes et leur présentation. Épingler « Campagnes sectorielles » en première position à gauche dans la barre d’onglets. Il reste visible et accessible lors de l’ouverture ou du changement de campagne. Le panneau droit existant accueille la fiche et le bilan. Leur titre nomme la campagne sélectionnée et leur onglet actif porte un repère textuel accessible, un fond vert profond et du texte blanc gras. Sur écran étroit, conserver le premier onglet accessible et adapter le contenu du panneau à sa largeur. À l’ouverture, placer le focus sur le titre de la vue, au retour sur la campagne d’origine dans la liste.

**FR-018 · Fiche et autres surfaces de saisie ou de suivi (R1, R3, R5, R8).** En panneau comme en fiche complète, afficher d’abord nom, date et état. Présenter les critères effectifs en français, regroupés comme dans le formulaire, avec libellés, valeurs intégrales et sens de chaque filtre. Omettre les filtres vides. Garder le volume et toutes les bornes renseignées. « Ouvrir le bilan » est visible dès le repos. Sur le panneau, conserver l’accès à la fiche complète. L’app actuelle possède un seul formulaire de critères. Ses surfaces de nouvelle tentative et de reprise utilisent la même hiérarchie de titre, d’aide, d’action et de retour d’état. Le motif et les conséquences de l’action figurent à côté du bouton. Les formulaires de fiche de People et Companies utilisent les libellés, champs et groupes configurables du CRM (FR-020).

**FR-019 · Bilan (R4, R5, R8).** En tête, nom, date et heure du démarrage effectif en heure de Casablanca ou « En attente de démarrage », état et étape en cas d’interruption. Reprendre la disposition de la maquette avec une première carte pleine largeur et deux cartes côte à côte en large. Empiler les trois en étroit. Chaque carte présente titre, deux nombres accompagnés de leur unité, population de référence et diagramme en anneau accompagné d’une légende toujours visible. Placer la légende sous l’anneau dès que l’espace manque. Chaque ligne associe repère, libellé complet, effectif et pourcentage alignés. Les hauteurs suivent le contenu. La chronologie, les critères répétés et la section « Couverture des données reçues » sont retirés du bilan conformément à FR-009 et FR-011.

Les trois cartes utilisent les populations du scénario 3 pour toute campagne.

Repères des parts selon la maquette, identiques d’une carte à l’autre pour une même catégorie. Vert #147A65 pour valide ou importé, ocre #E2AC4E pour non validé ou catch-all, corail #C85C56 pour invalide, bleu-gris #8190AF pour inconnu, mauve #957DB0 pour autre et gris-vert #A8B8B0 pour non vérifié. Gris #ACB8B4 pour sans e-mail et #D1DAD5 pour sans nouvelle fiche. Les textes de légende conservent la couleur de lecture. Utiliser la virgule décimale et au plus une décimale. Si la mesure est en attente, l’écrire. Si elle vaut zéro sur une base positive, afficher 0 et 0 %. Pour une base nulle, « Non calculable — aucun contact reçu » ou « aucun contact avec e-mail », selon la carte, remplace l’anneau.

Sous les cartes, donner accès aux détails de qualification et d’import, dont les bons contacts avec LinkedIn, les créations avec LinkedIn et leurs bases respectives, les entreprises créées et les contacts ouvrables. Séparer créations confirmées, préexistants, doublons du lot, refus motivés, écritures incertaines et reste à traiter. Le nombre « sans nouvelle fiche » inclut toutes les lignes reçues qui n’ont pas donné lieu à une création confirmée. Distinguer un résultat provisoire d’un résultat clos.

**FR-020 · Colonnes de People et Companies (R6).** Le tableau Apify de chaque objet présente une colonne par clé indiquée ci-dessous, avec l’orthographe source. L’inventaire couvre les 36 clés présentes dans les 29 lignes du [jeu Leads Finder](../../prompt%20documentation%20/001/dataset_leads-finder_2026-12-09_16-27-00-835.json). Conserver distincts les noms, les adresses de la personne et de l’entreprise, les montants reçus et leur version normalisée. Une clé reçue avec une valeur vide garde sa colonne et donne une cellule vide à la création. Une fiche réutilisée conserve sa valeur initiale selon FR-003.

| Vue | Colonnes Apify visibles, dans l’ordre de lecture |
| --- | --- |
| People · contact (14) | `first_name`, `last_name`, `full_name`, `email`, `personal_email`, `mobile_number`, `linkedin`, `job_title`, `headline`, `seniority_level`, `functional_level`, `city`, `state`, `country` |
| Companies · entreprise (22) | `company_name`, `company_website`, `company_domain`, `company_linkedin`, `company_linkedin_uid`, `company_phone`, `industry`, `company_size`, `company_founded_year`, `company_description`, `company_technologies`, `keywords`, `company_street_address`, `company_full_address`, `company_city`, `company_state`, `company_postal_code`, `company_country`, `company_annual_revenue`, `company_annual_revenue_clean`, `company_total_funding`, `company_total_funding_clean` |

| Destination dans Twenty | Champs concernés | Décision |
| --- | --- | --- |
| Suivi People | Identité du contact, e-mail, entreprise liée, Campagne d’origine, désinscription, statut du dernier essai, date du dernier envoi effectif | Conserver dans le suivi. Les métadonnées CRM sont masquées dans le tableau Apify. |
| Suivi Companies | Identité de l’entreprise, Campagne d’origine | Conserver dans le suivi. La relation ouvre la campagne de création. |
| Détail ou vue technique | Identifiants internes Twenty, dates système, « Données source de prospection » des deux objets, « Campaign Status » existant | Conserver les valeurs et masquer ces colonnes dans les tableaux Apify. L’identifiant source `company_linkedin_uid` reste visible sur Companies. Tout autre champ natif ou personnalisé hors inventaire est également masqué dans ces deux tableaux. |
| Vérification e-mail | `result`, `resultcode`, `subresult`, `quality`, `free`, `role`, `didyoumean`, `error` | Conserver dans les résultats de vérification. Ces clés viennent du vérificateur et sont hors des tableaux Leads Finder. |
| Suppression · Companies | « ICE Kerix », « Lien Kerix », « Dossier Kerix », « Dossiers Couverture Kerix » | Retirer les champs exclusivement Kerix selon FR-008, après décision sur leurs données. |
| Suppression · People | « Dossiers Couverture Kerix » | Même condition. Tout autre retrait exige l’inventaire des dépendances prévu en FR-008. |

En recette, relever pour chaque clé son objet, son en-tête et sa valeur sur la fiche importée. Par exemple, vérifier `industry` sur Companies, `city` sur People et les deux versions du revenu sur Companies. La relation native entre contact et entreprise reste accessible dans la fiche et le suivi. Le masquage concerne uniquement la vue indiquée.

### Key Entities

- **Campagne** — Porte les critères, le démarrage effectif, l’état et les résultats. La campagne d’origine indique où la fiche a été créée.
- **Contact admissible** — Identifié par son adresse principale normalisée. Son résultat d’import et son suivi d’envoi sont deux informations distinctes.
- **Entreprise** — Peut être commune à plusieurs contacts et campagnes. Une création interrompue conserve une identité réservée permettant la reprise.

- **Option sélectionnée** — Valeur rattachée à un champ et à son sens d’inclusion ou d’exclusion. Le texte recherché sert uniquement à retrouver une option.

## Success Criteria

### Measurable Outcomes

- **SC-001** — Sur une nouvelle campagne témoin, le lot ordinaire se termine. Sur les lots interrompus du scénario 1, le diagnostic explique le blocage reproduit, chaque ligne est comptabilisée, et la suite est traitée dès résolution selon FR-001 et FR-002. Sur le cas ELECTRICAL reproduit, la confirmation tardive de la troisième entreprise entraîne le rattachement du contact et le traitement de la ligne suivante. Pendant ce parcours et après deux reprises successives, constater zéro doublon et zéro nouvel appel Apify.
- **SC-002** — Les en-têtes des tableaux Apify correspondent exactement aux 14 clés People et aux 22 clés Companies de FR-020. À la création, chaque cellule source contrôlée reproduit la valeur de la ligne qualifiée à l’origine de la création, y compris une valeur vide. En cas de réutilisation, les cellules et les rattachements correspondent au relevé effectué avant import, y compris les cellules initialement vides. Seul le rattrapage explicite de FR-005 peut ensuite compléter ces cellules dans ce parcours. Lorsqu’une transformation métier est prévue, vérifier séparément la valeur source et la valeur métier attendue. Les deux vues de suivi permettent d’ouvrir la bonne campagne, le rattrapage conserve les saisies manuelles et un envoi sur un contact modifie uniquement son suivi.
- **SC-003** — Les trois cartes reproduisent les effectifs et pourcentages du scénario 3. Le lecteur peut identifier le dénominateur de chaque taux et déterminer, depuis le bilan seul, si l’import est terminé.
- **SC-004** — La navigation entre deux campagnes aboutit au clavier depuis la fiche et le bilan. Les quatre combinaisons de largeur et de remplissage du scénario 4 présentent des légendes lisibles et aucun panneau vide réservé.
- **SC-005** — Après redéploiement, aucun élément exclusif recensé de Kerix n’est accessible ou sélectionnable. Tous les parcours hors Kerix contrôlés au scénario 5 aboutissent.

- **SC-006** — Les 20 champs peuvent être relus et utilisés aux deux largeurs. Dans R1, la comparaison formulaire/fiche donne zéro écart sur les valeurs, leur nombre et leur sens. Une campagne est créée par essai.
- **SC-007** — Le parcours clavier R1 et les retraits de R7 aboutissent sans souris, sans perte de sélection et sans perte de focus. Les erreurs de R2 entraînent zéro création et zéro effacement d’un autre champ.
- **SC-008** — Dans R3, chaque ouverture affiche à droite la campagne sélectionnée. Dans R4, les parts de 24 % et 40 % sont lisibles avec leurs bases respectives de 50 et 30. Chaque carte concorde avec le scénario 3.
- **SC-009** — Les quatre combinaisons de largeur et de remplissage du bilan satisfont R8. Toutes les actions testées sont identifiables au repos et toutes les légendes sont lisibles en entier sans survol.
- **SC-010** — Dans les vues de suivi, les deux relations d’origine de R6 ouvrent la bonne campagne. Chaque champ de qualification disponible et chaque état d’envoi individuel sont retrouvés à l’emplacement prévu.

## Assumptions

- La reprise utilise les données conservées par chaque campagne au moment de son interruption. La collecte, la qualification des adresses et les règles d’admissibilité de 001 restent les références.
- Pour cette recette, l’origine désigne la campagne de création démontrable. L’historique de tous les passages et un suivi d’envoi agrégé par entreprise sont hors périmètre. Le suivi individuel porte sur les envois effectivement enregistrés.
- Le responsable décidera du sort des données Kerix à partir de l’inventaire. La planification peut commencer avant cette décision. Le démontage en dépend.
- Les largeurs utiles de 960 et 360 px servent de références de recette dans Twenty. La présentation passe à une colonne sous 760 px et résume les sélections au-delà de trois étiquettes.
