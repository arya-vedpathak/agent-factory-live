"""Web scraper module: extraction works offline and private addresses are refused."""
from core import scraper

HTML = """<html lang="en"><head><title>Acme Store</title><meta name="description" content="Best tools">
<script type="application/ld+json">{"@type":"Product","name":"Hammer","offers":{"price":"499"}}</script></head>
<body><h1>Welcome</h1><a href="/about">About</a><a href="https://other.com/x">Other</a><img src="/logo.png" alt="Logo">
<p>Mail sales@acme.com or call +91 98765 43210</p>
<table><tr><th>Item</th><th>Price</th></tr><tr><td>Hammer</td><td>499</td></tr><tr><td>Saw</td><td>899</td></tr></table>
<span class="price">499</span><span class="price">899</span></body></html>"""


def test_extract_offline():
    d = scraper.extract(HTML, "https://acme.com/", [{"name": "prices", "selector": ".price"}])
    assert d["title"] == "Acme Store" and d["description"] == "Best tools" and d["language"] == "en"
    assert d["headings"][0] == {"level": "h1", "text": "Welcome"}
    assert {"text": "About", "url": "https://acme.com/about", "internal": True} in d["links"]
    assert d["tables"][0]["headers"] == ["Item", "Price"] and d["tables"][0]["rows"][1] == ["Saw", "899"]
    assert d["emails"] == ["sales@acme.com"] and d["phones"]
    assert d["structured_data"][0]["name"] == "Hammer"
    assert d["fields"]["prices"] == ["499", "899"]


def test_private_addresses_refused(client):
    r = client.post("/api/scraper/run", json={"url": "http://127.0.0.1:9/"})
    assert r.status_code == 400 and "private" in r.json()["detail"]
    assert client.get("/api/scraper/jobs").json()["items"] == []
