"""Database persistence, ForeignKey integrity, and cache-independence tests."""
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from journeys.models import Journey, TruckProfile
from restrictions.models import RestrictionFinding
from restrictions.test_e2e_integration import _http_get_router
from routes.models import Route
from weather.models import RouteRecommendation, WeatherAnalysis, WeatherCheckpoint


def _future_iso(hours: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


class DatabasePersistenceTests(TestCase):
    """Verify SQLite persistence across all 7 models, history APIs, and cache clearing."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    def test_truck_profile_create_list_retrieve_and_invalid_rejection(self) -> None:
        bad = self.client.post(
            "/api/v1/truck-profiles/",
            data={"height_m": -2, "width_m": 2.5, "length_m": 10, "tare_weight_kg": 5000, "payload_capacity_kg": 10000, "axle_count": 3},
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(TruckProfile.objects.count(), 0)

        created = self.client.post(
            "/api/v1/truck-profiles/",
            data={
                "name": "NH44 Heavy Semi",
                "truck_type": "semi_trailer",
                "height_m": 4.1,
                "width_m": 2.5,
                "length_m": 16.5,
                "tare_weight_kg": 8000,
                "payload_capacity_kg": 22000,
                "actual_payload_kg": 14000,
                "axle_count": 5,
                "is_loaded": True,
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        tp_id = created.json()["truck_profile"]["id"]
        self.assertEqual(TruckProfile.objects.count(), 1)

        listed = self.client.get("/api/v1/truck-profiles/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.json()["count"], 1)

        detail = self.client.get(f"/api/v1/truck-profiles/{tp_id}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.json()["truck_profile"]["effective_gvw_kg"], 22000.0)

    def test_truck_profile_update_delete_and_named_only_filter(self) -> None:
        named = self.client.post(
            "/api/v1/truck-profiles/",
            data={
                "name": "TN-37-BK-4421 (Volvo FH16)",
                "truck_type": "container",
                "height_m": 4.2,
                "width_m": 2.5,
                "length_m": 16.5,
                "tare_weight_kg": 14000,
                "payload_capacity_kg": 28000,
                "actual_payload_kg": 28000,
                "axle_count": 6,
                "is_loaded": True,
            },
            format="json",
        )
        self.assertEqual(named.status_code, status.HTTP_201_CREATED)
        tp_id = named.json()["truck_profile"]["id"]

        # Create an unnamed profile (like a journey snapshot)
        unnamed = self.client.post(
            "/api/v1/truck-profiles/",
            data={
                "truck_type": "rigid_2_axle",
                "height_m": 3.2,
                "width_m": 2.3,
                "length_m": 8.0,
                "tare_weight_kg": 5000,
                "payload_capacity_kg": 8000,
                "actual_payload_kg": 4000,
                "axle_count": 2,
                "is_loaded": True,
            },
            format="json",
        )
        self.assertEqual(unnamed.status_code, status.HTTP_201_CREATED)

        named_list = self.client.get("/api/v1/truck-profiles/?named_only=true")
        self.assertEqual(named_list.status_code, status.HTTP_200_OK)
        self.assertEqual(named_list.json()["count"], 1)
        self.assertEqual(named_list.json()["truck_profiles"][0]["id"], tp_id)

        updated = self.client.patch(
            f"/api/v1/truck-profiles/{tp_id}/",
            data={
                "name": "TN-37-BK-4421 (Updated)",
                "truck_type": "container",
                "height_m": 4.2,
                "width_m": 2.5,
                "length_m": 16.5,
                "tare_weight_kg": 14000,
                "payload_capacity_kg": 28000,
                "actual_payload_kg": 0,
                "axle_count": 6,
                "is_loaded": False,
            },
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.json()["truck_profile"]["name"], "TN-37-BK-4421 (Updated)")
        self.assertFalse(updated.json()["truck_profile"]["is_loaded"])
        self.assertEqual(updated.json()["truck_profile"]["effective_gvw_kg"], 14000.0)

        deleted = self.client.delete(f"/api/v1/truck-profiles/{tp_id}/")
        self.assertEqual(deleted.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/v1/truck-profiles/?named_only=true").json()["count"], 0)

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_full_pipeline_persists_all_models_and_survives_cache_clear(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "elements": [
                    {
                        "type": "way",
                        "id": 901,
                        "center": {"lat": 12.1000, "lon": 78.1000},
                        "tags": {"bridge": "yes", "maxheight": "3.5"},
                    }
                ]
            },
        )

        # 1. Validate & save Journey + TruckProfile
        val_resp = self.client.post(
            "/api/v1/journeys/validate/",
            data={
                "origin": {"id": "o1", "name": "Bengaluru", "latitude": 12.9716, "longitude": 77.5946},
                "destination": {"id": "d1", "name": "Chennai", "latitude": 13.0827, "longitude": 80.2707},
                "departure_datetime": _future_iso(12),
                "departure_timezone": "Asia/Kolkata",
                "truck_profile": {
                    "truck_type": "semi_trailer",
                    "height_m": 4.0,
                    "width_m": 2.5,
                    "length_m": 16.0,
                    "tare_weight_kg": 8000,
                    "payload_capacity_kg": 22000,
                    "actual_payload_kg": 12000,
                    "axle_count": 5,
                    "is_loaded": True,
                },
            },
            format="json",
        )
        self.assertEqual(val_resp.status_code, status.HTTP_200_OK)
        journey = val_resp.json()["journey"]
        jid = journey["journey_id"]
        self.assertEqual(Journey.objects.count(), 1)
        self.assertEqual(TruckProfile.objects.count(), 1)

        # 2. Generate & save candidate Routes
        route_resp = self.client.post(
            "/api/v1/routes/generate/",
            data={
                "journey_id": jid,
                "origin": journey["origin"],
                "destination": journey["destination"],
                "departure_datetime": journey["departure_datetime"],
                "departure_timezone": journey["departure_timezone"],
                "load_weight_lb": journey["load_weight_lb"],
                "truck_profile": journey["truck_profile"],
            },
            format="json",
        )
        self.assertEqual(route_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(Route.objects.filter(journey_id=jid).count(), 2)

        # 3. Analyze Weather + Restrictions & save all analysis models
        analyze_resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": jid, "interval_miles": 50},
            format="json",
        )
        self.assertEqual(analyze_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(WeatherAnalysis.objects.filter(journey_id=jid).count(), 2)
        self.assertGreater(WeatherCheckpoint.objects.filter(analysis__journey_id=jid).count(), 0)
        self.assertEqual(RestrictionFinding.objects.filter(journey_id=jid).count(), 1)
        self.assertEqual(RouteRecommendation.objects.filter(journey_id=jid).count(), 1)

        # 4. Wipe FileBasedCache completely and verify DB-backed retrieval & selection still work
        cache.clear()

        select_resp = self.client.post(
            "/api/v1/routes/select/",
            data={"journey_id": jid, "route_id": route_resp.json()["routes"][1]["route_id"]},
            format="json",
        )
        self.assertEqual(select_resp.status_code, status.HTTP_200_OK)

        history = self.client.get("/api/v1/journeys/")
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertEqual(history.json()["count"], 1)

        detail = self.client.get(f"/api/v1/journeys/{jid}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail.json()["routes"]), 2)
        self.assertEqual(
            detail.json()["journey"]["selected_route_id"],
            route_resp.json()["routes"][1]["route_id"],
        )

        analysis = self.client.get(f"/api/v1/journeys/{jid}/analysis/")
        self.assertEqual(analysis.status_code, status.HTTP_200_OK)
        self.assertEqual(len(analysis.json()["routes"]), 2)
        self.assertIsNotNone(analysis.json()["recommendation"])

        # 5. Re-running analyze after cache clear must not duplicate DB rows
        analyze_again = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": jid, "interval_miles": 50},
            format="json",
        )
        self.assertEqual(analyze_again.status_code, status.HTTP_200_OK)
        self.assertEqual(WeatherAnalysis.objects.filter(journey_id=jid).count(), 2)
        self.assertEqual(RestrictionFinding.objects.filter(journey_id=jid).count(), 1)
        self.assertEqual(RouteRecommendation.objects.filter(journey_id=jid).count(), 1)
