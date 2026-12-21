# Modifications proposées pour la spécification 003

**Amendements intégrés.** Les quatre arbitrages sont reportés dans [spec.md](spec.md). Les choix de mise en œuvre figurent dans la [guidance](architecture-guidance.md). Le lancement du plan reste soumis à une instruction distincte.

## 1. Corriger les fiches entreprise et personne

**Arbitrage du 16 décembre 2026 intégré à FR-008, FR-010 et SC-003.** Le site officiel reste la seule source admise pour les cinq champs entreprise. Pour la fonction, l’URL LinkedIn personnelle et l’email professionnel nominatif, accepter le site officiel ou le profil personnel LinkedIn vérifié. Vérifier chaque champ séparément. Une nouvelle adresse impose une nouvelle réservation et tous les contrôles de FR-004.

## 2. Demander un autre interlocuteur à l’entreprise initiale

**Validé le 16 décembre 2026 et intégré à FR-024 et SC-007.** Le parcours orientation_standard réserve la boîte officielle de l’entreprise initiale, vérifie cette adresse et demande un autre interlocuteur. Les règles et l’exemple retenus figurent dans [la spécification](spec.md).

## 3. Invitation LinkedIn dès identification

**Arbitrage du 16 décembre 2026 intégré à FR-025 et SC-008.** Inviter sans note dès identification du profil, indépendamment du poste et de l’email. Si la limite est atteinte, passer l’invitation sans rattrapage. Activation différée jusqu’à disponibilité d’une intégration compatible.

## Critères complémentaires proposés

| Simulation | Résultat attendu |
| --- | --- |
| Autre employeur confirmé, boîte officielle et verdict ok | Un email d’orientation sans offre. Invitation indépendante selon FR-025 |
| Boîte absente, ambiguë, déjà contactée en copie ou domaine interdit | Zéro soumission, motif visible |
| Boîte standard officielle avec verdict catch_all | Examen humain, aucune soumission ni reprise automatique, aucun repli nominatif |
| Verdict unknown, manquant ou contradictoire | Suspension sans soumission |
| Verdict invalid | Blocage sans nouvelle cible |
| Absence de profil, entreprise connue, fonction inconnue | Niveau C nominatif si éligible, aucune invitation |
| Autre employeur constaté après soumission incertaine | Rapprochement uniquement |
| Intégration indisponible ou profil déjà invité | Aucune invitation, statut email inchangé |
| Profil identifié, capacité disponible, deux déclenchements avant rédaction | Une seule invitation sans note |
| Limite atteinte | Invitation ignorée, aucune attente ni reprise le lendemain, email inchangé |
| Réponse perdue après invitation | Aucune répétition, même après redémarrage |

## 4. Départager les angles sans priorité fixe

**Validé le 15 décembre 2026 et intégré à FR-012.** La numérotation des bénéfices ne donne aucune priorité. Le décideur évalue le rapport entre la tâche et l’activité connue, puis le lien entre la tâche et le bénéfice. Il écarte les contradictions établies. Les informations facultatives absentes restent neutres, y compris lors du départage. Le niveau de personnalisation concerne la formulation du message.

À score égal, retenir la piste qui dépend du moins de conditions non confirmées indispensables au bénéfice. Si plusieurs angles demeurent à égalité exacte, comparer une seule empreinte SHA-256 par angle finaliste, calculée sur le texte UTF-8 formé du parcours_id, du séparateur « : » et de l’identifiant de l’angle. Retenir la plus petite empreinte. Utiliser l’identifiant immuable fourni par le système. Conserver les motifs, les finalistes et la décision. Un seul angle est transmis à l’auteur.

**Recette.** Chacun des quatre angles peut gagner seul sur sa pertinence en l’absence de fonction et de maturité IA. À dossier identique, les valeurs absentes, inconnues ou nulles des champs facultatifs ont le même effet. Une répétition, une permutation des angles ou une proposition supplémentaire de même rang pour le même angle ne change pas le bénéfice retenu. Aucun objectif de répartition des angles. Le traitement des réponses reste hors périmètre.
