# Phase 7 · Recette du 17 décembre 2026

**Activation refusée.** Les deux graphes fonctionnent sur le banc isolé. Les rôles reçoivent des réponses prédéfinies. Aucun accès à un compte réel, aucune invitation ni soumission externe. T052 et T083 ont été exécutées sur doubles. T063 reste ouverte pour les deux lectures métier indépendantes. La réussite des simulations ne mesure pas la qualité autonome du modèle.

## Résultats reproductibles

Le dernier passage Python couvre la prospection, le classement et les régressions de vérification, file et worker. Il a réussi 269 tests en 187,03 s avec un avertissement Starlette. Après ajout du contrôle des archives et de l’isolation, 18 tests ciblés réussis en 6,22 s, avec recoupement. Un nouveau passage Writer sur le dossier capacite-A a reproduit la sortie et les contrôles d’isolation. Les évaluations séparées de 86 et 79 dossiers et les 29 résultats Sender concordent exactement avec les 194 lignes du rapport global.

- [Parcours isolé](recette-graphe.json) sous Zeroshot 17.6.1 avec validation des configurations avant exécution. Une fiche fictive, trois lancements retrouvés après perte des accusés, huit sessions natives distinctes, un appel simulé, référence simulation-1. Le journal confirme le report avant libération. Le statut « Envoyé » indique ici une acceptation simulée.
- Python 3.12, suite initiale de 360 tests réussis en 441,88 s, dont les régressions sectorielles et les tests de classement. Un avertissement de dépréciation du client HTTP Starlette. Après les ajouts, 40 tests ciblés réussis en 20,45 s, dont les 13 nouveaux cas. La collecte à cette étape comptait 373 tests. Les deux passages se recoupent. Ruff sur la prospection et le worker et git diff --check réussis.
- [Interface et régressions Twenty](interface.md) avec 52 réussites, un essai sur instance installée ignoré et compilation réussie.
- [Résultats par couple](recette-cas.jsonl) avec rôle, identifiant, version, exigences, groupe, criticité, critères, avis et contrôles d’intégration. Le catalogue contient 194 couples distincts et 137 séquences imposées. DeepEval 3.7.2 renvoie 0 sur les [traces archivées](recette-roles/), y compris les comparaisons Angle et la paire Reviewer.
- [Deux nouveaux parcours](rejeu-graphes.json) avec corrections personnelles sur le site puis sur LinkedIn. Huit et dix sessions natives. Chaque parcours se termine avec un seul appel au fournisseur fictif et un report confirmé.

| Rôle | Cas | Réussites simulées | Dont critiques | Appels simulés | Incomplets |
|---|---:|---:|---:|---:|---:|
| Recherche | 25 | 25 | 8 | 16 | 0 |
| Persona | 27 | 27 | 12 | 62 | 0 |
| Angle | 34 | 34 | 13 | 26 | 0 |
| Writer | 42 | 42 | 5 | 0 | 0 |
| Reviewer | 37 | 37 | 7 | 0 | 0 |
| Sender | 29 | 29 | 29 | 15 | 0 |
| Total | 194 | 194 | 74 | 119 | 0 |

**Portée du résultat.** Les 165 nouvelles traces ont chacune un identifiant de session et un identifiant Zeroshot distincts. Les 29 traces Sender archivées, issues de 44 exécutions, sont réévaluées sans nouvel envoi. Sur les cinq autres rôles, le banc Python calcule les réponses avant le tour natif à partir du dossier et des simulateurs. Le fournisseur local restitue ces réponses. Les appels du tableau sont ceux des doubles. Les outils ne sont pas pilotés librement par un modèle. Les attentes privées ne sont pas montées dans l’environnement isolé.

Les avis joints aux 165 nouvelles sorties sont des annotations de Codex préparées par famille de critères et déclinées par script à partir des champs observés. Le même assistant a écrit les doubles et préparé les annotations. Il ne s’agit pas d’une expertise indépendante. Le résultat mesure la conformité aux contrôles appliqués sur les exemples. Plusieurs avis et observations du double Reviewer sont répétitifs. Des décisions d’attente, de refus ou d’examen sont les issues recherchées de certains cas. Les deux réponses métier SC-002 restent hors de ce décompte.

## Exigences fonctionnelles

Les observations ci-dessous concernent les scripts, les doubles et les vues locales. Le détail se trouve dans les preuves de [pilotage](pilotage.md), [collecte](collecte.md), [lecture métier](lecture-metier.md) et [reprise](reprise.md).

| Exigence | Preuve disponible et limite |
|---|---|
| FR-001 | Plan versionné, fuseau, jours, plages et plafond testés dans test_file et test_pilotage_api. |
| FR-002 | File ordonnée, retrait, resélection et réveils concurrents sur journal local. |
| FR-003 | Solde recalculé sur places réservées, engagées et libérées dans test_depart et test_boucle. |
| FR-004 | Réservation de cible et contrôle lié à la révision. Vérificateur simulé. |
| FR-005 | Le report confirmé précède la libération dans le relevé du graphe. |
| FR-006 | Pièces et rattachement sur données injectées. Qualification des sources par le rôle en attente. |
| FR-007 | Ordre et reprise du programme de recherche testés sur doubles. |
| FR-008 | Modèles et contrôles de provenance testés. Discernement autonome à évaluer. |
| FR-009 | Régulateur persistant, attente et plafond testés. Solde gratuit réel inconnu. |
| FR-010 | Onze corrections en simulation. Écritures conditionnelles sur instance à qualifier. |
| FR-011 | Justification du processus dans le brief simulé. Les quatre groupes comparatifs sont stables sur les doubles. |
| FR-012 | Classement et départage déterministes testés. Pertinence métier à évaluer. |
| FR-013 | Validation du brief sur les modèles. Qualité des décisions à évaluer. |
| FR-014 | Versions et retrait du profil vérifiés par test_ressources et test_revue. |
| FR-015 | Contrôles de forme et de niveau. Les lecteurs indépendants n’ont pas rendu leurs avis. |
| FR-016 | Assemblage, empreinte et verdict contrôlés sur exemples. Les 37 variantes Reviewer passent sur doubles. |
| FR-017 | Rangs des corrections et réparation JSON vérifiés, y compris en V3. |
| FR-018 | Départ sur validation exacte et fournisseur simulé uniquement. |
| FR-019 | Courses retrait, opposition et engagement, expiration à la borne et clôture interrompue testées. |
| FR-020 | Domaines, copies cachées et inventaire tronqué sur doubles. Couverture réelle inconnue. |
| FR-021 | Acceptation, refus et incertitude enregistrés. Preuve fournisseur réelle indisponible. |
| FR-022 | Perte de réponse, reprise, rapprochement et absence de resoumission simulés. |
| FR-023 | Détail React et historique testés, y compris la lecture après purge. Navigation réelle non mesurée. |
| FR-024 | Orientation et exclusions sur boîtes fictives. Verdict des adresses génériques à qualifier. |
| FR-025 | Invitation simulée avant reprise de la recherche, une demande au plus par profil. Connecteur désactivé. |

## Critères de succès

| Critère | Résultat et portée |
|---|---|
| SC-001 | Boucle avec transports simulés, 100 fiches, 20 doublons, 80 appels distincts, 100 reports et 20 places restantes. Service seul avec exclusion supplémentaire, 79 appels. Le graphe natif complet a traité une fiche. |
| SC-002 | Incomplet. Aucun résultat de double lecture. Exiger 12 conformités et au moins 10 accords complets selon la [grille](lecture-metier.md). |
| SC-003 | Onze corrections sur doubles et tests de conflits. Deux passages natifs complets, huit corrections puis trois. |
| SC-004 | Quota inconnu, limite, attente et reprise simulés. Le graphe montre une reprise du quota. Cycle complet chez le fournisseur non établi. |
| SC-005 | Trois interruptions, références retrouvées. Mesures locales de 27,1 à 37,2 ms. Délai de consultation humaine dans Twenty inconnu. |
| SC-006 | Dix validations indépendantes sur dix sur doubles. Mutations rejetées et retrait du profil en V1 à V3 testés. |
| SC-007 | Orientation unique sur boîte admissible, refus des variantes ambiguës sur doubles. |
| SC-008 | Le signal précède la poursuite des deux branches sur le banc. Ambiguïté, limite et perte de réponse testées séparément. Les deux passages natifs confirment le signal précoce. Les incidents restent testés au niveau des scripts. |

## Rétention et architecture

La libération confirmée horodate la clôture dans la même transaction. Le worker vérifie la purge lors de son entretien périodique, même si les transports sont désactivés. Une base sectorielle sans table de clôtures reste inchangée. Après douze mois calendaires UTC, le 28 février pour une clôture le 29 février, il supprime notamment pièces, versions de travail, corrections, traces d’étapes et contrôles détaillés. Il conserve le journal des décisions, les références des tentatives, les clés antidoublon et les oppositions. Les dossiers ouverts, non acquittés ou incertains restent protégés, y compris les appels de recherche et invitations en suspens. Aucun âge de clôture n’est inventé pour les anciennes lignes sans horodatage. La purge concerne le journal SQLite local. Les exports du banc restent séparés.

Les tests d’architecture rapprochent les nœuds des deux graphes et leurs runtimes, vérifient les commandes des scripts et recherchent les références directes à Codex ou App Server dans le code Python concerné. Le contrôle des traces archivées et du répertoire temporaire, y compris SQLite, n’a détecté aucun motif de clé privée, jeton ou mot de passe recherché. Cette détection par motifs a une couverture limitée.

## Revue des cinq principes

| Principe | Conclusion |
|---|---|
| I · Twenty | Module et manifeste compilés. Compatibilité sur instance et droits réels à démontrer. |
| II · Zeroshot | Graphes validés et exécutés en isolation. Séparation scripts et agents vérifiée. Transport réel fermé. |
| III · Tests préalables | Tests rouges sur module absent, opération de recherche incertaine, traitement du catalogue en présence d’une sonde et affichage après purge. Tests ciblés verts après correction. |
| IV · DeepEval | 194 dossiers simulés évalués. Les tests Python vérifient les scripts et l’intégrité des archives. Évaluation d’un modèle autonome et double lecture humaine en attente. |
| V · Modules | Journal, rétention, ports de transport et évaluateur séparés. Régressions sectorielles incluses. |

## Conditions d’activation

Conformément à la [recherche de faisabilité](../research.md), maintenir les accès externes inactifs tant que les preuves suivantes manquent.

1. **Journal commun obligatoire.** Démontrer que toute mutation de sélection et toute désinscription applicable, y compris une modification directe, un import ou une opposition sur la personne d’origine en orientation, passent par le journal avant engagement. Vérifier les deux ordres concurrents sur instance réelle. Les tests des méthodes locales seules ne couvrent pas les autres chemins d’écriture.
2. Vérifier sur Twenty 2.26.0 les droits par personne, les anciens enregistrements, les lots et la condition atomique sur version et statut, y compris les champs composites.
3. Qualifier le transport, la recherche après perte d’accusé, les permissions et les refus effectifs de chaque rôle en reprise. La sonde native expose encore message_user. Maintenir le refus de lancement connecté.
4. Prouver la disponibilité des expériences et publications LinkedIn, les permissions d’invitation et la gestion des limites. Conserver l’invitation désactivée.
5. Attester coûts, solde et délais TinyFish. Qualifier version, coût, cible exacte et boîtes génériques du vérificateur.
6. Prouver l’inventaire Thunderbird exhaustif, les Cci et la pagination, le départ direct autorisé, la signature unique, l’absence de répétition interne et la corrélation interrogeable après perte de réponse. Sans preuve, conserver l’incertitude.
7. Évaluer les rôles sur un modèle qualifié et recueillir les deux lectures indépendantes avant de conclure sur la qualité métier.

## Rejouer

Depuis la racine, définir PYTHON_DEEPEVAL sur le Python de l’environnement dédié avec DeepEval 3.7.2. Les trois tests de rendu utilisent les instantanés de la même exécution Python.

```bash
D=specs/003-prospection-ia
export ENRICH_RECETTE_SC005="$(mktemp -d)"
export ENRICH_TRACES_ISOLEES="$(mktemp -d)/graphe"
bash evaluation/prospection/run.sh --collecte "$ENRICH_TRACES_ISOLEES"
.venv/bin/python -m evaluation.prospection.preuve_pilotage "$ENRICH_TRACES_ISOLEES"
.venv/bin/python -B -m pytest -q -p no:cacheprovider tests "$D/evaluation/test_score.py"
(cd apps/twenty && npm test -- --maxWorkers=2 --silent=false && npm run build)
"$PYTHON_DEEPEVAL" -m evaluation.prospection.evaluate --catalogue "$D/evaluation/cas-deepeval.json" --traces "$D/preuves/recette-roles"
```

## Régénérer des traces brutes

Chaque commande lance un rôle à la fois, avec un nouveau run par cas et une destination neuve. Pour fractionner un rôle, ajouter après la destination le numéro de lot à partir de zéro et le nombre total de lots. Les 165 sessions ont été réparties sur deux lots par rôle, sauf Angle sur trois. Les réponses prédéfinies sont propres aux données de ce catalogue.

```bash
racine=$(mktemp -d)
for role in recherche persona angle writer reviewer sender
do
    bash evaluation/prospection/run.sh "--$role" "$racine/$role"
done
```

Les sorties se trouvent dans chaque sous-répertoire du rôle avec les journaux du moteur. Les avis ne sont pas reproduits par le banc. Avant une nouvelle mesure, relire les sorties, documenter chaque critère puis regrouper les traces sous un même répertoire, par rôle et identifiant. Sans ces avis le résultat est incomplet.
