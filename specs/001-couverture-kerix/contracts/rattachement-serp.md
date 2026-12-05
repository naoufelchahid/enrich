# Contrat de rattachement SERP

Le rôle intervient dans le passage « SERP domaines manquants », entre la
lecture du dataset Apify et l’ouverture éventuelle de la recherche de personnes.
Le service appelle le rôle à travers Codex Server App. Le graphe ci-dessous
décrit la frontière de T014. La liaison au profil de campagne et son activation
relèvent de T027 et de la condition d’intégration décrite dans le plan.

```mermaid
flowchart TD
    K[Relire l’instantané Kerix] --> S{Site Kerix exploitable}
    S -- Oui --> C[Domaine confirmé]
    S -- Site manquant ou invalide --> A[Réserver et soumettre le lot SERP Apify]
    A --> R[Journaliser le run et lire le dataset]
    A -- Réponse incertaine --> P[Rapprocher avant toute relance]
    R -- Incident fournisseur --> I[Reprendre]
    R -- Lecture réussie --> G{Tous les fragments réservés pour la requête sont lisibles}
    G -- Non --> I
    G -- Aucun résultat organique --> B[Conserver au bilan sans domaine confirmé]
    G -- Preuves disponibles --> J{Jugement déjà acquis}
    J -- Non --> M[Rôle de rattachement SERP]
    M --> V[Valider et journaliser la décision]
    J -- Oui --> V
    V -- Confirmation valide --> C
    V -- Ambigu ou preuves insuffisantes --> B
    V -- Incident ou sortie invalide --> I
    C --> N[Recherche de personnes éligible]
```

L’entrée fournit `cibles` (références Kerix et identité nom, ville, activité),
`autres` (autres fiches de l’instantané et domaines Kerix connus) et `preuves`
(identifiants locaux, URL, titres, extraits et domaines candidats de chaque
source). Les membres réservés pour une requête sont évalués ensemble sur les
résultats de leurs fragments. Une fiche déjà couverte, exclue du lot, reste
dans `autres` pour départager les titulaires. Une lecture manquante ou invalide
d’un fragment réservé suspend le jugement du groupe. Les résultats identiques
sont présentés une seule fois au rôle. Les verdicts du groupe sont appliqués
dans la même transaction, y compris en reprise.

Les [instructions du rôle](../../../prospection/zeroshot/rattachement-serp.md)
et le [schéma de sortie](../../../prospection/zeroshot/rattachement-serp.schema.json)
sont versionnés par empreinte. Une décision par cible indique le verdict, le
domaine éventuel, les références fournies et la justification. Pour une
confirmation, le domaine doit appartenir à une source citée et être admissible.
L’inventaire des candidats accepte les noms DNS cités sans schéma. Le service
rejette une confirmation si Kerix attribue déjà le domaine ou un domaine
parent à une autre fiche de l’instantané. Un même site ne peut confirmer deux
cibles de la requête commune. Le dossier
expose comme source principale une référence qui contient le domaine retenu
et garde les autres citations. Un résultat organique vide a pour motif
`serp_sans_resultat`. Un verdict `preuves_insuffisantes` exprime un jugement
sur les éléments disponibles. Ces situations laissent le site non confirmé.

Le journal `evaluations_serp` conserve les entrées, preuves brutes, sorties,
versions et incidents. Une évaluation commune est associée à un lot et ses
preuves brutes indiquent le lot et le membre de chaque observation. À preuves
et versions identiques dans la campagne, le premier jugement valide enregistré
sert de référence. Si deux reprises ont déjà appelé le modèle, chaque sortie ou
incident est journalisé et les deux reprises appliquent le jugement de référence.
Une nouvelle version est évaluée sur les preuves conservées. Une réponse
invalide ou une panne du modèle déclenche une reprise sur ces preuves tant
qu’aucun jugement valide n’a été enregistré.

## Recette

Depuis la racine du dépôt, avec Python équipé de `prospection/requirements.txt`
et un exécutable `codex` authentifié sur le chemin de commandes, lancer la
recette avec le modèle configuré. `ENRICH_MODELE_SERP` sélectionne le modèle,
par défaut `gpt-6.1-sol`. Codex Server App doit pouvoir écrire dans son propre
répertoire d’état et joindre le fournisseur du modèle. La recette utilise un
transport Apify simulé et n’envoie que des preuves synthétiques au modèle.

```sh
.venv/bin/python -B -m unittest prospection.tests.test_domaines_kerix -q
.venv/bin/python -B -m prospection.tests.eval_agent_serp
```
