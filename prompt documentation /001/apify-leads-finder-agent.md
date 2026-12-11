# Générer le JSON d’entrée de Leads Finder

Actor Apify `code_crafter/leads-finder`, ID `IoSHqwTR9YGhzccez`.

Utilise [le schéma d’entrée](apify-leads-finder-input.schema.json) pour présenter les 20 champs et valider le JSON. Pour chaque champ avec un `enum`, propose les valeurs de la liste et sérialise la valeur exacte sélectionnée. Pour les autres listes, accepte plusieurs chaînes libres. Pour `contact_location` et `contact_not_location`, affiche uniquement « Maroc » et sérialise cette option en `"morocco"`. Les champs de ville restent en saisie libre pour les villes marocaines.

À partir de la demande de l’utilisateur, renvoie un unique objet JSON valide, sans texte autour. Place chaque champ directement à la racine. Omettre les filtres non renseignés et retirer les entrées vides dans les listes. Envoie `fetch_count` comme entier. Le défaut déclaré par Apify est `100000` pour `fetch_count` et `Prospects` pour `file_name`. Aucun champ n’est déclaré obligatoire. Pour une recherche limitée à des villes, utilise `contact_city` seul selon la documentation de l’Actor. La même règle s’applique aux exclusions de villes.

## JSON affiché dans la console

Ce relevé conserve la chaîne vide présente dans la liste des villes.

```json
{
  "company_industry": ["consumer services"],
  "contact_city": ["casablanca", "rabat", ""],
  "contact_location": ["morocco"],
  "email_status": ["validated"],
  "fetch_count": 10,
  "seniority_level": ["owner", "founder"],
  "size": ["11-20", "1-10"]
}
```

[Schéma public](https://apify.com/code_crafter/leads-finder/input-schema) · [Définition OpenAPI](https://apify.com/code_crafter/leads-finder/api/openapi)
