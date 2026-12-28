"""HTTP API, including the response shapes the Flutter app (fragy) parses."""

import pytest

from app.api.routes import perfumes as perfumes_route
from app.services.exceptions import (
    ImageUnreadableError,
    PerfumeNotFoundError,
    ServiceError,
)

from .fakes import perfume_row

PHOTO = b"\xff\xd8\xff\xe0 fake jpeg bytes"

# Error details the app maps to user messages (fragy scanner_error_mapper.dart).
UNREADABLE = "Could not clearly identify the perfume bottle. Please try a clearer photo."
NOT_FOUND = "Perfume identified but not found in our database."
UNAVAILABLE = "The identification service is currently unavailable."
UNEXPECTED = "An unexpected error occurred during identification."


def identify(client):
    return client.post(
        "/api/v1/perfumes/identify",
        files={"file": ("bottle.jpg", PHOTO, "image/jpeg")},
    )


def test_health(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Perfume Recognition API is live"}


def test_openapi_is_served_under_the_api_prefix(client):
    assert client.get("/api/v1/openapi.json").status_code == 200


class TestIdentify:
    def test_returns_the_matching_perfume(self, client, db, vision):
        db.rows = [perfume_row(id=7, name=" Layton ", brand="Parfums de Marly ")]

        response = identify(client)

        assert response.status_code == 200
        # fragy reads json['id'] and json['perfume']['name'].
        assert response.json() == {
            "id": 7,
            "perfume": {"name": "Layton", "brand": "Parfums de Marly"},
        }
        assert vision.images == [PHOTO]

    def test_requires_a_file(self, client):
        response = client.post("/api/v1/perfumes/identify")

        assert response.status_code == 422

    @pytest.mark.parametrize(
        ("error", "status", "detail"),
        [
            (ImageUnreadableError("blurry"), 422, UNREADABLE),
            (ServiceError("AI down"), 500, UNAVAILABLE),
        ],
    )
    def test_maps_vision_errors(self, client, vision, error, status, detail):
        vision.error = error

        response = identify(client)

        assert response.status_code == status
        assert response.json() == {"detail": detail}

    def test_an_unknown_perfume_is_a_404(self, client, db):
        db.rows = []

        response = identify(client)

        assert response.status_code == 404
        assert response.json() == {"detail": NOT_FOUND}

    def test_a_database_error_is_reported_as_unavailable(self, client, db):
        db.error = ConnectionError("Supabase down")

        response = identify(client)

        assert response.status_code == 500
        assert response.json() == {"detail": UNAVAILABLE}

    def test_an_unexpected_error_is_a_500(self, client, monkeypatch):
        async def broken(image_bytes):
            raise ValueError("bug")

        monkeypatch.setattr(perfumes_route, "scan_perfume", broken)

        response = identify(client)

        assert response.status_code == 500
        assert response.json() == {"detail": UNEXPECTED}

    def test_not_found_from_the_service_is_a_404(self, client, monkeypatch):
        async def missing(image_bytes):
            raise PerfumeNotFoundError("nope")

        monkeypatch.setattr(perfumes_route, "scan_perfume", missing)

        assert identify(client).status_code == 404


class TestGetPerfume:
    def test_returns_the_perfume_and_its_notes(self, client, db):
        db.rows = [perfume_row(id=7, notes_flat="Musk")]

        response = client.get("/api/v1/perfumes/7")

        assert response.status_code == 200
        # The shape fragy's Perfume.fromJson reads.
        assert response.json() == {
            "id": 7,
            "name": "Layton",
            "brand": "Parfums de Marly",
            "image_url": "https://images.example.com/layton.jpg",
            "notes": {
                "top": "Apple, Bergamot",
                "heart": "Lavender, Geranium",
                "base": "Vanilla, Cardamom",
                "flat": "Musk",
            },
        }
        (query,) = db.queries
        assert query.table == "perfumes"
        assert query.calls == [("select", "*"), ("eq", "id", 7)]

    def test_trims_name_and_brand_stored_with_spaces(self, client, db):
        # Rows imported before the importer fix end in a space.
        db.rows = [perfume_row(name="Layton ", brand=" Parfums de Marly ")]

        body = client.get("/api/v1/perfumes/7").json()

        assert body["name"] == "Layton"
        assert body["brand"] == "Parfums de Marly"

    def test_passes_missing_values_through_as_null(self, client, db):
        db.rows = [perfume_row(image_url=None, notes_top=None, notes_flat=None)]

        body = client.get("/api/v1/perfumes/7").json()

        assert body["image_url"] is None
        assert body["notes"]["top"] is None
        assert body["notes"]["flat"] is None

    def test_an_unknown_id_is_a_404(self, client, db):
        db.rows = []

        response = client.get("/api/v1/perfumes/404")

        assert response.status_code == 404
        assert response.json() == {"detail": "Perfume metadata not found."}

    def test_a_database_error_is_a_500(self, client, db):
        db.error = ConnectionError("Supabase down")

        response = client.get("/api/v1/perfumes/7")

        assert response.status_code == 500
        assert response.json() == {"detail": "Error retrieving perfume metadata."}

    def test_the_id_must_be_a_number(self, client):
        assert client.get("/api/v1/perfumes/layton").status_code == 422
