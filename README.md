# GeoCoord CH

Proof of concept — géocodage d'adresses suisses avec carte interactive, stockage SQLite et conteneurisation Docker.

---

## Description

Cette application Streamlit permet de rechercher une adresse en Suisse via l'API officielle swisstopo, de sélectionner le résultat pertinent, de visualiser la position sur une carte avec les tuiles swisstopo, et de persister les coordonnées (LV95 + WGS84) dans une base SQLite. Une interface de mise à jour permet de repositionner manuellement un point en cliquant directement sur la carte.

**Statut** : Proof of Concept — pas destiné à la production.

---

## Documentation officielle

- [geo.admin.ch Search API](https://docs.geo.admin.ch/access-data/search.html)
- [WMTS swisstopo](https://api3.geo.admin.ch/services/sdiservices.html#wmts)
- [Systèmes de coordonnées suisses (LV95 / EPSG:2056)](https://www.swisstopo.admin.ch/fr/connaissances-faits/mensuration-geodesie/cadres-de-reference/local/lv95.html)
- [Formules de conversion LV95 ↔ WGS84 (swisstopo PDF)](https://www.swisstopo.admin.ch/content/swisstopo-internet/fr/online/calculation-services/_jcr_content/contentPar/tabs/items/documents_calculati/tabPar/downloadlist/downloadItems/19_1467103078233.download/ch1903wgs84_f.pdf)

---

## Architecture

```
getgeocoord/
├── Dockerfile                  # Image Python 3.11-slim
├── docker-compose.yml          # Service geocoord + volume data/
├── data/                       # Volume persistant — geocoord.db (SQLite)
├── app/
│   ├── main.py                 # Interface Streamlit (3 sections)
│   ├── geocoder.py             # Appels API geo.admin.ch + conversions coords
│   ├── db.py                   # Couche SQLite (init, upsert, update, delete)
│   └── requirements.txt
└── tests/
    ├── test_geocoder.py        # Tests unitaires geocoder (mock HTTP)
    └── test_db.py              # Tests unitaires db (SQLite en mémoire)
```

### Flux de données

```
[Utilisateur]
     │
     ▼
[Streamlit UI]
     │  searchText + sr=2056
     ▼
[geo.admin.ch API]  ──►  résultats : label, x/y LV95, lat/lon WGS84
     │
     ▼
[SQLite — locations]
     │  lat/lon WGS84
     ▼
[Folium / WMTS swisstopo]  ──►  carte interactive
     │  last_clicked (WGS84)
     ▼
[Conversion WGS84 → LV95]  ──►  UPDATE SQLite
```

### Schéma de la base de données

```sql
CREATE TABLE locations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    label      TEXT    NOT NULL UNIQUE,   -- une entrée par adresse
    detail     TEXT,
    x_lv95     REAL    NOT NULL,          -- Easting  LV95 (≈ 2'600'000)
    y_lv95     REAL    NOT NULL,          -- Northing LV95 (≈ 1'200'000)
    lon        REAL    NOT NULL,          -- longitude WGS84
    lat        REAL    NOT NULL,          -- latitude  WGS84
    created_at TEXT    NOT NULL,
    updated_at TEXT    NOT NULL
);
```

### Coordonnées

| Source | Système | Usage |
|--------|---------|-------|
| API `sr=2056` → champs `x`/`y` | LV95 (EPSG:2056) | Stockage, affichage Swiss |
| API → champs `lat`/`lon` | WGS84 (EPSG:4326) | Carte Leaflet/Folium |
| Clic carte → formules swisstopo | WGS84 → LV95 | Mise à jour manuelle |

La conversion WGS84 → LV95 (lors d'un clic carte) utilise les formules approchées officielles swisstopo (précision ~50 m, sans dépendance externe).

---

## Prérequis

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) ≥ 4.x

---

## Utilisation

### Démarrer l'application

```bash
git clone <repo>
cd getgeocoord
docker compose up --build
```

Ouvrir [http://localhost:8501](http://localhost:8501).

### Arrêter

```bash
docker compose down
```

Les données SQLite sont persistées dans `./data/geocoord.db`.

### Sections de l'interface

| Section | Description |
|---------|-------------|
| **1. Recherche** | Saisir une adresse → liste de résultats → aperçu carte → sauvegarder |
| **2. Historique** | Tableau de toutes les adresses enregistrées avec leurs coordonnées |
| **3. Modifier** | Sélectionner une adresse → cliquer sur la carte → enregistrer la nouvelle position |

---

## Tests

```bash
# Depuis la racine du projet (Python 3.11+ requis)
pip install requests pytest
python -m pytest tests/ -v
```

31 tests — couverture : parsing API, conversions LV95/WGS84, CRUD SQLite.

---

## Limites du POC

- Pas d'authentification
- Un seul enregistrement par adresse (pas d'historique des versions)
- Conversion WGS84 → LV95 approchée (~50 m) — suffisant pour usage cartographique
- Pas de pagination de l'historique
- Pas de déploiement HTTPS
