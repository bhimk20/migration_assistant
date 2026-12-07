import pytest

from app.dependency.ingest.normalize import (
    HostName,
    normalize_hostname,
    normalize_ip,
    normalize_serial,
    normalize_status,
    parse_size_gb,
    to_gb,
)


def _assert_float_or_none(actual: float | None, expected: float | None) -> None:
    if expected is None:
        assert actual is None
    else:
        assert actual == pytest.approx(expected)


# --- normalize_hostname -----------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  SRV-APP01  ", HostName(short="srv-app01", fqdn=None)),
        ("db-1", HostName(short="db-1", fqdn=None)),
        ("web01.corp.example.com", HostName(short="web01", fqdn="web01.corp.example.com")),
        ("WEB01.Corp.Example.COM", HostName(short="web01", fqdn="web01.corp.example.com")),
        ("  host.example.com \t", HostName(short="host", fqdn="host.example.com")),
        ("host.example.com.", HostName(short="host", fqdn="host.example.com")),
        ("a.b", HostName(short="a", fqdn="a.b")),
    ],
)
def test_hostname_names(raw: str, expected: HostName) -> None:
    assert normalize_hostname(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [None, "", "   ", "\t\n", ".", "..."],
)
def test_hostname_empty_inputs(raw: str | None) -> None:
    assert normalize_hostname(raw) == HostName(short="")


@pytest.mark.parametrize(
    "raw",
    [
        "10.0.0.5",
        " 192.168.1.10 ",
        "2001:db8::1",
        "2001:DB8:0:0:0:0:0:1",
        "[::1]",
        "fe80::1%eth0",
    ],
)
def test_hostname_ip_literals_are_not_hostnames(raw: str) -> None:
    assert normalize_hostname(raw) == HostName(short="")


def test_hostname_is_frozen() -> None:
    result = normalize_hostname("web01.example.com")
    with pytest.raises(AttributeError):
        result.short = "other"  # type: ignore[misc]


# --- normalize_ip -----------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("10.0.0.1", "10.0.0.1"),
        ("  192.168.1.5  ", "192.168.1.5"),
        ("10.0.0.1, 10.0.0.2", "10.0.0.1"),
        ("10.0.0.1;10.0.0.2", "10.0.0.1"),
        ("10.0.0.1 ; 10.0.0.2, 10.0.0.3", "10.0.0.1"),
        ("; 10.0.0.9", "10.0.0.9"),
        ("2001:DB8:0:0:0:0:0:1", "2001:db8::1"),
        ("fe80::0001", "fe80::1"),
        ("::FFFF:10.0.0.1", "::ffff:10.0.0.1"),
        ("0.0.0.0", "0.0.0.0"),
    ],
)
def test_ip_valid(raw: str, expected: str) -> None:
    assert normalize_ip(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "   ",
        ",;",
        "not-an-ip",
        "999.1.1.1",
        "10.0.0",
        "10.0.0.1/24",
        "abc, 10.0.0.1",  # first token invalid: do not fall through to the second
        "10.0.0.1:443",
        "gggg::1",
    ],
)
def test_ip_invalid_returns_none(raw: str | None) -> None:
    assert normalize_ip(raw) is None


# --- normalize_status -------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "operational",
        "Operational",
        "installed",
        "INSTALLED",
        "in use",
        "In Use",
        "in_use",
        "active",
        "Active",
        "powered on",
        "Powered On",
        "poweredon",
        "PoweredOn",
        "online",
        "ONLINE",
        "1",
        " 1 ",
    ],
)
def test_status_operational(raw: str) -> None:
    assert normalize_status(raw) == "operational"


@pytest.mark.parametrize(
    "raw",
    ["retired", "Retired", "RETIRED", "7", " 7 ", "absent", "Absent", "disposed", "Disposed"],
)
def test_status_retired(raw: str) -> None:
    assert normalize_status(raw) == "retired"


@pytest.mark.parametrize(
    "raw",
    ["decommissioned", "Decommissioned", "DECOMMISSIONED", "decom", "Decom", "DECOM"],
)
def test_status_decommissioned(raw: str) -> None:
    assert normalize_status(raw) == "decommissioned"


@pytest.mark.parametrize(
    "raw",
    [None, "", "   ", "foo", "maybe", "2", "8", "0", "9", "poweredoff", "suspended"],
)
def test_status_unknown_never_operational(raw: str | None) -> None:
    result = normalize_status(raw)
    assert result == "unknown"
    assert result != "operational"


# --- normalize_serial -------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "VMware-42 1a 2b 3c 4d 5e 6f 70-81 92 a3 b4 c5 d6 e7 f8",
            "421a2b3c4d5e6f708192a3b4c5d6e7f8",
        ),
        (
            "vmware-42 1a 2b 3c 4d 5e 6f 70 81 92 a3 b4 c5 d6 e7 f8",
            "421a2b3c4d5e6f708192a3b4c5d6e7f8",
        ),
        ("3F2504E0-4F89-11D3-9A0C-0305E82C3301", "3f2504e04f8911d39a0c0305e82c3301"),
        ("3f2504e04f8911d39a0c0305e82c3301", "3f2504e04f8911d39a0c0305e82c3301"),
        ("  3F2504E04F8911D39A0C0305E82C3301  ", "3f2504e04f8911d39a0c0305e82c3301"),
        ("  3f2504e0-4f89-11d3-9a0c-0305e82c3301\n", "3f2504e04f8911d39a0c0305e82c3301"),
    ],
)
def test_serial_normalizes_to_hex(raw: str, expected: str) -> None:
    assert normalize_serial(raw) == expected


def test_serial_vmware_and_uuid_forms_match_when_same_hex() -> None:
    vmware = normalize_serial("VMware-42 1a 2b 3c 4d 5e 6f 70 81 92 a3 b4 c5 d6 e7 f8")
    uuid = normalize_serial("421a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8")
    assert vmware == uuid == "421a2b3c4d5e6f708192a3b4c5d6e7f8"


@pytest.mark.parametrize("raw", [None, "", "   ", "\t"])
def test_serial_empty(raw: str | None) -> None:
    assert normalize_serial(raw) == ""


# --- to_gb ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        (16, "GB", 16.0),
        (16, "GiB", 16.0),
        (1.5, "GiB", 1.5),
        (1024, "MiB", 1.0),
        (2048, "MB", 2.0),
        (512, "MiB", 0.5),
        (1048576, "KiB", 1.0),
        (0, "MiB", 0.0),
        ("16", "GB", 16.0),
        ("  512 ", "MiB", 0.5),
        ("1,024", "MiB", 1.0),
        ("1,048,576", "KiB", 1.0),
        ("1.5", "GiB", 1.5),
        ("16", "gb", 16.0),
    ],
)
def test_to_gb_converts(value: float | str, unit: str, expected: float) -> None:
    _assert_float_or_none(to_gb(value, unit), expected)


@pytest.mark.parametrize(
    "value",
    [None, "", "   ", "abc", "12abc", "-5", "nan", "inf", float("nan"), float("inf"), -1, True],
)
def test_to_gb_unusable_value_returns_none(value: float | str | None) -> None:
    assert to_gb(value, "MiB") is None


@pytest.mark.parametrize("unit", ["TB", "", "bytes", "mega", "PiB"])
def test_to_gb_rejects_unknown_unit(unit: str) -> None:
    with pytest.raises(ValueError):
        to_gb(16, unit)


def test_to_gb_rejects_unknown_unit_even_without_value() -> None:
    with pytest.raises(ValueError):
        to_gb(None, "TB")


# --- parse_size_gb ----------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "default_unit", "expected"),
    [
        ("16 GB", "GB", 16.0),
        ("16GB", "MiB", 16.0),
        ("16 gb", "MiB", 16.0),
        ("8 GiB", "MiB", 8.0),
        ("2048", "MiB", 2.0),
        ("16", "GB", 16.0),
        ("2,048 MiB", "GB", 2.0),
        ("1,024 KiB", "GB", 1024 / 1024 / 1024),
        ("512 MB", "GB", 0.5),
        ("  4096 MiB  ", "GB", 4.0),
        ("1.5 GB", "GB", 1.5),
    ],
)
def test_parse_size_gb_parses(raw: str, default_unit: str, expected: float) -> None:
    _assert_float_or_none(parse_size_gb(raw, default_unit), expected)


@pytest.mark.parametrize(
    "raw",
    [None, "", "   ", "n/a", "16 TB", "16 PiB", "abc GB", "1.2.3 GB", "-4 GB", "GB"],
)
def test_parse_size_gb_unusable_returns_none(raw: str | None) -> None:
    assert parse_size_gb(raw, "GB") is None


@pytest.mark.parametrize("default_unit", ["TB", "", "bytes"])
def test_parse_size_gb_rejects_unknown_default_unit(default_unit: str) -> None:
    with pytest.raises(ValueError):
        parse_size_gb("16 GB", default_unit)
    with pytest.raises(ValueError):
        parse_size_gb("16", default_unit)
