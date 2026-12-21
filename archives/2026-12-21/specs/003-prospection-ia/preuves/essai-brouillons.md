# Prospection par campagne dans Twenty

Le menu **Campagnes** lit les campagnes terminées et les fiches créées dans Twenty. Une sélection vide masque toutes les lignes. Chaque contact est présenté avec sa fonction, son entreprise et la case Inclure. Retirer une campagne décoche ses contacts. Aucun texte de prospection ni adresse ne figure dans la réponse du formulaire.

**Enregistrer sans lancer** conserve le choix. Seule la confirmation de **Lancer la campagne** active le traitement. Le minuteur utilisateur vérifie le plan toutes les 20 secondes environ. Une seule personne est traitée à la fois. Le délai choisi commence après la confirmation ou le refus du dossier précédent. Les horaires et le plafond quotidien s'appliquent en heure de Casablanca. Une pause durant la rédaction empêche le dépôt. Une demande de sauvegarde déjà transmise à Thunderbird peut aboutir.

## Exécution en mode brouillons

La table campagnes_brouillons est indépendante du premier essai annulé. Les anciens fichiers de textes et la table essai_brouillons ne sont plus lus. Le service vérifie les données d'import, la fiche, les oppositions et l'historique visible dans Thunderbird. Il adapte les deux graphes Zeroshot au mode brouillons. Le graphe de pilotage transmet une fiche au graphe individuel, puis vérifie le retour. Le graphe individuel travaille à partir des données Twenty. Les rôles Recherche, Identification et Persona exploitent ces données sans source externe. Angle évalue les quatre pistes du profil, le classement déterministe en retient une. Writer et Reviewer disposent de trois versions au maximum. La branche Sender est retirée et l'invitation est neutralisée.

Le service vérifie de nouveau les conditions avant saveDraft, sans destinataire. Une confirmation incertaine bloque la reprise automatique. Les références des trois exécutions et l'angle sont conservés dans le journal local. Une erreur technique suspend le traitement.

## Vérification

Le sélecteur a été ouvert sans sélection sur l'instance locale. Les tests ont utilisé des fiches et réponses fictives, notamment pour la pause pendant la rédaction et les intervalles. Le passage des six rôles natifs a été vérifié avec un fournisseur simulé hors réseau. Ces essais ont précédé la recette manuelle.

### Recette manuelle du 17 décembre 2026

Sur la version `6bd2a5a`, l’utilisateur a lancé la campagne dans Twenty et validé le fonctionnement des graphes Zeroshot jusqu’au dépôt d’un brouillon dans Thunderbird (ANO-003). Il a également confirmé le respect de l’intervalle choisi entre les contacts.

La qualité des messages, la diversité des angles et la gestion des interruptions restent à vérifier. L’envoi réel reste désactivé.

### ANO-005 · Étape 1 · Chargement des ressources

À chaque construction du graphe individuel, le service lit les ressources d’un seul commit Git. Le répertoire du service doit avoir accès au dépôt et à Git. Les instructions de chaque nœud comportent le contrat commun, le prompt métier et le contenu intégral du skill avec leur chemin et leur empreinte SHA-256. Identification partage les ressources de Persona et se limite à la première étape. Recherche reçoit les références de requêtes. Angle, Writer et Reviewer reçoivent le profil commercial.

Zeroshot transmet les instructions de nœud dans son message utilisateur. Il réserve la configuration des instructions développeur. Les skills sont fournis sous forme de texte. Le mode brouillon conserve des résultats compacts par rôle, dans une enveloppe vérifiée avant consommation. Un parcours temporaire a un identifiant propre et une révision initiale de 1. La version rédactionnelle change lors des corrections.

Vérification hors réseau avec un fournisseur simulé et une fiche fictive. Les six requêtes reçues contenaient les ressources attendues et le graphe a atteint la validation. Les tests couvrent aussi le rejet des réponses hors parcours et une deuxième rédaction après refus. La qualité des productions réelles reste à vérifier. Cette étape n’active aucun outil de collecte et ne modifie pas le classement ni le transport.

---

## Historique du premier essai annulé

Les indications ci-dessous décrivent exclusivement l'ancien module.

### Essai manuel dans Twenty · 17 décembre 2026

Ouvrir **Prospection** dans la barre latérale. Le plan est arrêté par défaut et la sélection est vide. Les cases permettent de choisir une campagne entière ou des personnes. Déplier un objet pour relire le texte préparé. La signature de la boîte sera ajoutée par Thunderbird.

Le lot local contient 28 fiches provenant de trois campagnes terminées. Deux adresses apparaissent dans les dossiers Envoyés et une personne n’a pas d’entreprise renseignée. Restent 18 candidats pour ELECTRICAL, 5 pour batiment et 2 pour Prospects. Les textes ont été rédigés par Codex à partir des fiches et du profil commercial. Le lot est figé dans le fichier privé `ENRICH_DATA_DIR/brouillons.json` hors dépôt. Aucun enrichissement externe ni avis indépendant du Reviewer n’est exécuté ici.

## Manipulation

1. Choisir les jours, la plage locale et le plafond. Le réglage initial propose du lundi au vendredi de 09 h à 18 h, heure de Casablanca, avec un intervalle minimum de 10 minutes. Le calendrier utilise Africa/Casablanca.
2. Choisir **Tout sélectionner** pour les 25 candidats ou restreindre le lot. **Enregistrer sans lancer** conserve le plan à l’arrêt.
3. Laisser la session locale et Thunderbird ouverts. Cliquer sur **Démarrer les brouillons**, puis confirmer le nombre. La page peut ensuite être fermée.
4. Vérifier dans Thunderbird le compte professionnel, le dossier Brouillons, les champs À, Cc et Cci vides, le rendu, la signature, les accents et les sauts de ligne. Comparer les objets et les heures au journal affiché dans Twenty. L’écart est mesuré entre deux confirmations de dépôt. Le contrôle périodique et la synchronisation peuvent le prolonger.
5. Mettre en pause et vérifier que les dépôts suivants s’arrêtent. Un dépôt déjà engagé peut se terminer. Au redémarrage, vérifier que le même objet ne réapparaît pas. Les fiches déjà déposées restent exclues, même après suppression du brouillon dans Thunderbird.

## Exploitation

Le minuteur utilisateur `enrich-v3-brouillons.timer` vérifie le plan environ toutes les 20 secondes. Le service ponctuel exécute `python -m enrich.prospection.depot` avec l’environnement Enrich et les chemins locaux ENRICH_NODE et ENRICH_THUNDERBIRD_BRIDGE. Le plan reste dans la table séparée essai_brouillons. Les commandes ne créent ni sélection réelle, ni réservation de départ, ni invitation. Le seul outil d’écriture permis est saveDraft sans destinataires. Si la confirmation manque, le lot se verrouille. Vérifier le dossier avant toute réconciliation manuelle.

Avant chaque dépôt, le service relit la fiche et la campagne, vérifie le journal d’import, les oppositions et réservations locales, puis recherche l’adresse dans les dossiers Envoyés visibles. Cette recherche peut inclure des mentions sans envoi direct et ne garantit pas la couverture des copies cachées. L’essai ne qualifie ni la vérification actuelle des adresses, ni les agents autonomes, ni le transport, les rebonds ou la délivrabilité.

## Contrôles avant ouverture

Le service interne retourne les 28 lignes. Les métadonnées Twenty associent la page Prospection et son entrée de navigation. Avec la seule clé API, la fonction protégée retourne 403. Le rendu en session membre reste à vérifier. En simulation sur base temporaire, 25 dépôts séparés de 600 secondes, contrôle du plafond et du week-end, pause, accès restreint et perte d’accusé. Aucun dépôt dans la boîte pendant ces tests.

### ANO-005 · Étape 2 · TinyFish

Le chercheur utilise un serveur MCP local restreint à search et fetch_content. Le serveur prépare les requêtes avec la raison sociale et une étape du programme marocain. Une page doit provenir du site déclaré ou des liens trouvés. Les adresses avec paramètres et les URL LinkedIn sont refusées. La sortie est bloquée en l’absence de trace de collecte.

Le service lit la clé dans ~/.config/enrich/tinyfish.key (fichier privé) et vérifie son empreinte dans tinyfish-hobby.sha256 après confirmation du forfait Hobby dans le portefeuille. Cette empreinte vérifie la clé, pas un changement de tarif sur le même compte. Suspendre la collecte avant de changer de forfait ou de prendre un FastPass. Les plafonds Hobby vérifiés le 17 décembre 2026 sont 500 recherches par heure et 1 000 URL par jour. Le relevé de consommation peut être retardé. Le régulateur conserve les réservations par contact et les délais entre appels dans quota-web.sqlite. Aucun passage automatique à une offre payante.

Essai de connectivité hors campagne sur la documentation publique TinyFish. Les deux opérations de lecture ont renvoyé du contenu.

### ANO-005 · Étape 3 · LinkedIn

Identification et Persona disposent de search_people et get_person_profile par le serveur local. La recherche est construite à partir du nom et de la société Twenty. Un lien individuel renseigné dans Twenty est prioritaire. Les résultats sont partagés uniquement dans le répertoire temporaire du parcours. Les lectures sont limitées à un profil et sa section experience. Les publications, invitations et messages ne sont pas accessibles. Une indisponibilité du connecteur ne constitue aucune preuve d’un départ.

Le pont utilise le serveur installé mcp-server-linkedin 4.32.0 via uvx en mode hors ligne pour la résolution du paquet. Les lectures du réseau social nécessitent une session connectée. Le contrôle de session local et les essais sur doubles ne valident pas une consultation réelle.

### ANO-005 · Étape 4 · Outil de classement

Le nœud Angle dispose exclusivement de classer_angles. Le serveur lit l’identifiant depuis la fiche du parcours et impose un candidat pour chacun des quatre bénéfices. À la sortie, le graphe recalcule le verdict pour les candidats restitués. Si le classement est absent ou différent, la rédaction ne démarre pas. Aucune pondération ni rotation supplémentaire.

Contrôle hors réseau avec les serveurs MCP locaux, un dossier fictif et un fournisseur de réponses simulé. Les vérifications portent sur la liste effective des capacités, le refus d’un profil hors cible, l’attente sans quota, le calcul local et les instructions transmises aux sessions. La collecte Web est simulée dans le parcours de bout en bout. Seule une campagne lancée par l’utilisateur peut confirmer l’usage autonome de ces outils par les modèles et la qualité des angles.

### ANO-010 · Tool Correctness en mode brouillon

Le serveur MCP Enrich relève le nom des outils ayant rendu une réponse, y compris une réponse vide ou indisponible. Les arguments et le contenu des réponses restent hors du rapport. Un appel refusé avant le serveur ou une exception sans réponse ne permet pas de conclure à un refus de permission.

À la sortie du graphe individuel, même en échec, le service dépose un fichier par parcours sous `$ENRICH_DATA_DIR/tool-correctness/attente`. Le service utilisateur local le traite hors graphe, sans réseau, avec DeepEval 3.7.2 et la seule métrique ToolCorrectnessMetric. Les rapports sont conservés sous `tool-correctness/rapports` et portent l’identifiant du parcours. Un score de 1 indique une correspondance de nom, 0 une absence de correspondance, null une branche sans sortie. La métrique ne contrôle ni la qualité du contenu ni les arguments. Elle ne relance aucune opération et ne modifie aucun état du plan.

- Recherche accepte search ou fetch_content, sans ordre imposé.
- Identification attend get_person_profile pour un profil connu, search_people pour une identité à rechercher et aucune lecture en absence d’identité exploitable.
- Persona tient compte des appels partagés avec Identification. Le rapport conserve séparément les appels de chaque rôle.
- Angle attend classer_angles. Les rôles sans serveur MCP Enrich ne sont pas évalués.

Installation locale pour le dépôt sous ~/projects/Enrich-v3 et le répertoire de données standard, depuis la racine du dépôt.

```bash
uv venv --python .venv/bin/python .venv/tool-correctness
uv pip install --python .venv/tool-correctness/bin/python 'deepeval==3.7.2'
.venv/tool-correctness/bin/python evaluation/prospection/cas_tool_correctness.py
install -d -m700 ~/.local/share/enrich-v3/tool-correctness/attente
install -m644 evaluation/prospection/enrich-v3-tool-correctness.{service,path} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now enrich-v3-tool-correctness.path
```

### ANO-011 et ANO-012 · Budget TinyFish en mode brouillon

Le 18 décembre 2026, contrôle isolé avec le serveur MCP configuré pour Recherche, sans contact ni lancement de campagne. Les deux historiques utilisent start_after puis cursor à partir de next_cursor. Un relevé incomplet ou un curseur répété interdit la dépense pour le produit concerné. Les soldes indiqués par get_research_budget sont calculés avec les plafonds configurés, les historiques et les réservations locales. La vérification ne réserve aucune opération. Les appels Search et Fetch restent soumis au régulateur.

| Contrôle | Résultat |
|---|---|
| Budget avant la sonde | 20 opérations, 500 Search et 1 000 Fetch disponibles selon le régulateur |
| Search à 11 h 29 min 06 s UTC | Python Software Foundation au Maroc, HTTP 200, 10 résultats |
| Fetch à 11 h 29 min 18 s UTC | https://www.python.org/about, terminé |
| Budget après la sonde | 18 opérations, 499 Search et 999 Fetch |
| Historique TinyFish | Un Search et un Fetch confirmés |

La sonde a appelé directement les outils par le transport MCP local. Le comportement autonome de Recherche reste à observer au prochain essai utilisateur. Le budget seul donne un score Tool Correctness de zéro.

### Recherche native TinyFish · 18 décembre 2026

Cette configuration remplace le relais Python, le budget local et les étapes de recherche prédéfinies pour le mode brouillon. La branche entreprise du graphe effectif comporte un seul worker Zeroshot, Recherche, sur gpt-6.2-sol. Le profil est dans `graphs/prospection-individuelle/brouillons/recherche.json`. Le prompt et le skill du répertoire `brouillons` sont lus depuis le commit Git courant. Le transport commun prépare le contexte entreprise et la jonction existante reçoit le résultat avec celui de Persona. Les autres branches sont inchangées.

Le serveur officiel est connecté directement par HTTPS. La connexion locale Zeroshot `enrich-brouillons-tinyfish` fournit le champ secret `TINYFISH_API_KEY` au seul worker Recherche. Pour provisionner une nouvelle machine, utiliser la saisie masquée de `zeroshot connection set enrich-brouillons-tinyfish --field TINYFISH_API_KEY`. Une rotation de la clé doit aussi être appliquée à cette connexion. Ne pas mettre la valeur dans le graphe, le dépôt ni les arguments.

Le rôle limite ses opérations au budget indiqué dans les instructions. Il gère les quotas, les délais, la confidentialité, le choix des URL et la réutilisation des sources. Les limites de l’application ne sont plus imposées par un compteur Python persistant. Une nouvelle exécution peut donc répéter une lecture. Le profil restreint la liste native aux cinq outils de consultation.

DeepEval Tool Correctness lit les événements natifs McpToolCall du serveur tinyfish associés au dossier de travail, au rôle et au parcours. Seuls les noms des appels terminés avec une réponse sans erreur entrent dans le rapport. Un appel de compteurs seul donne zéro. Une trace incomplète reste sans score. La vérification ne juge pas la qualité du contenu, la pertinence des requêtes ou le respect du budget.

Recette isolée sur la Python Software Foundation, sans campagne. L’agent a consulté le compteur Fetch, le portefeuille et deux pages publiques, /about/ puis /psf/grants/. L’historique TinyFish confirme les deux lectures. Trois faits sont parvenus à la consolidation lors du rejeu avec une réponse Persona fictive. Tool Correctness a obtenu 1 sur 1. Une sonde distincte a confirmé le filtrage des connecteurs avec le profil final et la lecture de get_search_usage. La recherche par mots-clés reste disponible, elle n’a pas été utilisée pendant cet essai.

## ANO-015 — Relecture avant assemblage, 18 décembre 2026

Le parcours du 18 décembre à 12 h 27 UTC s’est arrêté sur une attente du Reviewer. Le prompt de la chaîne complète demandait des pièces absentes en mode brouillon. Le résultat vide a masqué le motif lors de la validation.

Le mode brouillon charge désormais brouillons/reviewer.md et le skill enrich-reviewer. Le Reviewer utilise gpt-6.3-astra avec un effort medium. Il examine la version avant signature. En cas de défaut rédactionnel, le Writer reçoit les observations pour la prochaine version. Le graphe conserve son contrôle de forme et la limite de trois versions. En cas d’attente, d’examen humain ou de panne, la campagne se met en pause et le motif de relecture remonte dans le champ incident de Twenty.

Le rejeu hors ligne de la réponse originale conserve le motif. Les tests couvrent la remontée après échec simulé du processus Zeroshot, la correction par le Writer et le refus de valider un résultat vide. Les deux graphes ont passé la validation de configuration. La décision du nouveau modèle et l’affichage dans Twenty restent à observer au prochain essai manuel.
