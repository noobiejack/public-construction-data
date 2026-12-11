from scraper.connectors.socrata import SocrataConnector


class FakeResponse:
    def __init__(self, rows):
        self._rows = rows

    def json(self):
        return self._rows


class FakeClient:
    """Serves two pages of rows, then an empty page."""

    def __init__(self):
        self.pages = [[{"id": 1}, {"id": 2}], [{"id": 3}], []]
        self.calls = []

    def get(self, url, params=None):
        self.calls.append((url, dict(params or {})))
        return FakeResponse(self.pages.pop(0))


def test_socrata_paginates_and_respects_max_rows():
    client = FakeClient()
    config = {"domain": "example.gov", "dataset_id": "abcd-1234", "page_size": 2, "max_rows": 10}
    rows = list(SocrataConnector(config, client).fetch())
    assert [r["id"] for r in rows] == [1, 2, 3]
    assert client.calls[0][1]["$offset"] == 0
    assert client.calls[1][1]["$offset"] == 2


def test_socrata_stops_at_max_rows():
    client = FakeClient()
    config = {"domain": "example.gov", "dataset_id": "abcd-1234", "page_size": 2, "max_rows": 2}
    rows = list(SocrataConnector(config, client).fetch())
    assert len(rows) == 2


def test_normalize_adds_provenance():
    connector = SocrataConnector({"source_url": "https://example.gov/x", "license": "PD"}, FakeClient())
    record = connector.normalize({"id": 1})
    assert record["source"] == "socrata"
    assert record["source_url"] == "https://example.gov/x"
    assert record["license"] == "PD"
    assert record["data"] == {"id": 1}
    assert "retrieved_at" in record
