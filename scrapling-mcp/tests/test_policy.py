"""Tests de la politique d'accès (sans réseau)."""
import pytest

from finny_scrapling.policy import Policy, PolicyError, content_hash, normalize_url, validate_url

ALLOWED = frozenset({"nvidia.com", "apple.com"})


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


@pytest.mark.parametrize("url", [
    "https://nvidia.com/",
    "https://investor.nvidia.com/financial-info",
    "https://NVIDIANEWS.NVIDIA.COM/news#section",
    "https://apple.com:443/newsroom",
])
def test_allowed_urls(url):
    assert validate_url(url, ALLOWED).startswith("https://")


@pytest.mark.parametrize("url, reason", [
    ("http://nvidia.com/", "https"),
    ("https://evil.com/", "non autorisé"),
    ("https://nvidia.com.evil.io/", "non autorisé"),     # suffixe trompeur
    ("https://evilnvidia.com/", "non autorisé"),         # pas un sous-domaine
    ("https://127.0.0.1/", "IP"),
    ("https://[::1]/", "IP"),
    ("https://user:pass@nvidia.com/", "identifiants"),
    ("https://nvidia.com:8443/", "Port"),
    ("file:///etc/passwd", "https"),
    ("javascript:alert(1)", "https"),
    ("https://" + "a" * 2050 + ".com", "trop longue"),
])
def test_refused_urls(url, reason):
    with pytest.raises(PolicyError, match=reason):
        validate_url(url, ALLOWED)


def test_normalize_url_drops_fragment_and_default_port():
    assert normalize_url("HTTPS://Apple.com:443/news?x=1#top") == "https://apple.com/news?x=1"


def test_politeness_delay():
    clock = Clock()
    p = Policy(ALLOWED, min_interval=5, clock=clock)
    assert p.wait_time("nvidia.com") == 0
    p.mark_hit("nvidia.com")
    clock.t = 2
    assert p.wait_time("nvidia.com") == pytest.approx(3)
    clock.t = 6
    assert p.wait_time("nvidia.com") == 0


def test_cache_and_duplicates():
    clock = Clock()
    p = Policy(ALLOWED, cache_ttl=10, clock=clock)
    h = content_hash("Même   contenu\n")
    first = p.remember("https://nvidia.com/a", {"content_sha256": h})
    second = p.remember("https://nvidia.com/b", {"content_sha256": content_hash("Même contenu")})
    assert first["duplicate_of"] is None
    assert second["duplicate_of"] == "https://nvidia.com/a"
    assert p.cached("https://nvidia.com/a") is not None
    clock.t = 11
    assert p.cached("https://nvidia.com/a") is None


def test_robots_rules():
    p = Policy(ALLOWED)
    p.set_robots("nvidia.com", "User-agent: *\nDisallow: /private\n\nUser-agent: FinnyBot\nDisallow: /nofinny", 200)
    assert p.robots_allows("nvidia.com", "https://nvidia.com/news")
    assert not p.robots_allows("nvidia.com", "https://nvidia.com/nofinny/x")


def test_robots_missing_allows_but_server_error_blocks():
    p = Policy(ALLOWED)
    p.set_robots("apple.com", None, 404)      # pas de robots.txt : lecture permise
    assert p.robots_allows("apple.com", "https://apple.com/x")
    p.set_robots("nvidia.com", None, 503)     # robots.txt illisible : abstention
    assert not p.robots_allows("nvidia.com", "https://nvidia.com/x")
    assert not p.robots_allows("unknown.com", "https://unknown.com/")  # jamais vérifié : refus
