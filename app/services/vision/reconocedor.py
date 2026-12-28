import httpx

from app.services.exceptions import (
    ImageUnreadableError,
    PerfumeNotFoundError,
    ServiceError,
    SessionNotFoundError,
)
from app.services.vision.protocol import Recognition, VisionProvider


class ReconocedorVisionProvider(VisionProvider):
    """Reconocedor propio (repo reconocedor-perfumes, `python api.py`)."""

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
        """Respuesta completa: perfume, confianza y primera pregunta."""
        response = await self._post("/reconocer", files={"file": ("photo.jpg", image_bytes)})
        if response.status_code in (413, 422):
            raise ImageUnreadableError("The recognizer could not read the image.")
        if response.status_code != 200:
            raise ServiceError(f"The recognizer answered {response.status_code}.")
        return response.json()

    async def answer(self, session: str, value: str) -> dict:
        response = await self._post(f"/conversaciones/{session}", json={"respuesta": value})
        if response.status_code in (404, 409):
            raise SessionNotFoundError("The session expired or has already finished.")
        if response.status_code != 200:
            raise ServiceError(f"The recognizer answered {response.status_code}.")
        return response.json()

    async def recognize(self, image_bytes: bytes) -> Recognition:
        """Sin preguntas: da el mejor candidato aunque haya duda, igual que los otros proveedores."""
        result = await self.start(image_bytes)
        if result["estado"] == "fallo":
            raise ImageUnreadableError("Could not identify the perfume from the image.")
        if result["perfume_id"] is None:
            # Buscar por nombre podría devolver otra versión del mismo perfume.
            raise PerfumeNotFoundError(f"'{result['fabricante']} {result['perfume']}' has no known row in the database.")
        return Recognition(result["fabricante"], result["perfume"], result["perfume_id"])

    async def identify(self, image_bytes: bytes) -> tuple[str, str]:
        brand, name, _ = await self.recognize(image_bytes)
        return brand, name
