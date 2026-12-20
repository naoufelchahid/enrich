---
target: "http://localhost:3005/page/597ecdef-5a85-43d3-8f4d-01140ac2fe7a"
total_score: 24
max_score: 40
na_heuristics: 
p0_count: 0
p1_count: 4
target_identity: "file:/home/naoufel/projects/Enrich-v3/apps/twenty/src/components/Brouillons.tsx"
target_fingerprint: "sha256:38e52bfa0d6a8237135c145260da332a0ad6f7c865bbb8b3cd52cfe016787fc5"
target_path: /home/naoufel/projects/Enrich-v3/apps/twenty/src/components/Brouillons.tsx
timestamp: 2026-12-20T11-07-01Z
slug: apps-twenty-src-components-brouillons-tsx
---
Method: dual-agent (A: /root/critique_design · B: /root/critique_browser)

# Prospection — 24/40, acceptable

La page rassure sur le risque d’envoi. Elle laisse deviner qui peut encore recevoir un brouillon et comment démarrer. Sur ordinateur à 1536 × 826, deux contacts visibles, le rythme prend le dessus. Le bandeau de sécurité, la sélection visuelle et la confirmation annulable sont à conserver. Le détecteur sur Brouillons.tsx ne signale rien. Observation du rendu, du DOM et du code, sans action sur les campagnes.

|Heuristique|/4|Constat|
|---|---:|---|
|Visibilité de l’état|2|Arrêt clair, périmètres mélangés|
|Vocabulaire métier|3|Thunderbird explicite, dépôt ambigu|
|Contrôle|2|Actualiser peut écraser la saisie|
|Cohérence|3|AM/PM|
|Prévention|3|Confirmation et exclusions|
|Reconnaissance|2|Motifs éloignés|
|Efficacité|2|Pas de filtre de disponibilité|
|Hiérarchie|2|Le rythme domine la liste|
|Récupération|3|Codes HTTP techniques|
|Aide|2|Étape suivante implicite à zéro|

## Priorités

1. P1 — Garder « Préparer les brouillons » visible, désactivé à zéro, avec une raison. Indiquer l’éligibilité et le motif par ligne (Brouillons.tsx 394–475). $impeccable clarify
2. P1 — Séparer « 30 déposés » global du nombre disponible et sélectionné dans Prospects (142–149, 267–272). $impeccable clarify
3. P1 — Annoncer le Shadow AI obligatoire dès l’accroche, le coût et la transformation, face aux charges ou à la croissance commerciale (22–30). $impeccable clarify
4. P1 — Signaler et préserver les choix non enregistrés avant actualisation ou retrait d’une campagne (81–103, 214–228). $impeccable harden
5. P2 — Replier les sept jours et les quatre paramètres dans un résumé modifiable et remonter les contacts (292–367). $impeccable layout

## Parcours et personas

Le bandeau rassure, les compteurs et les cases pâles créent le doute. La confirmation annulable récapitule volume et approche. Jordan risque de croire que seule la sauvegarde est possible. Alex doit parcourir la liste pour isoler les disponibles. Sam ne peut compter sur un survol au clavier. Les états de confirmation, pause et erreur ont été étudiés dans le code.

## Détails et questions

Préférer « Destinataire laissé vide », le format 24 h et les écarts en minutes et secondes. Que doit-on comprendre en cinq secondes ? Quelle place donner aux réglages rarement modifiés ?
