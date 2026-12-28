"""In-memory replacements for Supabase and the vision providers."""

from types import SimpleNamespace

from app.services.vision.protocol import VisionProvider


class FakeQuery:
    """Records a Supabase query builder chain and answers it from FakeSupabase."""

    def __init__(self, db, table):
        self._db = db
        self.table = table
        self.calls = []

    def _record(self, method, *args):
        self.calls.append((method, *args))
        return self

    def select(self, columns):
        return self._record("select", columns)

    def eq(self, column, value):
        return self._record("eq", column, value)

    def ilike(self, column, pattern):
        return self._record("ilike", column, pattern)

    def or_(self, filters):
        return self._record("or_", filters)

    def execute(self):
        if self._db.error is not None:
            raise self._db.error
        return SimpleNamespace(data=self._db.rows)


class FakeSupabase:
    """Returns `rows` for every query, or raises `error`."""

    def __init__(self):
        self.rows = []
        self.error = None
        self.queries = []

    def table(self, name):
        query = FakeQuery(self, name)
        self.queries.append(query)
        return query


class FakeVision(VisionProvider):
    """Vision provider that returns `result` or raises `error`."""

    def __init__(self):
        self.result = ("Parfums de Marly", "Layton")
        self.error = None
        self.images = []

    async def identify(self, image_bytes):
        self.images.append(image_bytes)
        if self.error is not None:
            raise self.error
        return self.result


def perfume_row(**overrides):
    """A row of the `perfumes` table, as the importer writes it."""
    row = {
        "id": 7,
        "name": "Layton",
        "brand": "Parfums de Marly",
        "image_url": "https://images.example.com/layton.jpg",
        "notes_top": "Apple, Bergamot",
        "notes_heart": "Lavender, Geranium",
        "notes_base": "Vanilla, Cardamom",
        "notes_flat": "",
        "source_url": "https://www.parfumo.com/Perfumes/Parfums_de_Marly/layton",
    }
    row.update(overrides)
    return row
