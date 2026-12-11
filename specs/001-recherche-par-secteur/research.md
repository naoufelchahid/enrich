# Recherche technique · Recherche par secteur

## Tests Python

**Décision.** Utiliser pytest pour les tests unitaires des quatre scripts, du service de lancement, des règles de file et de réconciliation, et des transformations. Appliquer le cycle rouge, vert, refactorisation. Paramétrer les cas de validation, les verdicts et les dénominateurs. Utiliser des fichiers SQLite temporaires, une horloge contrôlée et des doubles injectés pour Apify, Twenty et Zeroshot. Les tests unitaires s'exécutent sans réseau ni identifiants. Prévoir une suite pytest d'intégration et une validation de la Twenty App dans un espace de test.

**Justification.** Les fixtures isolent les effets externes tout en permettant de tester les transactions SQLite, l'expiration et les écritures incertaines. Le graphe de cette fonctionnalité contient quatre nœuds script. Le principe DeepEval s'appliquera à tout futur nœud agent Codex.

**Alternative examinée.** `unittest` propose des moyens similaires. Le choix explicite du projet pour cette fonctionnalité est pytest. [Documentation pytest sur les fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)

## Application Twenty et service HTTP

**Décision.** Développer la Twenty App en TypeScript avec le SDK compatible avec l'instance cible. Ajouter un élément de navigation `PAGE_LAYOUT` vers une `STANDALONE_PAGE`, avec un `FRONT_COMPONENT` pour l'historique et le formulaire. Utiliser un objet personnalisé Campagne et une page `RECORD_PAGE` pour les fiches. Une fonction logique HTTP authentifiée transmet la demande au service FastAPI avec un secret côté serveur et applique l'autorisation du compte Twenty configuré. L'instance cible doit être identifiée au démarrage de l'implémentation. Vérifier alors le chargement des composants, les droits, le chemin d'appel et la portée des identifiants dans un espace de test.

**Justification.** La page autonome porte explicitement l'action « Nouvelle campagne » même quand l'historique est vide. Les fiches sont accessibles par leur identifiant Twenty. La fonction serveur permet de garder les identifiants d'intégration hors du navigateur. Le service Python dispose d'un contrat HTTP testable avec les mêmes outils que les scripts.

**Alternatives examinées.** Une vue d'objet seule laisse moins de contrôle sur l'action dans l'état vide. Le type `RECORD_FORM` est déclaré dans le SDK documenté avec un rendu encore indisponible. [Navigation Twenty](https://docs.twenty.com/developers/extend/apps/layout/navigation-menu-items) · [Pages Twenty](https://docs.twenty.com/developers/extend/apps/layout/page-layouts) · [Tests FastAPI](https://fastapi.tiangolo.com/tutorial/testing/)

## Exécution Zeroshot

**Décision.** Prendre Zeroshot 17.6.1, présent localement, comme référence de compatibilité initiale. Exécuter le graphe en mode workspace local Linux, avec un `seq` de quatre `step` liés à des bindings `kind: script`, des sorties JSON contractuelles et un état de succès explicite. Fournir des arguments fixes et des entrées structurées. Fixer un essai par étape et désactiver les checkpoints du workspace. Le service soumet avec `--detach` et `--submission-key`, conserve le run ID et suit l'état jusqu'à un résultat terminal. Le service borne séparément la confirmation du démarrage et l’exécution. À échéance, il révoque l’autorisation, confirme l’absence du run ou son arrêt via `force-stop`, puis clôt la réconciliation des écritures engagées avant de reprendre la file.

**Justification.** La CLI locale a accepté la structure à quatre scripts avec `--validate-only`. Les secrets requis par les scripts doivent être déclarés comme connexions côté hôte. Le jeton Twenty reste au service, seul point d'entrée des mutations. Le délai d’exécution part du démarrage effectif observé du graphe. Vérifier sur la version épinglée les événements de démarrage, la réconciliation par clé après expiration et la mise à disposition du fichier privé par le lanceur local.

**Alternatives examinées.** Une suite de commandes Python pilotée directement par le serveur écarterait le graphe exigé. L'arrêt d'un processus d'observation Zeroshot ne suffit pas à arrêter le run. [Contrat des scripts 17.6.1](https://github.com/the-open-engine/zeroshot/blob/v17.6.1/docs/reference/runtime-plan.md#script) · [Contrôle des exécutions 17.6.1](https://github.com/the-open-engine/zeroshot/blob/v17.6.1/docs/guides/observe-and-control.md) · [Idempotence de la soumission locale 17.6.1](https://github.com/the-open-engine/zeroshot/blob/v17.6.1/zeroshot/src/native_v2_cli/local/submission.rs)

## Persistance, reprise et fournisseurs

**Décision.** Utiliser une SQLite persistante locale pour la file FIFO et le journal des opérations, avec un worker propriétaire de l'unique place d'exécution. Une transaction attribue le rang et réserve la place. Les critères, l'échéance et la clé de soumission permettent la reprise après redémarrage. Chaque exécution utilise une SQLite de travail indépendante. L’archive JSON est publiée atomiquement sur le volume persistant dans un répertoire par campagne. Sa référence est indépendante des fichiers de travail et la purge est rejouable. Le client officiel Apify récupère l'intégralité du dataset de chaque acteur après succès. Les exemples versionnés avec la spécification servent à vérifier la forme des données.

**Justification.** La file et l'import doivent survivre à un redémarrage et éviter les doublons. Le cache de travail peut être retiré une fois l'exécution et la réconciliation closes. Le service gère l'archive brute indépendamment du bilan. Pour les créations CRM, journaliser l'intention avant envoi, puis relire l'issue en cas de réponse perdue. Préférer une identité CRM stable relisible et une contrainte d'unicité vérifiée sur l'instance. Conserver les cas encore incertains en réconciliation, en particulier lorsque le délai expire pendant une mutation.

**Alternatives examinées.** Une file en mémoire perd les admissions au redémarrage. Un broker séparé apporterait une dépendance supplémentaire pour la version mono-utilisateur et la file à un seul worker. [Client Python Apify](https://github.com/apify/apify-client-python) · [Leads Finder](https://apify.com/code_crafter/leads-finder/api/python) · [Email Verifier](https://apify.com/account56/email-verifier/api/python)
