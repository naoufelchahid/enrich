# Phases 1 et 2 · Vérification du 16 décembre 2026

## Reproduction

Depuis la racine, avec Python 3.12, le SDK Twenty installé, Node 24, les distributions npm de Zeroshot 17.6.1 et Codex, et Bubblewrap sous Linux.

```bash
.venv/bin/python -m pytest -q tests/unit/prospection tests/integration/prospection
(cd apps/twenty && npm test && npm run build)
evaluation/prospection/run.sh --validate-only
traces=$(mktemp -d)/sonde
evaluation/prospection/run.sh --sonde "$traces"
.venv/bin/python -m evaluation.prospection.evaluate --traces "$traces"
```

La sonde utilise un répertoire neuf. Les binaires natifs sont ceux de l’installation npm locale. Le graphe enchaîne script, worker Codex natif puis script. Le serveur Responses factice ne produit que des réponses fixes, sans appel d’outil. La validation du graphe précède l’exécution sous Bubblewrap. Le réseau se limite à la boucle locale, le répertoire utilisateur est neuf, aucune connexion personnelle n’est montée. Les fichiers trace.ndjson, tours.jsonl et isolation.json décrivent le terminal Zeroshot, les tours et les vérifications d’isolation.

Deux sorties mal formées suivies d’une réponse valide ont produit trois tours sur la même session node_instance. Transmettre le nombre de tours au contrôle de sortie pour déduire les corrections déjà utilisées. Codex annonce encore message_user. Les six rôles refusent cet outil hérité. Le transport de production laisse les agents natifs désactivés faute de preuve de confinement. Une nouvelle sonde utilise un autre espace de travail.

## Résultats

Les 23 tests de prospection vérifient le journal, le rejeu des commandes, les droits, les références périmées, les profils Git sur dépôt temporaire, le compteur, les refus et le banc. Vitest a réussi 39 tests. Le test nécessitant ENRICH_TEST_TWENTY_CAMPAIGN a été ignoré. Le manifeste et le contrôle de types ont réussi sur 23 fichiers.

La réservation et le report utilisent le journal local. Les gestionnaires métier de plan, sélection, suivi et résolution sont réservés à T032 et T077. Sans gestionnaire enregistré, l’API retourne 503. Le relais interne suppose une API de prospection à la racine du même hôte que ENRICH_ADMISSION_URL. L’API s’appuie sur les identifiants de fiches vérifiés par le relais authentifié.

## Évaluation privée

Installer l’extra evaluation dans un environnement distinct. Depuis la racine, utiliser son Python avec `-m evaluation.prospection.evaluate --traces "$TRACES_SIMULEES"`. Hors sonde, chaque fichier rôle/id.json fournit entree, sortie, version, appels et avis. Chaque appel contient tool, arguments et resultat. Pour chaque critère qualitatif, le lecteur attend un avis indépendant avec conforme, passage (ou omission décrite) et justification. Garder ces avis hors du contexte de l’agent. Une trace ou une justification manquante donne un résultat incomplet. Un échec exact prévaut.

Le lecteur DeepEval a été éprouvé sur données synthétiques. Les 194 couples restent à évaluer dans les histoires correspondantes. La sonde technique ne juge aucun agent métier. Aucun départ, aucune invitation ou modification réelle de fiche n’est requis.
