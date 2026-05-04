"""
tests/test_geocoder.py
Tests unitaires pour geocoder.py.
"""

from unittest.mock import MagicMock, patch

import pytest

from geocoder import (
    _strip_html,
    lv95_to_wgs84_approx,
    search_address,
    wgs84_to_lv95_approx,
)

# ---------------------------------------------------------------------------
# _strip_html
# ---------------------------------------------------------------------------

class TestStripHtml:
    def test_removes_bold_tag(self):
        assert _strip_html("<b>Zürich</b>") == "Zürich"

    def test_removes_italic_tag(self):
        assert _strip_html(
            "<i>Populated Place</i> <b>Wabern</b>"
        ) == "Populated Place Wabern"

    def test_plain_text_unchanged(self):
        assert _strip_html("Bahnhofstrasse 1") == "Bahnhofstrasse 1"

    def test_empty_string(self):
        assert _strip_html("") == ""

    def test_strips_surrounding_whitespace(self):
        assert _strip_html("  <b>Test</b>  ") == "Test"


# ---------------------------------------------------------------------------
# Conversion de coordonnées
# ---------------------------------------------------------------------------

class TestLv95ToWgs84:
    """
    Point de référence : Berne (Bundeshaus)
    LV95 : E 2 600 000, N 1 200 000  →  WGS84 ≈ 46.9480°N, 7.4396°E
    Source formule approx. swisstopo.
    """

    def test_berne_latitude(self):
        lat, lon = lv95_to_wgs84_approx(2_600_000, 1_200_000)
        assert abs(lat - 46.9480) < 0.01

    def test_berne_longitude(self):
        lat, lon = lv95_to_wgs84_approx(2_600_000, 1_200_000)
        assert abs(lon - 7.4396) < 0.01

    def test_returns_tuple_of_two_floats(self):
        result = lv95_to_wgs84_approx(2_600_000, 1_200_000)
        assert len(result) == 2
        assert all(isinstance(v, float) for v in result)


class TestWgs84ToLv95:
    """
    Conversion inverse : WGS84 → LV95.
    Même point de référence Berne.
    Tolérance ~5m acceptable pour la formule approchée.
    """

    def test_berne_easting(self):
        x, y = wgs84_to_lv95_approx(46.9480, 7.4396)
        assert abs(x - 2_600_000) < 500

    def test_berne_northing(self):
        x, y = wgs84_to_lv95_approx(46.9480, 7.4396)
        assert abs(y - 1_200_000) < 500

    def test_roundtrip_consistency(self):
        """Un aller-retour LV95 → WGS84 → LV95 doit rester proche du départ."""
        x0, y0 = 2_683_000, 1_247_000  # Zürich approx
        lat, lon = lv95_to_wgs84_approx(x0, y0)
        x1, y1 = wgs84_to_lv95_approx(lat, lon)
        assert abs(x1 - x0) < 500
        assert abs(y1 - y0) < 500


# ---------------------------------------------------------------------------
# search_address (mocké — pas d'appel réseau)
# ---------------------------------------------------------------------------

MOCK_API_RESPONSE = {
    "results": [
        {
            "id": 12345,
            "weight": 100,
            "attrs": {
                "label": "<b>Bahnhofstrasse 1</b> Zürich",
                "detail": "bahnhofstrasse 1 8001 zuerich",
                "y": 2_683_471.0,   # Easting LV95
                "x": 1_247_502.0,   # Northing LV95
                "lat": 47.376887,
                "lon": 8.539866,
                "origin": "address",
            },
        }
    ]
}


class TestSearchAddress:
    @staticmethod
    def _mock_get(*args, **kwargs):
        mock_resp = MagicMock()
        mock_resp.json.return_value = MOCK_API_RESPONSE
        mock_resp.raise_for_status.return_value = None
        return mock_resp

    def test_returns_list(self):
        with patch("geocoder.requests.get", side_effect=self._mock_get):
            result = search_address("Bahnhofstrasse 1 Zürich")
        assert isinstance(result, list)

    def test_result_has_expected_keys(self):
        with patch("geocoder.requests.get", side_effect=self._mock_get):
            result = search_address("Bahnhofstrasse 1 Zürich")
        assert len(result) == 1
        item = result[0]
        for key in (
            "label", "detail", "x_lv95", "y_lv95", "lat", "lon", "origin", "weight"
        ):
            assert key in item, f"Clé manquante : {key}"

    def test_label_has_no_html(self):
        with patch("geocoder.requests.get", side_effect=self._mock_get):
            result = search_address("Bahnhofstrasse 1 Zürich")
        assert "<" not in result[0]["label"]

    def test_coordinates_mapped_correctly(self):
        """y de l'API → x_lv95, x de l'API → y_lv95."""
        with patch("geocoder.requests.get", side_effect=self._mock_get):
            result = search_address("Bahnhofstrasse 1 Zürich")
        item = result[0]
        assert item["x_lv95"] == 2_683_471.0
        assert item["y_lv95"] == 1_247_502.0

    def test_empty_results(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status.return_value = None
        with patch("geocoder.requests.get", return_value=mock_resp):
            result = search_address("xxxxxxxxxxx")
        assert result == []

    def test_api_error_raises(self):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = Exception("HTTP 500")
        with patch("geocoder.requests.get", return_value=mock_resp):
            with pytest.raises(Exception, match="HTTP 500"):
                search_address("test")
