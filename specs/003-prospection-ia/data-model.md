# Modèle de données et transitions

Installation locale unique. Twenty porte le plan et les choix du consultant. SQLite porte le journal de reprise hors du workspace Zeroshot. Références opaques non vides, instants avec fuseau conservés en UTC, jour métier calculé dans le fuseau du plan. Toute mutation vérifie la version attendue.

## Entités

| Entité et clé | Données et invariants |
|---|---|
| Plan, espace et version | Expéditeur, fuseau IANA, jours, intervalles locaux début inclus fin exclue, plafond entier ≥0. Incomplet ou zéro interdit tout départ. Relire la version avant engagement. |
| Sélection, personne et génération | Statut FR-023, date de sélection nullable, auteur, version CRM, retrait, parcours lié. Initialiser également l’existant à Non sélectionné. Une nouvelle sélection crée une nouvelle génération. Pour chaque génération, journaliser le retrait dans SQLite avant sa projection dans Twenty. Le retrait et l’engagement de la tentative sont arbitrés selon [le contrat de départ](contracts/depart.md#arbitrage-du-retrait). |
| Parcours, ID immuable | Une sélection d’origine, entreprise initiale, révision positive, mode, cible, étape certaine, motif, échéance, références des ressources Git, état de report. Un seul verrou actif global associé à l’exécution et à sa génération. |
| Étape, parcours + révision + nœud + opération | Clé de lancement, ID Zeroshot, entrée et résultat structurés, erreurs, durée, curseur, version du texte éventuelle. Bloquer les retours d’exécutions remplacées. |
| Résultat, structure commune à chaque sortie d’étape | Champs obligatoires — `Résultat.parcours`, `Résultat.révision`, `Résultat.producteur`, `Résultat.date`, `Résultat.empreinte`, `Résultat.références des entrées`. Rattacher la sortie au parcours et à la révision de l’étape et conserver la date en UTC. |
| Cible, identifiant et révision | Adresse exacte, clé trim puis casefold, type nominatif ou standard, preuve de publication, contrôle positif daté lié à la clé et à la révision courante. Exiger ce contrôle dès la prise en charge nominative et après tout changement d’adresse nominative. Réserver la boîte standard provisoirement avec `Cible.contrôle positif` nul. Pour une boîte standard, seul un verdict ok cohérent du Sender sur cette boîte et cette révision renseigne le contrôle. Pour une adresse nominative corrigée, exiger un nouveau verdict ok du vérificateur nominatif lié à la nouvelle clé et à la nouvelle révision avant de valider la réservation. Tracer les autres verdicts séparément selon FR-024. Aucun engagement sans contrôle positif valide. Index exclusif global des réservations et interdictions par clé, indépendant de campagne, personne et jour. |
| Preuve, ID qualifié par branche | Entreprise, personne éventuelle, portée, nature, URL, extrait, consultation, publication et événement si connus. Lier faits, indices, hypothèses et contradictions séparément. |
| Correction, fiche + champ + opération | Avant, après, sources, vérification, motif, version CRM et accusé. Journaliser aussi les rejets. |
| Quota et appel | Compte et produit, fenêtres, solde attesté, prochain instant, délai précédent. Par opération, dossier, rang, requête ou URL, réservation, résultat et couverture. |
| Décision, parcours + révision | Références profil, prompts, skills et règles, motifs et résultat selon le mode. En commercial, quatre évaluations, candidats, finalistes et brief unique si la décision est exploitable. En orientation_standard, orientation réduite selon [le contrat du Décideur](contracts/agents.md), sans évaluations, candidats, finalistes ni brief commercial. |
| Message et revue, parcours + révision + version | Cible, expéditeur, mode, objet, corps, signature, empreinte, contrôles, observations, verdict et validation_id. SHA-256 sur sérialisation JSON canonique UTF-8 des références, profil et contenu exact assemblé. |
| Tentative, tentative_id | Validation, adresse, jour et fuseau réservés, instant, état de place, engagement, résultat, référence et preuve fournisseur. Une ligne de capacité par tentative, une seule transition vers engagement. À expiration après engagement, la clôture sans appel et la libération de la place sont atomiques selon FR-019. Conserver l’engagement historique et interdire tout rejeu de cette tentative. Une place libérée sur preuve durable ne compte plus dans le solde recalculé, même après redémarrage. |
| Événement et report, opération stable | Personne, date, motif, étape, référence de tentative éventuelle, version projetée, accusé et incident. Écrire événement et report à effectuer dans la même transaction. |
| Compteurs, par clé propre à chaque champ | `Compteurs.Format`, `Compteurs.Rédaction` et `Compteurs.Technique` sont des entiers persistants indépendants. Voir les [clés et bornes](#compteurs-persistants-indépendants). |
| Invitation, profil_id global | Preuve d’identité, signal consommé, engagement, linkedin_invitation_status, linkedin_invitation_date, linkedin_invitation_reference, linkedin_invitation_motif. Date et référence nulles sans tentative. |

Le cache ne partage que les pièces entreprise encore valides. Revérifier l’officiel après 30 jours, garder recrutements 90 jours et autres événements 12 mois depuis publication originale. Une réutilisation ne rajeunit rien. Date inconnue, aucune actualité revendiquée. Invalider les dérivés périmés. Purger les pièces de travail 12 mois après clôture. Conserver séparément le minimum antidoublon et désinscription pendant la prospection. Aucune expiration automatique d’une incertitude.

## Cycle et actions permises

Chaque arrêt passe par événement durable et report confirmé avant sélection suivante. Réserver sous BEGIN IMMEDIATE, valider puis sortir de transaction avant tout réseau. Réconcilier un effet possible avant de reprendre. Un redémarrage reprend le journal, jamais une nouvelle sélection par défaut.

| Statut Twenty | Condition et suite autorisée |
|---|---|
| Non sélectionné | Initial ou retrait avant engagement. Annuler la cible et libérer la capacité prouvée non engagée. Conserver l’historique. |
| Prêt à envoyer | Choix individuel ou lot. Trier par date croissante, dates manquantes en dernier, puis ID croissant. Aucune inférence de campagne ou Dernier essai. |
| En traitement | Même sélection, réservation acquise, contrôles FR-004 positifs. Reprise uniquement après résolution sur la même génération. |
| En attente | Quota, plage, capacité ou échéance technique. Réveiller à disponibilité, vérifier sélection et preuves. Conserver la réservation d’adresse du parcours ouvert. |
| Bloqué | Domaine, exclusion, désinscription, antécédent, adresse invalide ou décision inexploitable. Clore avec motif. Aucun repli ni boucle. |
| À examiner | Identité, version, contexte, historique incomplet, contrôle suspendu, formats épuisés ou panne persistante. Reprendre après preuve de résolution et revalidation. Incertitude de transmission, rapprochement seul. Refus de cause indéterminée confirmé, tentative close. |
| Erreur de rédaction | Troisième texte refusé. Clore et conserver les observations. |
| Envoyé | Acceptation attestée. Report seul si nécessaire. Livraison exige une preuve distincte. |
| Refus destinataire | Refus lié au destinataire, motif exact. Clore sans renvoi. |
| Incident expéditeur | Refus lié à l’expéditeur. Clore en conservant la validité de l’adresse. |

Une nouvelle adresse avant engagement révoque la cible précédente et toutes les validations dépendantes. Incrémenter la révision, réserver la nouvelle clé sous exclusion globale et refaire FR-004, dont vérification positive exacte. En cas de conflit, neutraliser l’ancienne même si la nouvelle réservation échoue. Reporter les preuves encore valides par référence avec contrôle de provenance. Une nouvelle version active du profil concerne les futurs dossiers. Si le profil est retiré avant engagement sur un dossier ouvert, suspendre et invalider la validation. À la résolution, vérifier la révision attendue et enregistrer ensemble la clé d’opération, la révision suivante et le profil choisi. Un rejeu restitue la même révision. Conserver le parcours, sa génération, les anciennes versions et Compteurs.Technique. Initialiser Compteurs.Rédaction à zéro pour la nouvelle révision. Refaire les contrôles de cible liés à cette révision, la décision, la rédaction en V1, la revue et les contrôles de départ. Tant qu’une transmission reste possible, conserver les références initiales et rapprocher uniquement. Après clôture durable sans appel selon FR-019, autoriser la résolution du profil retiré si la sélection reste active. La tentative close garde son profil historique et ne peut jamais être rejouée.

## Compteurs persistants indépendants

Initialiser chaque compteur à zéro uniquement pour une nouvelle clé. Conserver sa valeur après interruption, redémarrage ou changement de jour. Un rejeu du même rang ne compte jamais deux fois.

- `Compteurs.Format` compte de 0 à 2 corrections de la même réponse attendue. La clé regroupe parcours, révision, rôle, opération et version éventuelle du texte. Réponse initiale puis deux corrections complètes sans outils. Troisième réponse invalide, incident technique À examiner. Une entrée invalide empêche l’appel.
- `Compteurs.Rédaction` compte de 0 à 2 textes corrigés pour le couple parcours et révision. V1 vaut 0, V2 vaut 1 et V3 vaut 2. Seul un nouveau texte après défaut formel ou rédactionnel incrémente le compteur. Chaque nouveau texte repasse assemblage, forme puis revue indépendante si conforme. Panne ou correction JSON en V3 ne crée jamais de V4.
- `Compteurs.Technique` compte de 0 à 3 reprises réellement commencées par parcours, toutes révisions confondues, avant tout engagement certain ou possible. Enregistrer chaque rang une seule fois et persister l’échéance après chaque échec temporaire du Sender. Une plage fermée ou un solde nul reporte la reprise sans incrément. Détails dans [départ](contracts/depart.md).
