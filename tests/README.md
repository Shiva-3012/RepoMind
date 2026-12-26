# Tests

The current pytest suite is organized around backend and GitHub integration behavior:

- `test_core_and_api.py` covers core settings and API behavior.
- `test_github.py` covers GitHub client and service behavior.
- `conftest.py` provides shared fixtures.

Run the suite from the project root with:

```powershell
python -m pytest tests -q
```
