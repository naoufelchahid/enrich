# Specification Quality Checklist — Correctifs de recette et interface Twenty

**Objet** Vérifier la spécification avant planification.  
**Création** 11 décembre 2026  
**Document** [Spécification corrective 002](../spec.md)

## Content Quality

- [x] Les exigences décrivent le comportement observable sans imposer d’implémentation.
- [x] Chaque parcours répond à un besoin de la recette.
- [x] Les résultats sont compréhensibles par la personne chargée de la prospection.
- [x] Toutes les sections obligatoires sont renseignées.

## Requirement Completeness

- [x] Aucune clarification bloquante pour la planification.
- [x] Les exigences ont des résultats vérifiables.
- [x] Les critères de succès sont mesurables.
- [x] Les résultats peuvent être contrôlés indépendamment de l’implémentation.
- [x] Chaque anomalie et chaque écran ont un scénario de recette.
- [x] Les cas limites sont définis.
- [x] Le périmètre couvre les cinq anomalies du registre et les écrans de recherche sectorielle dans Twenty 2.26.0.
- [x] Les hypothèses et dépendances sont identifiées.

## Feature Readiness

- [x] Les critères d’acceptation couvrent toutes les exigences fonctionnelles.
- [x] Les parcours couvrent les usages principaux.
- [x] Chaque parcours a un résultat mesurable.
- [x] Le plan porte la décision de reprise dans le graphe sectoriel existant.

## Preuves SC-001 à recueillir pendant la recette

- [ ] Joindre la trace de confirmation tardive et de retour au même importateur, le lien confirmé et la ligne suivante traitée.
- [ ] Joindre la trace de redémarrage et de reprise depuis Twenty, les générations, le budget conservé, les compteurs finaux et le nombre d’appels Apify avant et après.

## Notes

| Anomalie | Exigences | Contrôle de recette |
| --- | --- | --- |
| ANO-001 | FR-001 à FR-003 | SC-001, six situations de reprise et rapprochement des 20 contacts |
| ANO-003 | FR-004 à FR-007 | SC-002, fiches, origine, rattrapage et envoi individuel |
| ANO-004 | FR-008 | SC-005, inventaire, décision sur les données et contrôle après redéploiement |
| ANO-005 | FR-009 | SC-003, dénominateurs, chiffres provisoires et cas limites |
| ANO-006 | FR-010 et FR-011 | SC-004, navigation au clavier et quatre configurations d’affichage |

| Parcours d’interface | Exigences | Contrôle de recette |
| --- | --- | --- |
| Formulaire, sélections, erreurs et lancement | FR-012 à FR-016 | R1, R2, R7, R8 · SC-006 et SC-007 |
| Historique, fiche et reprise | FR-013, FR-017 et FR-018 | R3, R5, R8 · SC-004 et SC-008 |
| Bilan et légendes | FR-009, FR-011 et FR-019 | R4, R5, R8 · SC-003, SC-008 et SC-009 |
| People et Companies | FR-004 à FR-007 et FR-020 | R6 · SC-002 et SC-010 |

La validation porte sur la qualité de la spécification. Les contrôles de recette décrits seront exécutés après développement.
