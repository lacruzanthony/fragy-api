"""Own recognizer: provider and /recognize routes, with its HTTP API replaced."""

import json

import httpx
import pytest

from app.services import recognition
from app.services.vision.reconocedor import ReconocedorVisionProvider

from .fakes import perfume_row

PHOTO = b"\xff\xd8\xff\xe0 fake jpeg bytes"
SESSION = "57e770b7e48743a0bbc1bcf87f2e5a03"
SURE = {
    "fabricante": "Chanel",
    "perfume": "Bleu de Chanel Parfum",
    "seguro": True,
    "estado": "seguro",
    "perfume_id": 204,
    "conversacion": SESSION,
}


@pytest.fixture
def recognizer(client, monkeypatch):
    """Answers every request with `status` and `body`, or raises `error`."""

    class Recognizer:
        status, body, error, requests = 200, SURE, None, []

        def handle(self, request):
            self.requests.append(request)
            if self.error:
                raise self.error
            return httpx.Response(self.status, json=self.body)

    fake = Recognizer()
    fake.requests = []
    provider = ReconocedorVisionProvider("http://recognizer.test/", httpx.MockTransport(fake.handle))
    monkeypatch.setattr(recognition, "_vision", provider)
    return fake


def send(client, route):
    return client.post(f"/api/v1/perfumes/{route}", files={"file": ("bottle.jpg", PHOTO, "image/jpeg")})


def test_identify_looks_up_the_row_by_id(client, db, recognizer):
    # The stored name lacks the brand, so a search by name would miss it.
    db.rows = [perfume_row(id=204, name="Bleu de  Parfum ", brand="Chanel")]

    response = send(client, "identify")

    assert response.json() == {"id": 204, "perfume": {"name": "Bleu de  Parfum", "brand": "Chanel"}}
    assert db.queries[0].calls == [("select", "id, name, brand"), ("eq", "id", 204)]
    assert str(recognizer.requests[0].url) == "http://recognizer.test/reconocer"
    assert PHOTO in recognizer.requests[0].content


@pytest.mark.parametrize(
    ("changes", "status"),
    [({"estado": "fallo"}, 422), ({"perfume_id": None}, 404), ({"estado": "duda"}, 200)],
)
def test_identify_without_a_clear_answer(client, db, recognizer, changes, status):
    db.rows = [perfume_row()]
    recognizer.body = {**SURE, **changes}

    assert send(client, "identify").status_code == status


@pytest.mark.parametrize("route", ["identify", "recognize"])
def test_recognizer_failures(client, recognizer, route):
    recognizer.status = 422
    assert send(client, route).status_code == 422

    recognizer.status = 500
    assert send(client, route).status_code == 500

    recognizer.error = httpx.ConnectError("not running")
    assert send(client, route).status_code == 500


def test_recognize_returns_the_full_answer(client, recognizer):
    assert send(client, "recognize").json() == SURE


def test_answers_reach_the_recognizer(client, recognizer):
    recognizer.body = {"terminada": False}

    response = client.post(f"/api/v1/perfumes/recognize/{SESSION}", json={"answer": "Black"})

    assert response.json() == {"terminada": False}
    assert recognizer.requests[0].url.path == f"/conversaciones/{SESSION}"
    assert json.loads(recognizer.requests[0].content) == {"respuesta": "Black"}


def test_an_expired_session_is_a_404(client, recognizer):
    recognizer.status = 404

    assert client.post(f"/api/v1/perfumes/recognize/{SESSION}", json={"answer": "x"}).status_code == 404


def test_other_providers_do_not_support_questions(client):
    assert send(client, "recognize").status_code == 501
