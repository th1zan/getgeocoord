"""
geocoder.py
Appels à l'API geo.admin.ch Search Service.
Référence : https://docs.geo.admin.ch/access-data/search.html
"""

import re

import requests

API_URL = "https://api3.geo.admin.ch/rest/services/ech/SearchServer"
TIMEOUT = 10  # secondes
_MAX_SEARCH_LEN = 200  # l'API documente un max de 10 mots, on limite en chars


def _strip_html(text: str) -> str:
    """Supprime les balises HTML d'une chaîne."""
    return re.sub(r"<[^>]+>", "", text).strip()


def search_address(text: str, limit: int = 5) -> list[dict]:
    """
    Recherche une adresse via l'API geo.admin.ch.

    Paramètres
    ----------
    text  : texte de recherche (adresse, localité…)
    limit : nombre max de résultats (défaut 5, max 50)

    Retourne
    --------
    Liste de dicts avec les clés :
        label       : texte affiché nettoyé (sans HTML)
        detail      : détail brut de l'API
        x_lv95      : Easting LV95  (champ "y" de l'API avec sr=2056)
        y_lv95      : Northing LV95 (champ "x" de l'API avec sr=2056)
        lat         : latitude WGS84  (toujours présent dans la réponse)
        lon         : longitude WGS84 (toujours présent dans la réponse)
        origin      : type d'origine (address, gazetteer, gg25…)
        weight      : score de similarité API
    """
    if not text or not text.strip():
        return []
    if len(text) > _MAX_SEARCH_LEN:
        raise ValueError(f"Adresse trop longue (max {_MAX_SEARCH_LEN} caractères).")

    params = {
        "searchText": text,
        "type": "locations",
        "origins": "address",
        "limit": limit,
        "sr": 2056,  # LV95 → x/y retournés en LV95
    }

    response = requests.get(API_URL, params=params, timeout=TIMEOUT)
    response.raise_for_status()

    raw_results = response.json().get("results", [])
    results = []

    for item in raw_results:
        attrs = item.get("attrs", {})
        results.append(
            {
                "label": _strip_html(attrs.get("label", "")),
                "detail": attrs.get("detail", ""),
                # Attention : avec sr=2056, l'API nomme "y" l'Easting et "x" le Northing
                "x_lv95": attrs.get("y"),   # Easting  E (≈ 2'600'000)
                "y_lv95": attrs.get("x"),   # Northing N (≈ 1'200'000)
                "lat": attrs.get("lat"),
                "lon": attrs.get("lon"),
                "origin": attrs.get("origin", ""),
                "weight": item.get("weight", 0),
            }
        )

    return results


def lv95_to_wgs84_approx(x_lv95: float, y_lv95: float) -> tuple[float, float]:
    """
    Conversion approchée LV95 → WGS84 via les formules officielles swisstopo.
    Précision ~1m — suffisant pour affichage carte.

    Source : https://www.swisstopo.admin.ch/content/swisstopo-internet/fr/online/
             calculation-services/_jcr_content/contentPar/tabs/items/
             documents_calculati/tabPar/downloadlist/downloadItems/
             19_1467103078233.download/ch1903wgs84_f.pdf

    Paramètres
    ----------
    x_lv95 : Easting  LV95 (≈ 2'600'000)
    y_lv95 : Northing LV95 (≈ 1'200'000)

    Retourne
    --------
    (lat_wgs84, lon_wgs84)
    """
    # Déplacement par rapport au point fondamental Berne (LV95)
    Y = (x_lv95 - 2_600_000) / 1_000_000
    X = (y_lv95 - 1_200_000) / 1_000_000

    # Longitude en degrés
    lon = (
        2.6779094
        + 4.728982 * Y
        + 0.791484 * Y * X
        + 0.1306 * Y * X * X
        - 0.0436 * Y * Y * Y
    )
    lon_deg = lon * 100 / 36

    # Latitude en degrés
    lat = (
        16.9023892
        + 3.238272 * X
        - 0.270978 * Y * Y
        - 0.002528 * X * X
        - 0.0447 * Y * Y * X
        - 0.0140 * X * X * X
    )
    lat_deg = lat * 100 / 36

    return lat_deg, lon_deg


def wgs84_to_lv95_approx(lat: float, lon: float) -> tuple[float, float]:
    """
    Conversion approchée WGS84 → LV95 via les formules officielles swisstopo.
    Utilisée lorsque l'utilisateur clique sur la carte pour repositionner un point.

    Paramètres
    ----------
    lat : latitude WGS84
    lon : longitude WGS84

    Retourne
    --------
    (x_lv95, y_lv95)  — Easting, Northing
    """
    lat_s = (lat * 3600 - 169_028.66) / 10_000
    lon_s = (lon * 3600 - 26_782.5) / 10_000

    x_lv95 = (
        2_600_072.37
        + 211_455.93 * lon_s
        - 10_938.51 * lon_s * lat_s
        - 0.36 * lon_s * lat_s * lat_s
        - 44.54 * lon_s * lon_s * lon_s
    )

    y_lv95 = (
        1_200_147.07
        + 308_807.95 * lat_s
        + 3_745.25 * lon_s * lon_s
        + 76.63 * lat_s * lat_s
        - 194.56 * lon_s * lon_s * lat_s
        + 119.79 * lat_s * lat_s * lat_s
    )

    return x_lv95, y_lv95
