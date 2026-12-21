# Recette éditoriale du 18 décembre 2026

## Périmètre

L'adaptateur du mode Brouillons charge les fichiers de `specs/003-prospection-ia/brouillons/` depuis le commit courant. Chaque rôle reçoit `commun.md`, son fichier de mission, son `skills/enrich-<rôle>/SKILL.md` et les propriétés de sortie issues du modèle Pydantic. Angle, Writer et Reviewer reçoivent aussi `profil-commercial.md`. Les anciens exemples et les règles du parcours d'envoi sont hors de ce contexte. Les connecteurs sont limités par rôle. Les données de test ne figurent pas dans les instructions de production.

Recherche et Identification travaillent en parallèle. Persona rapproche leurs conclusions. Angle décide seul et explique sa décision. Le profil et l'angle sont partagés avec l'auteur et le relecteur indépendant. Aucune rotation, aucune mémoire des autres contacts. Le contrôle DeepEval reste limité aux outils utilisés pour les recherches, hors du graphe rédactionnel.

## Comparaison du Writer GPT-6.2-Sol

Chaque essai a utilisé un nœud Writer isolé dans Zeroshot, sans outil externe, avec plusieurs fiches synthétiques dans une seule requête. Le format de recette demande une liste de textes. Les briefs donnent la fonction, le secteur, un indice et un angle, sans CTA explicite. En production un seul contact est traité et Angle fournit le CTA. Les huit premières lignes de `../profils_editoriaux.json` servent à la comparaison initiale. Les quatre dernières ne figurent pas dans la variante minimale. Elles ont aussi servi à constater le défaut d'invitation de la variante structurée et ne constituent donc pas un test aveugle final.

| Variante | Profils | Forme conforme | « agent IA » | Appel 15 min | Audit sans engagement |
|---|---:|---:|---:|---:|---:|
| Initiale, fba7312 | 12 | 8 | 12 | 0 | 0 |
| Ajout minimal aux anciennes consignes | 8 | 4 | 0 | 8 | 0 |
| Profil séparé, sans modèles complets, 6eea4ce | 12 | 12 | 0 | 12 | 0 |
| Choix de l'invitation précisé, aa57259 | 12 | 12 | 0 | 6 | 6 |

Pour reproduire le relevé sur les sorties archivées, exécuter `python3 evaluation/prospection/redaction/mesurer.py`. La forme résume longueur de l'objet, longueur du corps et nombre de questions. Les mentions de CTA sont détectées par expression. Le Shadow AI apparaît dans D5 uniquement pour la dernière variante. Les invitations à l'audit restent proches dans le lot. Une lecture métier reste nécessaire pour juger le naturel, la curiosité et la valeur perçue. Aucune prévision de conversion.

## Essai individuel distinct

Le parcours `01a289dd-4332-7e43-95f2-88483c9a1ce8` utilise une entreprise fictive de câblage et une direction de production. Recherche et Identification ont été remplacées par des réponses fixes sans accès à TinyFish ni LinkedIn. Les nœuds Persona, Angle et Writer ont utilisé Sol et le Reviewer Astra 6.3 medium. Le fichier `parcours-P1.json` conserve les sorties. Le rôle industriel a conduit à un audit des charges, malgré un catalogue orienté clients. Le relecteur a accepté la première version. Le graphe s'est arrêté avant tout dépôt.

Les tests locaux couvrent séparément le refus de trois versions, le maintien des motifs et la poursuite au prochain contact. Dans Twenty, ouvrir **Suivi et exclusions**, puis **Relire la dernière version et les motifs**. Seules les fiches autorisées et inchangées exposent ce texte. Le test de bout en bout sur une vraie campagne reste à la main de l'utilisateur.
