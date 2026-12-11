import os

from scraper.connectors.ocds import OCDSConnector, _next_cursor
from scraper.connectors.sam_gov import SamGovConnector


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class FakeClient:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    def get(self, url, params=None):
        self.calls.append((url, dict(params or {})))
        return FakeResponse(self.pages.pop(0)) if self.pages else None


def test_ocds_reads_releases_from_first_page_without_cursor():
    client = FakeClient([{"releases": [{"ocid": "a"}, {"ocid": "b"}]}])
    cfg = {"base_url": "https://example.gov/api", "max_rows": 10, "days_back": 1}
    rows = list(OCDSConnector(cfg, client).fetch())
    assert [r["ocid"] for r in rows] == ["a", "b"]
    assert "updatedFrom" in client.calls[0][1]


def test_ocds_follows_next_link_cursor():
    client = FakeClient([
        {"releases": [{"ocid": "a"}], "links": {"next": "https://example.gov/api?cursor=XYZ&limit=100"}},
        {"releases": [{"ocid": "b"}]},
    ])
    cfg = {"base_url": "https://example.gov/api", "max_rows": 10, "days_back": 1}
    rows = list(OCDSConnector(cfg, client).fetch())
    assert [r["ocid"] for r in rows] == ["a", "b"]
    assert client.calls[1][1]["cursor"] == "XYZ"


def test_next_cursor_variants():
    assert _next_cursor({"nextCursor": "abc"}) == "abc"
    assert _next_cursor({"links": {"next": "x?cursor=Q%3D&limit=1"}}) == "Q%3D"
    assert _next_cursor({}) is None


def test_sam_skips_without_key(monkeypatch, capsys):
    monkeypatch.delenv("SAM_API_KEY", raising=False)
    client = FakeClient([])
    rows = list(SamGovConnector({"max_rows": 5}, client).fetch())
    assert rows == []
    assert client.calls == []


def test_sam_pages_until_total(monkeypatch):
    monkeypatch.setenv("SAM_API_KEY", "test-key")
    client = FakeClient([
        {"opportunitiesData": [{"noticeId": "1"}, {"noticeId": "2"}], "totalRecords": 3},
        {"opportunitiesData": [{"noticeId": "3"}], "totalRecords": 3},
    ])
    cfg = {"max_rows": 10, "page_size": 2, "days_back": 7}
    rows = list(SamGovConnector(cfg, client).fetch())
    assert [r["noticeId"] for r in rows] == ["1", "2", "3"]
    assert client.calls[0][1]["offset"] == 0
    assert client.calls[1][1]["offset"] == 1
    assert "/" in client.calls[0][1]["postedFrom"]  # MM/dd/yyyy
