# Proposition pour la préparation des brouillons

Dans l’éditeur local, sélectionner **Profiles → enrich-brouillons-proposition**. Pour rouvrir l’interface, lancer `zeroshot ui` et ouvrir l’adresse affichée. Pour importer la proposition sur une autre machine, exécuter depuis ce dossier :

```sh
zeroshot profile set enrich-brouillons-proposition --graph graphe.json --runtime-config runtime-apercu.json
```

Le service fournirait une admission chargée et versionnée à la place de l’appel à `simuler`. Une enveloppe `etat` contient l’état métier sérialisé en JSON. La recherche produit une note sourcée quand Browsentic est activé. Une recherche insuffisante rend un blocage métier en version 0. Une indisponibilité du navigateur est un échec technique.

La rédaction utilise le profil, le brief, le pattern et les éventuelles corrections. La relecture contrôle le sens du texte. Le contrôle Python vérifie ensuite les chemins des preuves, même si le relecteur a approuvé. Chaque retour en rédaction incrémente la version. Une troisième version encore à corriger rend le dernier brouillon et son motif au service. Le worker conserve ses contrôles de version et d’éligibilité, ses réservations SQLite et la synchronisation vers Twenty.

Zeroshot appelle directement trois agents Codex avec le modèle local configuré pour cette proposition, `gpt-6.2-astra`, et un effort élevé. Le chercheur dispose des outils Browsentic de consultation. Le rédacteur conserve sa session pendant les corrections. Le relecteur ouvre une session indépendante à chaque version. Les instructions de chaque agent sont éditables dans le graphe. Le seul script exécute le contrôle déterministe des preuves. Le répertoire de travail prévu est la racine du dépôt, où se trouvent les rôles éditoriaux et le vérificateur.

Le profil est une proposition locale. La validation du CLI couvre la définition du graphe et les liaisons de runtime. L’intégration au service nécessite encore une recette sur les résultats métier, puis un amendement au principe III de la constitution et un ADR.
