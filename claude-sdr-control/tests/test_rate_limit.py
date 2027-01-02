"""The limit on requests, and what it leaves alone."""

from fastapi.testclient import TestClient

import sdr_web_server as server


def test_time_lapse_is_not_limited():
    server.rate_limit_storage.clear()
    client = TestClient(server.app)
    try:
        pictures = {client.put(f'/api/adsb/videos/none/{i}', content=b'').status_code for i in range(server.RATE_LIMIT_REQUESTS + 5)}
        assert 429 not in pictures
        others = [client.get('/api/adsb/videos/none').status_code for _ in range(server.RATE_LIMIT_REQUESTS + 1)]
        assert others[0] != 429 and others[-1] == 429
    finally:
        server.rate_limit_storage.clear()
