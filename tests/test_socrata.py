import json

from scraper.connectors.socrata import SocrataConnector


class FakeResponse:
    def __init__(self, rows):
        self._rows = rows
        self.content = json.dumps(rows, indent=1).encode("utf-8")  # exact bytes, as received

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


def test_socrata_paginates_and_respects_max_rows(tmp_path):
    client = FakeClient()
    config = {"id": "src", "domain": "example.gov", "dataset_id": "abcd-1234", "page_size": 2, "max_rows": 10,
              "_out_dir": str(tmp_path)}
    rows = list(SocrataConnector(config, client).fetch())
    assert [r["id"] for r in rows] == [1, 2, 3]
    assert client.calls[0][1]["$offset"] == 0
    assert client.calls[1][1]["$offset"] == 2


def test_socrata_stops_at_max_rows(tmp_path):
    client = FakeClient()
    config = {"id": "src", "domain": "example.gov", "dataset_id": "abcd-1234", "page_size": 2, "max_rows": 2,
              "_out_dir": str(tmp_path)}
    rows = list(SocrataConnector(config, client).fetch())
    assert len(rows) == 2


def test_raw_pages_saved_byte_for_byte(tmp_path):
    client = FakeClient()
    config = {"id": "src", "domain": "example.gov", "dataset_id": "abcd-1234", "page_size": 2,
              "max_rows": 10, "_out_dir": str(tmp_path), "_run_stamp": "20260101T000000Z"}
    # Three responses are received: two data pages and the final empty page. All three are kept as-is.
    expected = [json.dumps(p, indent=1).encode("utf-8") for p in ([{"id": 1}, {"id": 2}], [{"id": 3}], [])]
    list(SocrataConnector(config, client).fetch())
    folder = tmp_path / "raw" / "src"
    saved = sorted(folder.iterdir())
    assert [p.name for p in saved] == [
        "20260101T000000Z_offset00000000.json",
        "20260101T000000Z_offset00000002.json",
        "20260101T000000Z_offset00000003.json",
    ]
    assert [p.read_bytes() for p in saved] == expected


def test_normalize_adds_provenance():
    connector = SocrataConnector({"source_url": "https://example.gov/x", "license": "PD"}, FakeClient())
    record = connector.normalize({"id": 1})
    assert record["source"] == "socrata"
    assert record["source_url"] == "https://example.gov/x"
    assert record["license"] == "PD"
    assert record["data"] == {"id": 1}
    assert "retrieved_at" in record
