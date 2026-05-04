"""
main.py
Application Streamlit — Géocodage adresses suisses avec carte interactive.

Sections :
  1. Recherche d'adresse via geo.admin.ch
  2. Carte swisstopo (affichage + sélection)
  3. Historique des adresses sauvegardées + mise à jour des coordonnées
"""

import folium
import requests
import streamlit as st
from streamlit_folium import st_folium

import db
import geocoder

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
SWITZERLAND_CENTER = [46.8182, 8.2275]
DEFAULT_ZOOM = 8
POINT_ZOOM = 16

SWISSTOPO_TILES = (
    "https://wmts.geo.admin.ch/1.0.0/"
    "ch.swisstopo.pixelkarte-farbe/default/current/3857/{z}/{x}/{y}.jpeg"
)
SWISSTOPO_ATTR = "© <a href='https://www.swisstopo.admin.ch'>swisstopo</a>"

# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------
db.init_db()

st.set_page_config(
    page_title="GeoCoord CH",
    page_icon="🗺️",
    layout="wide",
)

st.title("🗺️ GeoCoord CH — Géocodage d'adresses suisses")
st.caption("Recherche via geo.admin.ch · Coordonnées LV95 + WGS84 · SQLite")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_map(
    lat: float | None = None,
    lon: float | None = None,
    zoom: int = DEFAULT_ZOOM,
    clickable: bool = False,
) -> folium.Map:
    """Crée une carte Folium centrée sur la Suisse ou sur un point donné."""
    center = [lat, lon] if (lat and lon) else SWITZERLAND_CENTER
    m = folium.Map(location=center, zoom_start=zoom, tiles=None)

    folium.TileLayer(
        tiles=SWISSTOPO_TILES,
        attr=SWISSTOPO_ATTR,
        name="Swisstopo",
        max_zoom=19,
    ).add_to(m)

    if lat and lon:
        folium.Marker(
            location=[lat, lon],
            tooltip="Position actuelle",
            icon=folium.Icon(color="red", icon="map-marker"),
        ).add_to(m)

    if clickable:
        folium.LatLngPopup().add_to(m)

    return m


def format_lv95(x: float, y: float) -> str:
    return f"E {x:,.0f}  N {y:,.0f}"


def _format_location_row(loc: dict) -> dict:
    """Transforme une entrée DB en dict d'affichage pour st.dataframe."""
    return {
        "ID": loc["id"],
        "Adresse": loc["label"],
        "LV95 E": f"{loc['x_lv95']:,.0f}",
        "LV95 N": f"{loc['y_lv95']:,.0f}",
        "Lat": f"{loc['lat']:.6f}",
        "Lon": f"{loc['lon']:.6f}",
        "Mis à jour": loc["updated_at"][:16],
    }


# ---------------------------------------------------------------------------
# Section 1 — Recherche d'adresse
# ---------------------------------------------------------------------------
st.header("1. Recherche d'adresse")

col_input, col_btn = st.columns([4, 1])
with col_input:
    query = st.text_input(
        "Adresse",
        placeholder="Ex: Bahnhofstrasse 1 Zürich",
        label_visibility="collapsed",
    )
with col_btn:
    search_clicked = st.button("🔍 Rechercher", use_container_width=True)

if "search_results" not in st.session_state:
    st.session_state.search_results = []

if search_clicked and query.strip():
    with st.spinner("Recherche en cours…"):
        try:
            st.session_state.search_results = geocoder.search_address(query.strip())
        except requests.exceptions.Timeout:
            st.error("L'API geo.admin.ch ne répond pas (timeout). Réessayez.")
            st.session_state.search_results = []
        except requests.exceptions.RequestException:
            st.error("Impossible de contacter l'API geo.admin.ch.")
            st.session_state.search_results = []
        except ValueError as exc:
            st.error(str(exc))
            st.session_state.search_results = []

results = st.session_state.search_results

if results:
    st.subheader("Résultats")
    options = {
        f"{r['label']}  —  {r['detail']}": i for i, r in enumerate(results)
    }
    selected_label = st.radio(
        "Sélectionnez une adresse :",
        list(options.keys()),
        label_visibility="collapsed",
    )
    selected = results[options[selected_label]]

    # Affichage des coordonnées de la sélection courante
    c1, c2, c3 = st.columns(3)
    c1.metric("LV95 (Easting)", f"{selected['x_lv95']:,.0f}")
    c2.metric("LV95 (Northing)", f"{selected['y_lv95']:,.0f}")
    c3.metric("WGS84", f"{selected['lat']:.6f}, {selected['lon']:.6f}")

    # Carte de prévisualisation
    st.subheader("Aperçu")
    preview_map = make_map(selected["lat"], selected["lon"], zoom=POINT_ZOOM)
    st_folium(preview_map, width=None, height=400, key="preview_map")

    if st.button("💾 Sauvegarder dans la base de données", type="primary"):
        db.upsert_location(
            label=selected["label"],
            detail=selected["detail"],
            x_lv95=selected["x_lv95"],
            y_lv95=selected["y_lv95"],
            lon=selected["lon"],
            lat=selected["lat"],
        )
        st.success(f"✅ **{selected['label']}** sauvegardé.")
        st.rerun()

elif search_clicked and query.strip():
    st.info("Aucun résultat pour cette recherche.")

# ---------------------------------------------------------------------------
# Section 2 — Historique & Mise à jour
# ---------------------------------------------------------------------------
st.divider()
st.header("2. Adresses sauvegardées")

locations = db.get_all_locations()

if not locations:
    st.info("Aucune adresse sauvegardée pour l'instant.")
else:
    # Tableau de synthèse
    table_data = [_format_location_row(loc) for loc in locations]
    st.dataframe(table_data, use_container_width=True, hide_index=True)

    # ---------------------------------------------------------------------------
    # Section 3 — Mise à jour interactive des coordonnées
    # ---------------------------------------------------------------------------
    st.divider()
    st.header("3. Modifier les coordonnées d'une adresse")
    st.caption(
        "Sélectionnez une adresse puis cliquez sur la carte"
        " pour repositionner le point."
    )

    loc_options = {f"[{loc['id']}] {loc['label']}": loc["id"] for loc in locations}
    selected_loc_key = st.selectbox(
        "Adresse à modifier :",
        list(loc_options.keys()),
    )
    selected_loc_id = loc_options[selected_loc_key]
    selected_loc = next(loc for loc in locations if loc["id"] == selected_loc_id)

    # Carte interactive (clic activé)
    lv95_str = format_lv95(selected_loc["x_lv95"], selected_loc["y_lv95"])
    st.write(
        f"Position actuelle : **{lv95_str}**"
        f" | WGS84 : {selected_loc['lat']:.6f}, {selected_loc['lon']:.6f}"
    )

    edit_map = make_map(
        selected_loc["lat"], selected_loc["lon"], zoom=POINT_ZOOM, clickable=True
    )

    map_result = st_folium(
        edit_map,
        width=None,
        height=500,
        key=f"edit_map_{selected_loc_id}",
    )

    # Récupération du clic
    clicked = map_result.get("last_clicked") if map_result else None

    if clicked:
        new_lat = clicked["lat"]
        new_lon = clicked["lng"]
        new_x, new_y = geocoder.wgs84_to_lv95_approx(new_lat, new_lon)

        st.info(
            f"📍 Nouvelle position sélectionnée :\n\n"
            f"**LV95** : {format_lv95(new_x, new_y)}\n\n"
            f"**WGS84** : {new_lat:.6f}, {new_lon:.6f}"
        )

        if st.button("💾 Enregistrer la nouvelle position", type="primary"):
            db.update_coordinates(
                location_id=selected_loc_id,
                x_lv95=new_x,
                y_lv95=new_y,
                lon=new_lon,
                lat=new_lat,
            )
            st.success("✅ Coordonnées mises à jour.")
            st.rerun()
    else:
        st.caption("👆 Cliquez sur la carte pour choisir un nouvel emplacement.")
