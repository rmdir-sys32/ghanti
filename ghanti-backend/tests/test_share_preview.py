import re
import struct
import pytest
from fastapi.testclient import TestClient
import app
import config


@pytest.mark.parametrize("path", ["/", "/demo", "/ui/", "/ui/index.html", "/ui/landing.html",
                                  "/ui/login.html", "/ui/dashboard.html", "/ui/demo.html"])
def test_share_preview(monkeypatch, path):
    origin = "https://review.example.org"
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", origin)
    client = TestClient(app.app, base_url=origin)
    response = client.get(path, headers={"User-Agent": "Twitterbot/1.0"})
    assert response.status_code == 200
    head = response.text.split("</head>")[0]
    tags = dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]+)"', head))
    assert tags["og:url"] == origin + path
    assert tags["og:title"] and tags["og:description"]
    assert tags["twitter:card"] == "summary_large_image"
    assert tags["og:image"] == tags["twitter:image"] == origin + "/ui/og.png"
    image = client.get(tags["og:image"])
    assert image.status_code == 200 and image.headers["content-type"] == "image/png"
    assert struct.unpack(">II", image.content[16:24]) == (1200, 630)
