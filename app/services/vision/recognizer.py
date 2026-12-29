import httpx

from app.services.exceptions import (
    ImageUnreadableError,
    PerfumeNotFoundError,
    ServiceError,
    SessionNotFoundError,
)
from app.services.vision.protocol import Recognition, VisionProvider


class RecognizerVisionProvider(VisionProvider):
    """Our own recognizer (reconocedor-perfumes repo, `python api.py`)."""

    def __init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None):
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    async def _post(self, path: str, **kwargs) -> httpx.Response:
        try:
            async with httpx.AsyncClient(timeout=120, transport=self._transport) as client:
                return await client.post(self._base_url + path, **kwargs)
        except httpx.HTTPError as e:
            raise ServiceError(f"Could not reach the recognizer: {e!r}")

    async def start(self, image_bytes: bytes) -> dict:
        """Full answer: perfume, confidence and first question."""
        response = await self._post("/recognize", files={"file": ("photo.jpg", image_bytes)})
        if response.status_code in (413, 422):
            raise ImageUnreadableError("The recognizer could not read the image.")
        if response.status_code != 200:
            raise ServiceError(f"The recognizer answered {response.status_code}.")
        return response.json()

    async def answer(self, session: str, value: str) -> dict:
        response = await self._post(f"/sessions/{session}", json={"answer": value})
        if response.status_code in (404, 409):
            raise SessionNotFoundError("The session expired or has already finished.")
        if response.status_code != 200:
            raise ServiceError(f"The recognizer answered {response.status_code}.")
        return response.json()

    async def recognize(self, image_bytes: bytes) -> Recognition:
        """No questions: returns the best candidate even when unsure, like the other providers."""
        result = await self.start(image_bytes)
        if result["status"] == "failed":
            raise ImageUnreadableError("Could not identify the perfume from the image.")
        if result["perfume_id"] is None:
            # Searching by name could return another version of the same perfume.
            raise PerfumeNotFoundError(f"'{result['brand']} {result['name']}' has no known row in the database.")
        return Recognition(result["brand"], result["name"], result["perfume_id"])

    async def identify(self, image_bytes: bytes) -> tuple[str, str]:
        brand, name, _ = await self.recognize(image_bytes)
        return brand, name
