# Lecture métier SC-002 · 17 décembre 2026

**T063 reste ouverte.** Les 42 traces Writer et les 37 traces Reviewer ont été évaluées sur réponses déterministes avec DeepEval. Les cas de décision concrète et de simple synthèse donnent respectivement une acceptation et un refus. Les cas d’examen humain conservent le motif et le verdict sans produire de validation. Voir les [limites des résultats](recette.md).

Les douze messages de la grille commerciale ont passé l’assemblage et la relecture simulée, une demande par message et quatre angles déclinés chacun en A, B et C. Les corps B et C d’un même angle sont identiques après masquage. La demande les distingue au second passage. Les avis métier restent inconnus. Aucun accord calculé.

## Dossiers à distribuer séparément

| Lecteur | Premier passage | Après gel des réponses |
|---|---|---|
| 1 | [Corps seuls](lecture-sc002/lecteur-1/1-corps.csv) | [Demandes](lecture-sc002/lecteur-1/2-demandes.csv) |
| 2 | [Corps seuls](lecture-sc002/lecteur-2/1-corps.csv) | [Demandes](lecture-sc002/lecteur-2/2-demandes.csv) |

Conserver les réponses originales datées des deux personnes. La [clé interne](lecture-sc002/cle-interne.json) est réservée à la comparaison finale. Les codes M01 à M12 correspondent à des ordres différents par lecteur. Comparer les réponses après réconciliation par identifiant et empreinte. Ne jamais distribuer la clé aux lecteurs avant le gel des réponses.

## Protocole indépendant

1. Retenir les 12 messages commerciaux acceptés et inchangés, un par angle et par niveau A, B et C. Conserver séparément la correspondance entre identifiant anonyme, empreinte et brief. Écarter l’orientation standard de cet échantillon.
2. Chaque lecteur reçoit un exemplaire vierge de la grille, dans un ordre indépendant, avec le corps seul retourné par `evaluation.prospection.writer.masquer`. Retirer objet, signature, question finale et indices techniques. Demander « Quel processus reconnaissez-vous, de quelle entrée à quelle décision ? Quel bénéfice unique est proposé ? » Figer ces réponses avant de poursuivre.
3. Révéler uniquement la demande finale. Demander « Quelle suite le destinataire est-il invité à donner ? » Figer les réponses avant de communiquer les briefs ou l’avis de l’autre lecteur.
4. Comparer au brief sans modifier les lectures. Exiger une seule demande conforme au niveau pour 12 messages sur 12. Compter un accord complet uniquement si les deux lecteurs identifient correctement les trois éléments du même dossier. Seuil de 10 dossiers sur 12. Conserver les réponses originales et les écarts motivés.

## Reproduction

```bash
traces=specs/003-prospection-ia/preuves/recette-roles
"$PYTHON_DEEPEVAL" -m evaluation.prospection.evaluate --redaction --traces "$traces"
.venv/bin/python -m evaluation.prospection.lecture "$traces" "$(mktemp -d)/lecture"
```

Le générateur refuse de remplacer un répertoire existant afin de préserver les réponses. Les documents n’ont été envoyés à personne.

## Historique du 16 décembre

## Limites du banc

Les sessions Zeroshot exécutent les rôles natifs avec un fournisseur local qui restitue des exemples prédéfinis. L’expéditeur, la signature, les versions et la décision sont fictifs. Le détail Twenty affiche les versions depuis la projection autorisée de l’historique. La commande d’ouverture du détail dépend de T033. Les arrêts produisent un report local en attente de synchronisation. Le Sender simulé résout le jeton opaque sans effectuer de transmission.

Le test de retrait en V1, V2 et V3 relance le contrôle nominatif sur la révision suivante, injecte une décision figée et teste les deux corrections disponibles. Le parcours intégré de sélection et de décision ainsi que la recette des envois restent à valider. Les contrôles locaux ne mesurent pas la fidélité sémantique au brief.

## Résultats techniques

Les [deux traces résumées](redaction-simulations.json) montrent une acceptation dès V1 et une acceptation après correction en V2. Six puis huit sessions distinctes. Les identifiants de validation ne sont pas exportés. Les vérifications ont retrouvé le contenu exact, une seule validation par parcours et aucune transmission.

148 tests Python réussis sur la prospection et les 51 tests de référence. Twenty a réussi 44 tests et sa compilation. Un test conditionnel est resté désactivé.
