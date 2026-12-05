# Guide de validation — Couverture Kerix

## Vérifier le socle disponible

Depuis la racine du dépôt, avec Python 3, uv et le CLI Zeroshot sur le chemin de commandes, lancer les suites qui utilisent des données contrôlées. Aucun compte fournisseur ou envoi de message n’est nécessaire.

```sh
uv run --isolated --no-project --with-requirements prospection/requirements.txt python -m unittest discover -s prospection/tests -q
python3 -m unittest discover -s docs/propositions/zeroshot/couverture -q
python3 -m unittest discover -s docs/propositions/zeroshot -q
```

Résultat observé pendant la planification : 16 tests du service et 2 tests dans chacune des deux suites de maquette réussissent. La suite historique sous Python 3.14 émet des avertissements de connexions SQLite non fermées dans les tests.

Pour valider les liaisons des deux graphes depuis les fichiers de proposition, le CLI accepte les commandes suivantes. La seconde utilise une enveloppe minimale pour la validation du schéma d’entrée.

```sh
zeroshot run --graph docs/propositions/zeroshot/couverture/graphe.json --runtime-config docs/propositions/zeroshot/couverture/runtime.json --title "Validation Kerix" --input docs/propositions/zeroshot/couverture/exemple.json --validate-only
fichier_etat=$(mktemp)
echo '{"etat":"{}"}' > "$fichier_etat"
zeroshot run --graph docs/propositions/zeroshot/graphe.json --runtime-config docs/propositions/zeroshot/runtime-apercu.json --title "Validation des brouillons" --input "$fichier_etat" --validate-only
rm -- "$fichier_etat"
```

Résultat attendu et observé pour chaque graphe : `{"valid":true}`. Cette étape contrôle la structure et les liaisons. Les comportements des agents, des fournisseurs et du module intégré se vérifient ci-dessous.

### Relevé T001 du 3 décembre 2026

Les cinq commandes ci-dessus ont été exécutées depuis la racine, sur `feat/couverture-kerix` à la révision `79069f6`, avant toute modification de l’application.

| Commande (cible) | Code retour | Résultat observé |
| --- | ---: | --- |
| Suite du service (`prospection/tests`) | 0 | 16 tests réussis en 0,729 s |
| Suite de couverture (`docs/propositions/zeroshot/couverture`) | 0 | 2 tests réussis en 0,004 s |
| Suite de brouillons (`docs/propositions/zeroshot`) | 0 | 2 tests réussis en 0,002 s |
| Validation statique de la couverture (`couverture/graphe.json`) | 0 | `{"valid":true}` |
| Validation statique des brouillons (`zeroshot/graphe.json`) | 0 | `{"valid":true}` |

Les suites de maquette ont utilisé Python 3.12.3 et les validations statiques Zeroshot 17.6.1. Pour la suite du service, uv 0.12.1 a utilisé `prospection/requirements.txt` (`langgraph==1.2.24`). Un premier appel à uv a quitté avec le code 2 avant les tests car son cache était en lecture seule. Après autorisation d’écriture dans le cache, la même commande a réussi. Aucune dépendance manquante ni aucun avertissement SQLite observé lors du rejeu.

## Recette de la fonctionnalité après implémentation

**Préparation.** Dans un workspace Twenty de test, installer le module et raccorder un service avec une base SQLite de recette, les graphes versionnés, des fournisseurs simulés, un navigateur contrôlé et un transport qui enregistre les remises. Préparer une rubrique paginée déterministe et le jeu de 100 entreprises du parcours 3 de la spécification. Fixer le brief, l’horloge et les réponses par entreprise. Conserver les identifiants attendus de chaque groupe. Exécuter les nouveaux tests d’intégration avec la commande de découverte `unittest` du service ci-dessus. La livraison doit inclure ces jeux de recette et leurs adaptateurs.

| Critère | Action dans la campagne | Résultat à contrôler |
| --- | --- | --- |
| SC-001 | Lancer depuis Twenty. Ajouter un doublon entre deux pages et une société étrangère au retour d’un acteur. Ouvrir chacune des cinq parts. | 100 lignes distinctes. Parts 32, 13, 10, 25, 20 et couverture 45 %. Vérifier les identifiants de chaque vue, le dernier passage, le motif et la prochaine action. |
| SC-002 | Rejouer avec plus de 50 entreprises couvertes au premier passage et au moins un dossier encore éligible. Rejouer sous le repère avec passages épuisés. | Les dossiers éligibles continuent au-dessus du repère. Le bilan final sous le repère affiche le taux acquis et les motifs. |
| SC-003 | Fournir un domaine Kerix, un officiel trouvé par SERP, un homonyme et un incident fournisseur. Inspecter les entrées des lots. | Seuls les domaines manquants éligibles passent en SERP. L’homonyme reçoit zéro recherche de contacts. L’incident conserve une action de reprise. |
| SC-004 | Classer A puis B. Donner à A un verdict accepté, puis, dans une campagne distincte, un verdict invalide. Répéter avec un décideur vérifié déjà connu. | A seul au premier passage. Après A accepté, zéro dépense. Après A invalide, B qualifié seul au dernier passage, sans découverte supplémentaire. Réutilisation prioritaire du décideur déjà vérifié. |
| SC-005 | Donner A indéterminé avec puis sans B, moteur secondaire distinct puis identique, catch-all sans preuve individuelle et verdicts contradictoires. | B prioritaire. Sinon A seul pour avis indépendant. L’identité du moteur est vérifiable. Moteur identique ou inconnu, absence de preuve, contradiction ou ligne manquante ne donnent aucune admission injustifiée. |
| SC-006 | Commencer avec une boîte générique puis fournir une personne identifiée par une page officielle, sans LinkedIn. | Générique dans Twenty, zéro brouillon pour la boîte. Le repli continue. La personne admise sur la bonne fiche devient l’unique destinataire éligible. |
| SC-007 | Interrompre avant réponse Apify, après retour du run, à mi-dataset et après création CRM. Reprendre et tenter deux reprises simultanées. Inclure une ligne dédoublée, un lot vide et un dossier en échec. | Un run rapproché est relu. Si le rapprochement reste ambigu le dossier attend. Zéro nouveau paiement pour un travail acquis, aucune admission dupliquée, plafonds respectés, bilan disponible pour les autres. |
| SC-008 | Rejouer recherche désactivée, insuffisante, puis navigateur indisponible. Introduire une preuve invalide après revue favorable, épuiser trois versions, puis tester une version approuvée hors et dans le créneau. Couper après transmission ou avant synchronisation. | Profil seul, blocage v0 et incident technique sont distingués. Toute correction est relue, seule la version exacte approuvée atteint le worker. Transmission incertaine protégée, reçu confirmé resynchronisé sans réexpédition. |

**Passage en intégration.** Avant la bascule, vérifier sur le workspace cible les écritures et réimports avec ou sans LinkedIn, l’accès aux cinq listes et aux paramètres, puis inspecter les nœuds et instructions dans l’éditeur Zeroshot. Avec les graphes liés à leurs agents natifs, vérifier la session du rédacteur et la nouvelle session du relecteur à chaque version. Vérifier l’accès effectif du processus de recherche aux pages via Browsentic et la preuve de l’indépendance du moteur secondaire. La fiche d’exploitation signale un ancien refus d’ouverture d’onglet dans le processus non interactif : reproduire ce contrôle dans le contexte du service. Consigner le résultat de chaque frontière avant activation. [Guide d’exploitation](../../prospection/EXPLOITATION.md) · [Contrat de remise](contracts/admission-worker.md)
