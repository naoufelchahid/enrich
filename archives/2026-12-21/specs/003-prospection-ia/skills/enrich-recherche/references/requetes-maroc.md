# Requêtes TinyFish pour les entreprises marocaines

Utilise cette bibliothèque pour choisir la prochaine opération utile. Les sources proposées sont des points de départ. Ne consulte pas chaque domaine et ne traduis pas systématiquement la même requête. Les exemples utilisent une entreprise fictive.

## Construire la requête

1. Identifie l’étape FR-007 en cours et l’information qui manque. Réutilise les résultats encore valides avant de demander un nouvel appel.
2. Pars du nom commercial attesté. Ajoute un seul élément distinctif utile, par exemple la ville, une gamme ou un métier. Garde la raison sociale complète pour départager les homonymes.
3. Limite les recherches et les sources au français (`fr`) et à l’anglais (`en`). Privilégie le français. Utilise l’anglais si les publications de l’entreprise ou le contexte international le justifient. Conserve le nom original si aucune autre graphie officielle n’est connue. Ne traduis jamais une marque de ta propre initiative.
4. Dans search, indique le but dans `purpose`, la requête dans `query`, le pays dans `location` et la langue dans `language`. Pour cibler une source, utilise `include_domains` avec les domaines séparés par des virgules. Utilise `domain_type` égal à `news` pour la presse et à `web` pour les autres recherches.
5. Dans les deux champs de texte, limite-toi aux informations publiques de l’entreprise. Ne transmets ni identité du prospect, ni adresse personnelle, ni données internes, ni notes du CRM. Ouvre seulement les résultats prometteurs avec fetch_content. Un extrait du moteur ne suffit jamais à établir un fait.

## Étapes et sources

| Étape | Sources et requêtes à adapter | Décision |
| --- | --- | --- |
| Identifier le site | `"Atlas Froid" Agadir froid industriel contact`. En cas de doute, consulter les informations publiques de [DirectInfo via l’OMPIC](https://www.ompic.ma/index.php/fr/services-rcc) ou de [Kerix](https://www.kerix.net/fr/annuaire-entreprise/kerix). | Recouper identité, ville et activité. Une fiche d’annuaire aide à trouver un domaine. Seul le site officiel identifié peut justifier une correction. Aucune commande de document ni accès payant. |
| Site officiel | Suivre le plan ou la navigation. Pour une page absente de la navigation, cibler le domaine vérifié avec `include_domains` et les termes `demande de devis références` ou `request a quote`. | Respecter l’ordre Contact, Présentation, Produits et services, Offres, Références, Actualités, Carrières. Ne pas relire une page commune à plusieurs rubriques. |
| Recrutement au Maroc | [ReKrute](https://www.rekrute.com/) et [Dreamjob](https://www.dreamjob.ma/). Essayer `"Atlas Froid" Agadir recrutement` ou `"Atlas Froid" Morocco hiring`. | Vérifier l’employeur réel, le lieu, la publication originale sur 90 jours et les missions décrites. Une agence qui ne nomme pas son client ne permet pas d’attribuer le poste. |
| Presse récente | [Les Inspirations ÉCO](https://leseco.ma/) et [Morocco World News](https://www.moroccoworldnews.com/). Chercher `"Atlas Froid" Agadir` ou `"Atlas Froid" Morocco`. | Examiner les 12 derniers mois. Ajouter un terme comme « extension » uniquement si une piste le justifie. Distinguer date de publication, date du fait et reprise d’un communiqué. |
| Salons | Choisir le salon selon l’activité. Exemples, [SIAM](https://www.salon-agriculture.ma/) pour l’agriculture ou [liste GITEX Africa 2026](https://exhibitors.gitexafrica.com/gitex-africa-2026/Exhibitor) pour le numérique. Chercher `"nom attesté" exposants "nom du salon" année` ou `"nom attesté" exhibitor Morocco`. | Calculer l’édition pertinente à partir de la date du dossier. Une inscription au catalogue confirme une annonce. Ne pas en déduire une présence effective. |
| Appels d’offres | [Portail marocain des marchés publics](https://www.marchespublics.gov.ma/). Chercher `"nom attesté" résultat attribution`. | Identifier le rôle exact, acheteur, soumissionnaire ou attributaire. Ne déduire aucune attribution d’un simple avis. |
| Cas partenaires | Cibler un partenaire identifié avec `"nom attesté" retour d’expérience` ou `"nom attesté" customer story`. | Distinguer ce que décrit le partenaire de ce que confirme l’entreprise. Un projet ancien ne prouve pas un usage actuel. |
| Fédérations | Selon le métier, [FENAGRI](https://www.fenagri.org/) ou [AMICA](https://www.amica.org.ma/). Rechercher `"nom attesté" adhérent` ou `"nom attesté" member`. | Vérifier l’entité et l’édition de l’annuaire. Une tendance du secteur ne prouve aucune pratique individuelle. |

Les quatre dernières étapes ne s’ouvrent que si le site, le recrutement et la presse laissent le dossier sans tâche crédible. Réévaluer après chaque étape complémentaire. Les sources extérieures restent des indices, y compris les registres et fédérations.

## Exemples d’arguments de search

Le premier exemple vise les missions décrites dans une annonce. Le second cherche une publication locale indépendante. Le troisième correspond à une entreprise dont les communications internationales sont en anglais. Choisir la variante adaptée au dossier.

```json
{
  "query": "\"Atlas Froid\" Agadir recrutement",
  "purpose": "Identifier les missions des postes ouverts au Maroc par cette entreprise de froid industriel.",
  "location": "MA",
  "language": "fr",
  "domain_type": "web",
  "include_domains": "rekrute.com,dreamjob.ma"
}
```

```json
{
  "query": "\"Atlas Froid\" Agadir froid industriel",
  "purpose": "Vérifier les actualités de cette entreprise à Agadir et leur date de publication.",
  "location": "MA",
  "language": "fr",
  "domain_type": "news",
  "include_domains": "leseco.ma"
}
```

```json
{
  "query": "\"Atlas Froid\" Morocco industrial refrigeration",
  "purpose": "Find dated reporting about the Moroccan company and distinguish it from similarly named firms.",
  "location": "MA",
  "language": "en",
  "domain_type": "news"
}
```

Avant chaque appel daté, complète les arguments avec `after_date` au format AAAA-MM-JJ, calculé depuis la date de référence du dossier. Pour inclure le jour limite, place le filtre un jour avant le début de la fenêtre puis vérifie la date originale sur la page. Écarte les publications futures. Ne combine pas ce filtre avec `recency_minutes`. Une date inconnue ne prouve aucune actualité.

## Ajuster sans épuiser le budget

- **Trop d’homonymes.** Ajoute une caractéristique attestée. Si deux sociétés portent le même nom dans la même ville, rapproche les mentions légales, le domaine et l’activité. Ne fusionne jamais une enseigne et un distributeur sur la seule base du nom. Si le doute subsiste, écarte la source.
- **Résultats vides.** Enlève un filtre trop strict ou essaie une graphie attestée si cette modification a une chance précise de retrouver une source. Sinon passe à l’étape suivante. Ne transforme jamais une recherche vide en preuve d’absence.
- **Doublons.** Évite les variantes qui ne changent que la ponctuation ou un synonyme. Vérifie les URL déjà consultées et les reprises du même communiqué. Deux reprises ne constituent pas deux confirmations indépendantes.
- **Peu d’opérations restantes.** Compte une opération par search et par URL de fetch_content. Si quatre opérations restent après le site, prévois une recherche et une lecture pour le recrutement, puis autant pour la presse. Si deux restent, privilégie les deux recherches et conserve les liens non lus comme points à vérifier, hors preuves et indices. Signale toute couverture partielle. Ces exemples guident la dépense du budget, sans imposer un quota par source.
- **Reprise.** Conserve l’étape, les requêtes et URL déjà traitées, le budget restant fourni par le régulateur et la prochaine opération exacte. Une recherche réussie suivie d’une limitation avant lecture reprend sur l’URL. Ne rejoue pas la recherche. Un plafond de dossier atteint met fin aux appels. Un quota de compte inconnu ou épuisé impose une attente, sans bascule vers un service payant.
