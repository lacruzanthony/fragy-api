"""scan_perfume: vision result -> Supabase lookup."""

import asyncio

import pytest

from app.services.exceptions import (
    ImageUnreadableError,
    PerfumeNotFoundError,
    ServiceError,
)
from app.services.recognition import scan_perfume

def scan(image=b"photo"):
    return asyncio.run(scan_perfume(image))


def test_looks_up_the_identified_perfume(db, vision):
    vision.result = ("Parfums de Marly", "Layton")
    db.rows = [{"id": 7, "name": "Layton", "brand": "Parfums de Marly"}]

    perfume = scan()

    assert perfume == {"id": 7, "name": "Layton", "brand": "Parfums de Marly"}
    (query,) = db.queries
    assert query.table == "perfumes"
    assert query.calls == [
        ("select", "id, name, brand"),
        ("ilike", "name", "%Layton%"),
        ("or_", "brand.ilike.%Parfums de Marly%,name.ilike.%Parfums de Marly%"),
    ]


def test_returns_the_first_match_with_trimmed_name_and_brand(db, vision):
    db.rows = [
        {"id": 1, "name": "  Layton ", "brand": " Parfums de Marly  "},
        {"id": 2, "name": "Layton Exclusif", "brand": "Parfums de Marly"},
    ]

    assert scan() == {"id": 1, "name": "Layton", "brand": "Parfums de Marly"}


def test_no_match_is_perfume_not_found(db, vision):
    db.rows = []

    with pytest.raises(PerfumeNotFoundError):
        scan()


def test_vision_recognition_errors_pass_through(db, vision):
    vision.error = ImageUnreadableError("blurry")

    with pytest.raises(ImageUnreadableError):
        scan()
    assert db.queries == []


def test_other_vision_errors_become_service_errors(db, vision):
    vision.error = TimeoutError("AI timeout")

    with pytest.raises(ServiceError):
        scan()


def test_database_errors_become_service_errors(db, vision):
    db.error = ConnectionError("Supabase down")

    with pytest.raises(ServiceError):
        scan()
