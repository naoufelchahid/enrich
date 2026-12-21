# Référence avant modification des scripts

Bloc initial de quickstart.md, Python 3.12.3 dans .venv, le 16 décembre 2026. Pytest a réussi 51 tests en 10,73 s (20 classement, 20 vérification, 11 file et worker). Le contrôle JSON a confirmé 194 couples uniques et concordants, dont 137 avec expected_calls. Répartition par rôle — recherche 25, persona 27, angle 34, writer 42, reviewer 37, sender 29.

Résolution séparée par uv pip install -e '.[test,evaluation]' dans un environnement neuf. uv pip check sans conflit avec FastAPI 0.168.1, Pydantic 2.14.4 et DeepEval 3.7.2. L’environnement sectoriel conserve FastAPI 0.167.0.
