# Séjour ski aux Deux Alpes

Site du séjour de Thomas et Eliot, du 27 février au 6 mars 2027 : trajet, transports, station en 3D, logements, budget, planning et valise.

En ligne : https://latternerthomas.github.io/ski-deux-alpes/

Relief : EU-DEM (OpenTopoData). Pistes, remontées, routes et bâtiments : © contributeurs OpenStreetMap (ODbL).


## Mise à jour automatique des logements

Chaque matin, GitHub Actions (`.github/workflows/logements.yml`) lance `scripts/maj_logements.py`.
Le script relit la centrale officielle booking.les2alpes.com (2 adultes, 27/02 → 06/03/2027) et écrit `logements.json`
avec les logements à 900 € maximum et à 300 m des pistes au plus. Le site compare ce fichier à sa liste :
un logement réservé passe en « Plus dispo », un nouveau apparaît avec l'étiquette « Nouveau ».
Pour lancer la mise à jour à la main : onglet **Actions** → « Mise à jour des logements » → **Run workflow**.
