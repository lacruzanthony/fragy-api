from abc import ABC, abstractmethod
from typing import NamedTuple


class Recognition(NamedTuple):
    brand: str
    name: str
    # Id in the `perfumes` table, if the provider knows it; otherwise the row is searched by name.
    perfume_id: int | None = None


class VisionProvider(ABC):
    @abstractmethod
    async def identify(self, image_bytes: bytes) -> tuple[str, str]:
        ...

    async def recognize(self, image_bytes: bytes) -> Recognition:
        return Recognition(*await self.identify(image_bytes))
