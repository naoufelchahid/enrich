# Recherche — Couverture Kerix

## 1. Comment conserver la population et ses preuves ?

**Décision.** Parcourir les pages de la rubrique jusqu’à la dernière, conserver les fiches par identifiant Kerix stable, puis publier l’instantané complet en une transaction. Un échec de pagination reprend la collecte avant le gel. Conserver localement les sources consultées, le domaine confirmé et la version du brief avec la campagne.

**Motif.** La collecte actuelle commence par une requête de personnes et conserve les profils identifiés par URL LinkedIn. Elle perdrait les entreprises sans profil ou sans domaine. Une découverte hors rubrique peut renseigner une identité rattachée à une cible existante, jamais ajouter une cible.

**Alternative examinée.** Recalculer le dénominateur depuis les sociétés ou personnes importées dans Twenty ferait varier le taux après une reprise. [Collecte actuelle](../../prospection/collecte.py) · [Maquette de couverture](../../docs/propositions/zeroshot/couverture/README.md)

## 2. Quand un appel payant peut-il être repris ?

**Décision.** Étendre le journal SQLite et le client Apify. Réserver les entrées par campagne, entreprise, famille et passage avant le démarrage. Persister le contenu canonique du lot, la période de soumission, l’acteur, le run, le dataset et la progression de lecture. Reprendre un run connu et paginer le dataset. Pour une réponse perdue au démarrage, rapprocher l’acteur, l’entrée exacte et la soumission des exécutions accessibles. Une correspondance ambiguë reste en incident à réconcilier. Un opérateur doit pouvoir rattacher le run avec preuve depuis le module.

**Motif.** Le client existant sait suivre un run et paginer, mais enregistre son identifiant après le démarrage. Le parcours de collecte appelle Harvest par URL. Le journal proposé couvre la coupure entre appel et réponse et permet de grouper les URL. Un lot partiel ne doit invalider que les lignes concernées.

**Alternative examinée.** Une nouvelle tentative automatique après un délai peut facturer deux runs identiques. Une empreinte locale seule ne démontre pas qu’Apify a reçu la demande. [Collecte](../../prospection/collecte.py) · [Démarrage d’un acteur](https://docs.apify.com/api/v2/actors-runs-post) · [Lecture du dataset](https://docs.apify.com/api/v2/dataset-items-get)

## 3. Comment choisir une personne et vérifier son adresse ?

**Décision.** L’agent natif classe les identifiants de candidats autorisés selon le brief. Les adaptateurs rendent des preuves normalisées. Les fonctions déterministes vérifient l’appartenance à la cible, la qualification, les risques, les verdicts cumulés et les plafonds. Le dernier lot utilise le vérificateur secondaire configuré avec un moteur nommé et effectivement distinct. Un moteur inconnu ou identique est un incident de configuration à résoudre avant appel.

**Motif.** La qualification existante vérifie le poste actuel et le domaine. Le vérificateur groupe les adresses et détecte les réponses absentes ou dupliquées. Sa synthèse regroupe plusieurs risques dans un rejet et le prototype remplace le dernier verdict par adresse. La campagne doit pouvoir expliquer un catch-all, une contradiction ou une preuve propre à la boîte en conservant les observations originales.

**Alternative examinée.** Accepter la mention « verified » de la découverte ou départager les verdicts par vote donnerait des admissions non justifiées. Les six acteurs cités dans la spécification restent proposés. Valider le schéma et les limites de lot de chaque build, les champs de risque et l’identité du moteur sur échantillons avant activation. [Vérification](../../prospection/verification.py) · [Adaptateurs simulés](../../docs/propositions/zeroshot/couverture/apercu.py)

## 4. Comment relier une admission sans LinkedIn à Twenty ?

**Décision.** Donner à l’identité professionnelle prouvée une clé interne stable. Enregistrer ses références externes (URL LinkedIn facultative, source officielle et rattachement à la fiche Kerix). Relier explicitement cette clé à la personne Twenty et à l’entreprise. Pour le réimport, rechercher d’abord la correspondance persistée, puis réconcilier les données du CRM avec les preuves avant toute création. Signaler les collisions, notamment d’adresse ou d’entreprise. Reprendre les écritures CRM depuis une file locale persistante.

**Motif.** L’importateur, le chargeur et le contrôle d’éligibilité du transport dépendent aujourd’hui de LinkedIn ou de chemins propres à Harvest et BounceVerify. L’admission existante peut remettre le lien CRM à NULL lors d’une nouvelle qualification. Adapter ces trois frontières et le sélecteur du service pour que seul le destinataire retenu puisse entrer en rédaction.

**Alternative examinée.** Utiliser l’adresse seule comme identifiant ou créer un profil LinkedIn fictif compromettrait les réimports. La projection campagne–entreprise porte les dossiers sans personne. Un module Twenty de type application expose paramètres, camembert et vues. Sa version SDK doit correspondre au workspace d’intégration. [Import CRM](../../prospection/twenty.py) · [Transport](../../prospection/transport.py) · [Applications et objets personnalisés de Twenty](https://twenty.com/product)

## 5. Où se termine l’orchestration ?

**Décision proposée.** Deux profils de production versionnés reprennent les graphes de couverture et de préparation. Les agents de classement, recherche, rédaction et relecture sont des liaisons natives. Les scripts interrogent le journal et les adaptateurs. L’interface entre le service et le worker garde le brouillon contrôlé, la revue versionnée et l’identité admise. Le basculement se fait par campagne, après mise en cohérence de la constitution et acceptation de l’ADR.

**Motif.** Les graphes et les instructions sont inspectables dans les propositions. Leurs données, le tableau HTML et le modèle de démonstration ne prouvent ni la collecte ni la projection réelle. Le service courant sélectionne toutes les décisions liées au CRM et mémorise les simulations. Le worker assure déjà créneaux, réservation unique, reçus et reprise de synchronisation.

**Alternatives examinées.** Une double orchestration d’une même campagne risquerait de former deux lots ou de préparer deux destinataires. Un changement global du service ferait porter ce risque aux campagnes historiques. Le parcours existant reste disponible pour ces campagnes. [Service](../../prospection/service.py) · [Worker](../../prospection/worker.py) · [Graphe éditorial de proposition](../../docs/propositions/zeroshot/README.md)
