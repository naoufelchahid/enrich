# Validation hors ligne de la prospection IA

Depuis la racine, utiliser Python 3.12, l’environnement de test du dépôt, Node 24 et les dépendances verrouillées de apps/twenty. Dans un environnement neuf, préparer les dépendances depuis un cache approuvé avec `python3.12 -m venv .venv`, `.venv/bin/python -m pip install -e '.[test]'` et `npm --prefix apps/twenty ci`. Pour les scénarios, utiliser uniquement une base temporaire, une horloge contrôlée, des identités fictives sous example.org, des doubles de connecteurs et aucune configuration personnelle.

## Contrôles disponibles

```bash
.venv/bin/python -B -m pytest -q -p no:cacheprovider specs/003-prospection-ia/evaluation/test_score.py tests/unit/test_verify.py tests/unit/test_queue.py tests/unit/test_worker.py
.venv/bin/python - <<'PY'
import json
from collections import Counter
from pathlib import Path
catalogue = json.loads(Path("specs/003-prospection-ia/evaluation/cas-deepeval.json").read_text())
metadata = [cas["additional_metadata"] for cas in catalogue]
cles = [(m["role"], m["id"]) for m in metadata]
assert len(cles) == len(set(cles)) == 194
assert all(m["fixture"]["role"] == m["role"] for m in metadata)
print(Counter(role for role, identifiant in cles))
print(sum("expected_calls" in m for m in metadata))
PY
```

Attendre 51 tests de référence et la répartition du [contrat de recette](contracts/evaluation.md), avec 137 séquences. Ces tests concernent le prototype et les mécanismes existants.

## Après implémentation des bancs

Préparer Zeroshot 17.6.1, son runtime natif isolé et DeepEval épinglé dans un environnement dédié. Refuser le démarrage si un outil réel est accessible. Valider les graphes sur entrées fictives avec --validate-only avant leur exécution par le banc. Les tests Python consomment des résultats synthétiques. Le banc natif produit les traces pour DeepEval, qui les lit sans lancer Codex.

```bash
.venv/bin/python -m pytest -q tests/unit/prospection tests/integration/prospection
(cd apps/twenty && npm test -- --maxWorkers=2 && npm run build)
"${PYTHON_DEEPEVAL:?Interpréteur du banc DeepEval 3.7.2}" -m evaluation.prospection.evaluate --catalogue specs/003-prospection-ia/evaluation/cas-deepeval.json --traces "$TRACES_SIMULEES"
```

Définir TRACES_SIMULEES comme répertoire de traces du banc isolé. Le [rapport de phase 7](preuves/recette.md) explique comment reproduire le bilan simulé et distinguer les avis des lecteurs indépendants. Conserver les références de ressources, chronologie, appels et refus, snapshots SQLite et Twenty factices, avis et résultats par couple. Un essai incomplet reste à compléter.

## Parcours de bout en bout

Pour SC-001, T034 vérifie la file, les réservations et les soldes avec des retours injectés. En T079, rejouer toute la ligne SC-001 avec le Sender et le service de départ raccordés. Mesurer les appels sur le transport simulé et vérifier les transactions du journal. Seul ce second passage permet de conclure sur SC-001.

| Recette | Manipulation et résultat attendu |
|---|---|
| SC-001 | Charger 100 fiches dont 20 doublons intercampagnes, varier casse et espaces, lot à date égale, dates absentes, anciens « À envoyer », double réveil, retrait puis resélection. Observer un seul actif, réservation avant recherche et aucun doublon. Tester plage fermée, plafond nul, exclusion, sous-domaine et suffixe voisin. Sur cinq places, accepté + réservé + incertain laissent deux, même après confirmation. Repartir à cinq pour chaque refus direct puis tardif après redémarrage, attendre quatre. Annulation certaine avant transmission, cinq. Après la dernière lecture Twenty, faire gagner successivement le retrait puis l’engagement sur deux dossiers distincts. Vérifier respectivement zéro appel et place libérée, puis tentative conservée et aucun renvoi. Rejouer le retrait après perte de réponse. Répéter les deux ordres avec une désinscription, y compris celle de la personne d’origine en orientation_standard. Vérifier le motif, le blocage après resélection et l’absence de nouvel appel. Avancer l’horloge à la fin exacte après engagement sur un dossier distinct. Vérifier zéro appel, clôture sans appel et place libérée. Interrompre avant la clôture durable sur un autre cas, conserver la place et rapprocher uniquement. Pour chaque cas isolé, redémarrer et recalculer le solde initial sur cinq places avant toute nouvelle tentative. Attendre cinq avec clôture durable et quatre sans preuve. Dans le premier cas uniquement, au créneau suivant, exiger un nouveau contrôle et un nouvel ID sauf retrait ou désinscription. |
| SC-002 | Produire 12 messages, quatre angles × A/B/C. Vérifier 12 niveaux conformes et 12 demandes uniques. Deux lecteurs métier indépendants consignent séparément processus et bénéfice sur corps sans objet, signature ni question, puis la suite attendue après révélation de la demande. Comparer après gel des réponses avec le brief. Au moins 10 dossiers sur 12 réunissent les trois accords corrects. |
| SC-003 | Injecter cinq corrections entreprise sur site et trois personnelles par chacune des deux sources, vérifier onze traces avant/après. Simuler presse seule, homonyme, profil ambigu, adresse déduite, contradiction, édition concurrente, changement vers une adresse occupée. Aucun écrasement injustifié. Nouvelle réservation et verdict propre, zéro retour à l’ancienne cible. Exiger un nouveau ok nominatif daté pour la clé et la révision courantes. Tester invalid, absence, péremption, contradiction, mauvaise clé et ancienne révision. Aucun départ dans ces cas. Retarder Persona avec une correction personnelle prête. Observer chaque mutation, aucune avant contrôle de cible ni après départ confirmé avec ou sans nouvel employeur. |
| SC-004 | Jouer le cycle site, recrutement, presse et extensions, limitation avec puis sans délai, changement de contact, redémarrage, solde inconnu, épuisement et renouvellement. Vérifier délai doublé, même URL à reprendre, vingt opérations maximum, zéro dépense et aucune absence déduite d’une attente. |
| SC-005 | Interrompre avant engagement, après appel avec réponse perdue, puis après confirmation avant report. Redémarrer, changer de jour, restituer une confirmation tardive. Vérifier les références, aucun deuxième appel, seul report si résultat connu. Chronométrer dans Twenty la recherche du statut et du motif après rétablissement, moins de deux minutes par dossier. Simuler aussi panne à 10 h puis échecs à 10 h 05, 10 h 20 et 11 h 20, suspension finale. Fermer une plage à échéance, vérifier le rang conservé. |
| SC-006 | Dix dossiers valides, dix places, plage suffisante, dix départs simulés sans approbation. Modifier séparément objet, cible, corps, signature et profil retiré. Aucun départ sur validation périmée. Activer v2 avec v1 disponible, vérifier v1 en cours et v2 sur nouveau dossier. Retirer v1 séparément en V1, V2 et V3 avant engagement. Résoudre avec v2 puis rejouer après redémarrage. Vérifier une seule révision supplémentaire, cible recontrôlée, décision refaite, nouvelle V1, deux corrections disponibles, historique et compteur technique conservés. Après engagement possible, rapprochement seul. |
| SC-007 | Hors des douze commerciaux, vérifier qu’une fin certaine sans nouvel employeur établi donne « À examiner » sans rédaction ni soumission. Sans départ prouvé, conserver le parcours nominatif si éligible. Avec fin et nouvel employeur attestés, boîte officielle unique et ok courant, une orientation sans offre. Varier boîte absente, ambiguë, exclue, déjà en copie, partagée, verdict absent, périmé, contradictoire, invalid, unknown, panne et catch_all. Zéro départ, motif visible. Redémarrer sur catch_all, zéro vérification automatique. Après résolution exiger nouvel ok. Incertitude, rapprochement seul. |
| SC-008 | Suspendre artificiellement recherche, poste et publications après identification. Observer l’invitation simulée sans note avant déblocage, également pour employeur changé. Doubler le signal, perdre la réponse et redémarrer, au plus une demande. Ambiguïté ou intégration indisponible, zéro. Limite avant ou pendant appel, Ignorée sans rattrapage à J+1. Comparer état et capacité email à un témoin. |

Vérifier aussi les frontières 119/120/121 mots, deux corrections rédactionnelles, erreur JSON en V3 corrigée ou épuisée, sortie Sender illisible après engagement, Cci dans un ancien compte, historique tronqué malgré hasMore faux et accès refusé à un outil hors rôle. Exiger les transitions du [modèle](data-model.md) et le [contrat de départ](contracts/depart.md).
