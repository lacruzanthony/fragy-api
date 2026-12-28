# Contributing

## Testing

The tests use `pytest`. They need no `.env` file, credentials or running server.

### Setup

Use Python 3.11 or later. From the repository root:

```bash
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements-dev.txt
```

`requirements-dev.txt` installs the app, importer and test dependencies.
`requirements.txt` alone is not enough to run the tests.

### Running the tests

```bash
python -m pytest                      # all tests
python -m pytest tests/test_api.py    # one file
python -m pytest -k unreadable        # tests whose name matches
python -m pytest -rx                  # also list the known bugs (xfail)
```

Before every commit, run the tests and check that the code compiles:

```bash
python -m pytest
python -m compileall -q app importer.py
```

The project has no linter or type checker.

### What is covered

| File | Covers |
| --- | --- |
| `tests/test_api.py` | API routes and response shapes |
| `tests/test_recognition.py` | Recognition service |
| `tests/test_vision.py` | Gemini and OpenRouter vision providers |
| `tests/test_reconocedor.py` | Own recognizer: provider and `/recognize` routes |
| `tests/test_importer.py` | Page parsing in `importer.py` |

### Writing tests

- **Never call Supabase or the AI providers.** Replace them with fakes.
  `tests/fakes.py` has `FakeSupabase`, `FakeVision` and the `perfume_row()`
  helper. The vision provider tests replace the SDK clients with the stubs in
  `tests/test_vision.py`.
- Use the `client`, `db` and `vision` fixtures from `tests/conftest.py` to test
  the API or the recognition service against those fakes.
- `tests/conftest.py` sets fake credentials before the app is imported, so your
  real `.env` values are not used.

### Known bugs

A test marked `xfail` documents a known bug, so it is expected to fail. When you
fix the bug, remove the marker. `xfail_strict` is enabled in `pytest.ini`: a
marked test that starts passing fails the run.
