# Recherche : Pilotage des campagnes depuis Twenty

- **Slug** : pilotage-campagnes-twenty
- **Créée** : 2026-11-28
- **Confiance globale des éléments** : faible

## Utilisateurs et demande

- La demande exprime le souhait de modifier le « depot » pour le contrôler depuis Twenty et de proposer deux parcours de campagne, par secteur d’activité actuel et par région. C’est un signal de besoin déclaré par une personne ; aucune donnée d’usage, demande supplémentaire ou observation comportementale n’est fournie. [source : `.specify/assessments/pilotage-campagnes-twenty/intake.md`] (confiance : élevée sur le contenu de la demande, faible sur la demande globale ; cité)
- Les utilisateurs concernés, le sens de « depot » et le déclencheur ne sont pas établis. [source : `.specify/assessments/pilotage-campagnes-twenty/intake.md`] (confiance : élevée ; cité)

## Antériorité

- Le dépôt contient six fichiers de campagne JSON, décrits comme des campagnes distinctes, et la documentation demande de les adapter avant collecte. Cela établit un précédent interne de campagnes pilotées par fichiers. [source : `prospection/EXPLOITATION.md`, lignes 21–23] (confiance : élevée ; cité)
- La requête de campagne transforme actuellement les listes de fonctions, d’entreprises, de secteurs et de pays en filtres de collecte. Le critère secteur est transmis sous `companyIndustryIncludes`. [source : `prospection/campagne.py`, lignes 44–82] (confiance : élevée ; cité)
- Twenty intervient actuellement dans l’admission et la synchronisation des personnes et entreprises au moyen de l’intégration REST ; la documentation décrit la configuration d’une URL et d’une clé d’API. Le dépôt ne documente pas un pilotage de la configuration des campagnes depuis une interface Twenty. [source : `prospection/twenty.py`, lignes 7–66 ; `prospection/EXPLOITATION.md`, lignes 9–13] (confiance : élevée pour le périmètre observé dans ces fichiers ; cité)
- La collecte appelle un acteur Apify de prospection puis un acteur de récupération de profils LinkedIn. Aucun acteur Google Maps n’est référencé dans le flux de collecte inspecté. [source : `prospection/collecte.py`, lignes 41–86] (confiance : élevée pour le flux inspecté ; cité)

## Marché et contexte

- Les alternatives actuellement décrites dans le dépôt sont l’édition des fichiers JSON de campagne et le lancement de commandes de collecte et de traitement. Leur coût d’usage ou les solutions utilisées en dehors du dépôt ne sont pas documentés. [source : `prospection/EXPLOITATION.md`, lignes 7–23] (confiance : élevée sur la documentation interne ; cité)
- Aucun élément de marché indépendant ni comparaison avec des produits concurrents n’a été vérifié. [ASSUMPTION : aucun élément de ce type n’apparaît dans les sources internes consultées] (confiance : faible ; hypothèse)

## Données et contraintes

- Les filtres de requête couvrent le secteur et le pays, mais le code ne définit pas de filtre par région, ville, rayon ou coordonnées géographiques. La région semble donc dépasser les filtres actuellement explicités dans ce module ; la capacité réelle du fournisseur de collecte reste à vérifier. [source : `prospection/campagne.py`, lignes 57–79] (confiance : élevée pour le module ; cité)
- Le flux actuel lance les acteurs Apify à partir des paramètres de campagne, puis stocke les profils et les exécutions dans SQLite. Le dépôt ne fournit ici ni volume d’utilisation, ni coût observé pour les recherches géographiques. [source : `prospection/collecte.py`, lignes 29–92] (confiance : élevée sur le flux décrit ; cité)
- Les fichiers d’exploitation signalent que le journal et la simulation contiennent des données de contact et doivent être conservés sur un volume privé. [source : `prospection/EXPLOITATION.md`, lignes 17–19] (confiance : élevée ; cité)
- Aucun service externe n’a été interrogé : le mécanisme de recherche disponible ne permet pas de vérifier l’adresse IP effectivement utilisée à la connexion, condition de sécurité imposée par la politique de recherche de cette étape. Les limites actuelles des API Twenty, Google Maps et des acteurs Apify demeurent donc non vérifiées. [source : politique URL de `$speckit-assess-research` fournie pour cette étape] (confiance : élevée ; cité)

## Éléments défavorables à l’idée

- Le besoin s’appuie pour l’instant sur une seule demande déclarée ; aucun ticket de support, entretien, métrique ou deuxième demande ne confirme sa fréquence ou son impact. [source : `.specify/assessments/pilotage-campagnes-twenty/intake.md`] (confiance : élevée pour les éléments présents dans l’intake ; cité)
- La notion de « depot », le rôle des « actors Google Maps » et la définition opérationnelle d’une région restent ambigus. Ces incertitudes empêchent de vérifier si les deux parcours correspondent à des besoins distincts et mesurables. [source : `.specify/assessments/pilotage-campagnes-twenty/intake.md`] (confiance : élevée ; cité)
- Le dépôt dispose déjà d’un parcours JSON et de filtres de secteur/pays ; aucune donnée ne montre les difficultés causées par ce parcours. [source : `prospection/EXPLOITATION.md`, lignes 21–23 ; `prospection/campagne.py`, lignes 57–79] (confiance : moyenne ; cité)
- La demande de recherche par région et l’usage d’acteurs Google Maps ne sont pas corroborés par une intégration ou un précédent interne trouvé. [source : `prospection/collecte.py`, lignes 41–86] (confiance : élevée pour le fichier inspecté ; cité)

## Lacunes et questions ouvertes

- [À PRÉCISER : Que désigne exactement « depot » ?]
- [À PRÉCISER : Par « actors Google Maps », s’agit-il d’acteurs Apify qui interrogent Google Maps, et lesquels ?]
- [À PRÉCISER : La région doit-elle désigner une région administrative, une ville, une zone dessinée ou un rayon autour d’un point ?]
- [À PRÉCISER : Que signifie « secteur d’activité actuel » et quelle source de données détermine le secteur actuel ?]
- [À PRÉCISER : Qui crée et pilote ces campagnes dans Twenty, et quelles étapes souhaite-t-on y effectuer ?]
- [À PRÉCISER : Quel est le volume actuel de campagnes et de prospects, et quel problème concret pose la configuration JSON ?]
- [À PRÉCISER : Quelles règles de déduplication, de consentement et de conservation s’appliquent aux résultats de recherche géographique ?]

## Sources

- `.specify/assessments/pilotage-campagnes-twenty/intake.md` (source interne ; sans URL)
- `prospection/campagne.py` (source interne ; sans URL)
- `prospection/collecte.py` (source interne ; sans URL)
- `prospection/twenty.py` (source interne ; sans URL)
- `prospection/EXPLOITATION.md` (source interne ; sans URL)
- Sources web : aucune. Aucun hôte distant n’a été contacté.
