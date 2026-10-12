from collectors.greenhouse import GreenhouseCollector
from collectors.lever import LeverCollector


class FakeHttp:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def get_json(self, url, params=None):
        self.calls.append((url, params))
        return self.payload


class FakeLogger:
    def info(self, *args):
        pass


def test_greenhouse_collector_uses_board_token():
    http = FakeHttp({"jobs": [{"id": 1}]})
    result = GreenhouseCollector(http, FakeLogger()).collect({"name": "Example", "board_token": "example"})
    assert result["jobs"][0]["id"] == 1
    assert http.calls[0][0].endswith("/example/jobs")
    assert http.calls[0][1] == {"content": "true"}


def test_lever_collector_uses_site_slug():
    http = FakeHttp([{"id": "abc"}])
    result = LeverCollector(http, FakeLogger()).collect({"name": "Example", "site": "example"})
    assert result[0]["id"] == "abc"
    assert http.calls[0][0].endswith("/example")

def test_muse_collector_queries_page():
    from collectors.muse import MuseCollector
    http = FakeHttp({'results': [{'id': 101, 'name': 'Software Engineer'}]})
    result = MuseCollector(http, FakeLogger()).collect({'page': 2})
    assert result['results'][0]['id'] == 101
    assert http.calls[0][0].endswith('/jobs')
    assert http.calls[0][1] == {'page': 2}
