# Enrich

Enrich qualifie des contacts professionnels, prépare et relit des brouillons avec LangGraph, puis journalise leur transmission par Thunderbird et la synchronisation vers Twenty.

## Démarrer

Depuis la racine, exécuter la suite locale avec uv. Les tests utilisent des données d’exemple et des services simulés.

```sh
uv run --isolated --no-project --with-requirements prospection/requirements.txt python -m unittest discover -s prospection/tests -q
```

Le [guide d’exploitation](prospection/EXPLOITATION.md) décrit la simulation et les commandes du pilote. La [constitution](.specify/memory/constitution.md) fixe la cible d’architecture et les règles de développement. Les scripts Spec Kit de cette installation utilisent PowerShell 7 (`pwsh`).

## Première amélioration proposée

Afficher dans Twenty le résultat d’une simulation de campagne. L’opérateur doit retrouver le verdict, la version du brouillon et, en cas de blocage, son motif. Une demande de simulation ne déclenche aucun envoi. Spécifier ce parcours avec `$speckit-specify` avant de préparer le plan et les tâches.
