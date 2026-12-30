"""GOOCLAIM DEVIATION: `CREATE EXTENSION vector` is said only when the extension is not there.

🔴 On Azure's Postgres it was put in by the administrator, and every request to memory still answered 502
(the test environment, 2026-12-30): Azure refuses the statement itself to everybody else, IF NOT EXISTS or not.
"""

from unittest.mock import MagicMock, patch

import pytest

from mem0.vector_stores.pgvector import PGVector


def _said(there: bool) -> list[str]:
    """What is sent to a database where the extension is there, or is not, when the first request makes the table."""
    cursor = MagicMock()
    cursor.fetchall.return_value = []
    cursor.fetchone.return_value = (1,) if there else None
    with patch("mem0.vector_stores.pgvector.ConnectionPool"), patch.object(PGVector, "_get_cursor") as given:
        given.return_value.__enter__.return_value = cursor
        PGVector(
            dbname="d", collection_name="c", embedding_model_dims=3, user="u", password="p", host="h", port=5432,
            diskann=False, hnsw=True,
        )._ensure_collection()  # fmt: skip
    return [str(call.args[0]) for call in cursor.execute.call_args_list]


@pytest.mark.parametrize("there", [True, False])
def test_the_extension_is_made_only_when_it_is_not_there(there: bool) -> None:
    said = _said(there)
    assert any(s.startswith("CREATE EXTENSION") for s in said) is not there
    asked = next(n for n, s in enumerate(said) if "pg_extension" in s)
    table = next(n for n, s in enumerate(said) if "CREATE TABLE" in s)
    assert asked < table, "asked first, and the table is made either way"
