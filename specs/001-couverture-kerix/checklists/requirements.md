# Contrôle qualité de la spécification — Couverture Kerix

**Objet** Vérifier la fidélité à la demande et la qualité des exigences avant planification.  
**Date de revue** 3 décembre 2026 · **Document examiné** [Spécification fonctionnelle](../spec.md)

## Qualité du contenu

- [x] CHK001 Les exigences décrivent des effets observables. Les produits nommés correspondent à des interfaces, rôles ou contraintes explicitement demandés.
- [x] CHK002 Chaque parcours répond à une décision de l’opérateur, du choix de la cible à la remise d’un brouillon.
- [x] CHK003 Le vocabulaire métier et les exemples A/B et 45/100 permettent une lecture par les parties prenantes.
- [x] CHK004 Les parcours, cas limites, exigences, entités, critères de succès et hypothèses sont renseignés.

## Complétude des exigences

- [x] CHK005 Aucun arbitrage métier en suspens. Le choix du moteur secondaire est laissé à l’intégration sous condition d’indépendance.
- [x] CHK006 Les critères d’entrée, de sortie et d’arrêt des passages sont vérifiables, y compris en cas de verdict ambigu.
- [x] CHK007 Les résultats sont mesurables par entreprise, lot, admission ou version.
- [x] CHK008 Les critères de succès se vérifient par les résultats affichés, les appels observés et les remises effectuées.
- [x] CHK009 Les huit familles de recette de la demande sont reprises dans SC-001 à SC-008.
- [x] CHK010 Les exceptions de domaine, d’identité, d’adresse, de fournisseur, de reprise et de relecture sont traitées.
- [x] CHK011 Le périmètre exclut les objectifs commerciaux, les quotas de poste et les dépenses après couverture.
- [x] CHK012 La spécification distingue la cible de production, les propositions de maquette et les prérequis issus de la constitution mise à jour.

## Aptitude à la planification

- [x] CHK013 Les exigences FR-001 à FR-020 disposent de scénarios ou de résultats observables pour la recette.
- [x] CHK014 Les cinq parcours couvrent la population, l’admission, le bilan, la reprise et les brouillons.
- [x] CHK015 Les critères permettent de juger la couverture et les plafonds sans imposer de rendement garanti.
- [x] CHK016 La spécification préserve les contrats demandés et laisse les choix de réalisation à la planification.

## Notes de revue

Le cas chiffré vérifie à la fois le dénominateur figé, les cinq listes et la priorité des catégories en présence de plusieurs contacts. Les cas A/B distinguent l’adresse invalide, l’adresse indéterminée et l’entreprise déjà couverte. La mise en cohérence de la section « Architecture technique » avec la cible Zeroshot et l’ADR relèvent des prérequis avant intégration. Cette revue valide la spécification. La recette du produit reste à exécuter.
