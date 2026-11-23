import pytest

from app import validation
from app.validation import InvalidAlias, InvalidDestination


OWN_HOSTS = frozenset({"links.test"})


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://example.com/path?query=1#fragment",
        "https://sub.domain.example.co.uk/a/b",
        "https://example.com:8443/x",
    ],
)
def test_validate_destination_accepts_public_http_urls(url):
    assert validation.validate_destination(url, own_hosts=OWN_HOSTS) == url


@pytest.mark.parametrize(
    "url, reason",
    [
        ("", "empty"),
        ("   ", "empty"),
        ("ftp://example.com", "scheme"),
        ("file:///etc/passwd", "scheme"),
        ("javascript:alert(1)", "scheme"),
        ("https://", "host"),
        ("https://user:pass@example.com", "credentials"),
        ("http://127.0.0.1/x", "loopback"),
        ("http://127.0.0.2/x", "loopback"),
        ("http://localhost/x", "loopback"),
        ("http://10.1.2.3/x", "private"),
        ("http://172.16.5.5/x", "private"),
        ("http://192.168.0.1/x", "private"),
        ("http://169.254.169.254/x", "link local"),
        ("http://[::1]/x", "loopback"),
        ("https://links.test/x", "self loop"),
    ],
)
def test_validate_destination_rejects_blocked_urls(url, reason):
    with pytest.raises(InvalidDestination):
        validation.validate_destination(url, own_hosts=OWN_HOSTS)


def test_validate_destination_rejects_overlong_url():
    long_url = "https://example.com/" + "a" * 2100

    with pytest.raises(InvalidDestination):
        validation.validate_destination(long_url, own_hosts=OWN_HOSTS)


def test_validate_destination_allows_own_host_when_not_configured():
    assert validation.validate_destination("https://links.test/x") == "https://links.test/x"


@pytest.mark.parametrize(
    "alias, expected",
    [
        ("abc", "abc"),
        ("ABC", "abc"),
        ("  My-Link  ", "my-link"),
        ("a-b-c", "a-b-c"),
        ("123", "123"),
    ],
)
def test_normalize_alias_accepts_valid_aliases(alias, expected):
    assert validation.normalize_alias(alias) == expected


@pytest.mark.parametrize(
    "alias",
    ["", "   ", "ab", "a" * 13, "with space", "with_underscore", "ünicode", "api", "health", "u"],
)
def test_normalize_alias_rejects_invalid_aliases(alias):
    with pytest.raises(InvalidAlias):
        validation.normalize_alias(alias)


def test_own_hosts_from_base_url():
    assert validation.own_hosts_from_base_url("https://links.test") == frozenset({"links.test"})
    assert validation.own_hosts_from_base_url("https://www.links.test") == frozenset(
        {"www.links.test", "links.test"}
    )
    assert validation.own_hosts_from_base_url(None) == frozenset()
    assert validation.own_hosts_from_base_url("not a url") == frozenset()
