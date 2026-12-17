# Plan de correction de la recherche par secteur

**12 décembre 2026** · Dossier actif Spec Kit `002-correctifs-recette-sectorielle` · Branche Git de préparation `main` · [Spécification](spec.md)

L’objectif prioritaire est de terminer un lot déjà qualifié quand Twenty confirme tardivement une écriture. La collecte, le filtre d’adresses, la vérification, l’admissibilité par verdict exact `ok`, la déduplication et l’admission FIFO de 001 restent les références. L’autre priorité est de pouvoir saisir et relire fidèlement les 20 champs dans Twenty.

## Contexte technique et structure

| Surface | Modules et contraintes |
|---|---|
| Service Linux | Python 3.12, FastAPI, httpx, SQLite. Dans `src/enrich/`, adapter `api.py`, `storage.py`, `worker.py`, `zeroshot.py`, `import_service.py` et `crm.py`. Réutiliser le journal, le créneau unique et les projections versionnées. |
| Graphe | Étendre uniquement `graphs/recherche-par-secteur/graph.json`. Après `collecte → normalisation → qualite → importation`, ajouter le nœud script `verification_import` et le déclarer dans `runtime.json`. Il vérifie le journal et l’issue CRM. Lorsqu’il reste du travail exécutable, il rend la main au nœud `importation` existant. |
| CRM et interface | Twenty et SDK 2.26.0, React et TypeScript. Dans `apps/twenty/src/`, adapter les métadonnées d’objets, vues et rôles, les pages, les fonctions logiques et les composants existants du formulaire, de la liste, de la fiche et du bilan. Préserver les identifiants installés. |
| Recette | pytest avec SQLite temporaire et clients simulés, Vitest, build SDK, puis espace Twenty de test. Cibles mesurables : zéro collecte en reprise, zéro doublon après deux reprises, 14 et 22 colonnes source, largeurs utiles 360 et 960 px. |

## Séquence de réalisation

1. **Diagnostic et témoin (FR-001 à FR-003).** Capturer un import ordinaire et reproduire l’arrêt après confirmation tardive dans un test rouge. Consigner le rang source, l’opération, l’issue CRM, l’état du worker et les lignes restantes. Prendre ELECTRICAL comme cas de régression.
2. **Reprise durable (FR-001 à FR-003).** Migrer la SQLite existante de façon additive. Protéger les artefacts qualifiés du nettoyage, valider sur Zeroshot 17.6.1 le retour vers le même nœud d’import dans un run actif et l’entrée à la vérification après perte du run. Le worker réserve le créneau et restaure le contexte durable. Le graphe décide de la suite du lot. Faire passer les six cas du scénario 1 avant le raccordement du bouton. [Modèle de données](data-model.md) · [Contrat de reprise](contracts/reprise.md)
3. **Vues et enrichissement CRM (FR-004 à FR-007, FR-020).** Inventorier les champs installés, associer chaque clé source à une colonne, compléter les champs métier et ajouter les relations d’origine. Relever les fiches témoins avant import selon SC-002. Depuis la fiche ouverte dans le suivi People ou Companies, relier l’action de rattrapage du module Twenty au service Python pour cette seule fiche et y restituer le résultat par champ. Prévisualiser les champs vides et les origines prouvées. Vérifier sur l’instance le mécanisme d’écriture conditionnelle avant d’activer l’application du rattrapage pour les champs concernés (FR-005). Raccorder le suivi aux essais d’envoi individuels effectivement enregistrés. [Contrat Twenty](contracts/twenty.md)
4. **Formulaire, navigation et bilan (FR-009 à FR-019).** Garder le même catalogue, le même contrat d’admission et le tableau de liste livré. Adapter le formulaire, la fiche et le bilan dans leurs composants actuels. Relier chaque action au bon identifiant de campagne. Vérifier le rendu dans le panneau réel, y compris la hauteur du widget. [Contrat d’interface](contracts/interface.md)
5. **Retrait Kerix (FR-008).** Relever le propriétaire de déploiement, l’usage des champs et les dépendances dans l’espace cible. Soumettre l’inventaire des données au responsable. Une fois leur sort consigné, appliquer cette décision et retirer les seuls éléments exclusifs à la source et dans l’installation. Redéployer et rejouer les parcours sectoriels et les relations People–Companies.

## Contrôle constitutionnel

| Principe | Entrée en recherche | Revue après conception |
|---|---|---|
| I · Module Twenty | Interface intégrée obligatoire | Formulaire, panneau, vues natives et relations dans l’app existante. Valider le build SDK et les points d’extension sur 2.26.0. |
| II · Graphe Zeroshot | Orchestration par scripts à responsabilité unique | Un seul graphe, cinq nœuds script. Le vérificateur décide de la transition et l’importateur assure les écritures CRM. |
| III · TDD Python | Tests du comportement d’abord | Reproduire la panne avant correction. Appliquer rouge, vert, refactorisation à la réconciliation, au mapping, au rattrapage et aux transitions. |
| IV · DeepEval | Applicable aux changements de comportement d’agent Codex | Les deux parcours emploient des scripts. Aucun changement d’agent à évaluer. |
| V · Contrats explicites | Réutiliser les frontières de 001 | Admission, opération d’import et projection restent les frontières. La commande de reprise a son propre contrat. |

Les deux revues de conception passent sans dérogation. Les résultats d’exécution seront relevés pendant l’implémentation suivant le [guide de validation](quickstart.md). Les choix techniques et les alternatives figurent dans la [recherche](research.md).
