import httpx
import pytest
import respx

from agents.net import FetchError, fetch_json, is_public_ip, safe_fetch

PUBLIC = "93.184.216.34"


def resolver(mapping):
    def resolve(host: str) -> list[str]:
        return mapping.get(host, [PUBLIC])

    return resolve


@pytest.mark.parametrize(
    "ip,public",
    [
        ("8.8.8.8", True),
        ("93.184.216.34", True),
        ("127.0.0.1", False),
        ("10.1.2.3", False),
        ("172.16.0.1", False),
        ("192.168.1.1", False),
        ("169.254.169.254", False),
        ("100.64.0.1", False),
        ("0.0.0.0", False),
        ("::1", False),
        ("fd00::1", False),
        ("fe80::1", False),
        ("::ffff:10.0.0.1", False),
        ("224.0.0.1", False),
    ],
)
def test_is_public_ip(ip, public):
    assert is_public_ip(ip) is public


@pytest.mark.parametrize(
    "url,code",
    [
        ("file:///etc/passwd", "scheme"),
        ("ftp://example.com/x", "scheme"),
        ("http://user:pw@example.com/", "host"),
        ("http://example.com:8080/", "host"),
        ("http:///nohost", "host"),
    ],
)
def test_rejects_bad_urls(url, code):
    with pytest.raises(FetchError) as err:
        safe_fetch(url, resolver=resolver({}))
    assert err.value.code == code


@pytest.mark.parametrize(
    "host,ips",
    [
        ("localhost", ["127.0.0.1"]),
        ("internal.example", ["10.0.0.5"]),
        ("metadata.example", ["169.254.169.254"]),
        ("v6.example", ["::1"]),
        ("mixed.example", [PUBLIC, "10.0.0.1"]),
    ],
)
def test_blocks_private_resolution(host, ips):
    with pytest.raises(FetchError) as err:
        safe_fetch(f"https://{host}/x", resolver=resolver({host: ips}))
    assert err.value.code == "blocked_ip"


def test_blocks_ip_literal_private():
    with pytest.raises(FetchError) as err:
        safe_fetch("http://169.254.169.254/latest/meta-data", resolver=resolver({}))
    assert err.value.code == "blocked_ip"


@respx.mock
def test_fetches_public_json_with_host_header():
    route = respx.get(f"https://{PUBLIC}/v1/jobs").mock(
        return_value=httpx.Response(200, json={"jobs": []})
    )
    assert fetch_json("https://boards.example.com/v1/jobs", resolver=resolver({})) == {"jobs": []}
    request = route.calls.last.request
    assert request.headers["host"] == "boards.example.com"
    assert "JobOrbitBot" in request.headers["user-agent"]


@respx.mock
def test_redirect_to_private_is_blocked():
    respx.get(f"https://{PUBLIC}/start").mock(
        return_value=httpx.Response(302, headers={"location": "http://evil.example/next"})
    )
    with pytest.raises(FetchError) as err:
        safe_fetch("https://good.example/start", resolver=resolver({"evil.example": ["10.0.0.1"]}))
    assert err.value.code == "blocked_ip"


@respx.mock
def test_follows_safe_redirect():
    respx.get(f"https://{PUBLIC}/a").mock(
        return_value=httpx.Response(301, headers={"location": "/b"})
    )
    respx.get(f"https://{PUBLIC}/b").mock(return_value=httpx.Response(200, text="ok"))
    result = safe_fetch("https://good.example/a", resolver=resolver({}))
    assert result.status == 200 and result.body == b"ok"
    assert result.url == "https://good.example/b"


@respx.mock
def test_too_many_redirects():
    respx.get(f"https://{PUBLIC}/loop").mock(
        return_value=httpx.Response(302, headers={"location": "/loop"})
    )
    with pytest.raises(FetchError) as err:
        safe_fetch("https://good.example/loop", resolver=resolver({}), max_redirects=3)
    assert err.value.code == "too_many_redirects"


@respx.mock
def test_body_size_capped():
    respx.get(f"https://{PUBLIC}/big").mock(return_value=httpx.Response(200, content=b"x" * 5000))
    with pytest.raises(FetchError) as err:
        safe_fetch("https://good.example/big", resolver=resolver({}), max_bytes=1000)
    assert err.value.code == "too_large"


@respx.mock
def test_bad_json():
    respx.get(f"https://{PUBLIC}/html").mock(return_value=httpx.Response(200, text="<html>"))
    with pytest.raises(FetchError) as err:
        fetch_json("https://good.example/html", resolver=resolver({}))
    assert err.value.code == "bad_json"


@respx.mock
def test_http_error_status_raises_for_json():
    respx.get(f"https://{PUBLIC}/err").mock(return_value=httpx.Response(500, text="boom"))
    with pytest.raises(FetchError) as err:
        fetch_json("https://good.example/err", resolver=resolver({}))
    assert err.value.code == "http_500"


@respx.mock
def test_timeout_maps_to_fetch_error():
    respx.get(f"https://{PUBLIC}/slow").mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(FetchError) as err:
        safe_fetch("https://good.example/slow", resolver=resolver({}))
    assert err.value.code == "timeout"


class FakeClock:
    def __init__(self):
        self.now = 100.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(round(seconds, 3))
        self.now += seconds


def test_paced_fetch_spaces_requests_to_the_same_host():
    from agents.net import PacedFetch

    t = FakeClock()
    calls = []
    paced = PacedFetch(
        lambda url, **kw: calls.append((url, kw)) or url,
        min_interval_s=1.0,
        clock=t.clock,
        sleep=t.sleep,
    )
    paced("https://jobs.lever.co/a/1", accept="text/html")
    t.now += 0.25
    paced("https://jobs.lever.co/b/2")
    paced("https://boards.greenhouse.io/c/3")
    t.now += 5
    paced("https://jobs.lever.co/a/4")
    assert t.slept == [0.75]
    assert [u for u, _ in calls] == [
        "https://jobs.lever.co/a/1",
        "https://jobs.lever.co/b/2",
        "https://boards.greenhouse.io/c/3",
        "https://jobs.lever.co/a/4",
    ]
    assert calls[0][1] == {"accept": "text/html"}


def test_worker_fetchers_are_paced():
    from agents.net import PacedFetch
    from workers import runtime

    assert isinstance(runtime.fetch, PacedFetch) and isinstance(runtime.verify_fetch, PacedFetch)


@pytest.mark.parametrize(
    "url",
    ["https://careers..acme.com/jobs/1", f"https://{'a' * 64}.example.com/x"],
)
def test_unencodable_host_is_a_fetch_error(url):
    with pytest.raises(FetchError) as err:
        safe_fetch(url)
    assert err.value.code == "host"


@respx.mock
def test_malformed_redirect_is_a_fetch_error():
    respx.get(f"https://{PUBLIC}/a").mock(
        return_value=httpx.Response(302, headers={"location": "http://[bad/"})
    )
    with pytest.raises(FetchError) as err:
        safe_fetch("https://good.example/a", resolver=resolver({}))
    assert err.value.code == "host"


@respx.mock
def test_control_characters_are_a_fetch_error():
    with pytest.raises(FetchError) as err:
        safe_fetch("https://good.example/a\x00b", resolver=resolver({}))
    assert err.value.code == "host"


def test_safe_external_url_rejects_unencodable_hosts():
    from app.services.job_search import safe_external_url

    assert safe_external_url("https://careers..acme.com/jobs/1") is None
    assert safe_external_url("https://jobs.lever.co/acme/1") == "https://jobs.lever.co/acme/1"
