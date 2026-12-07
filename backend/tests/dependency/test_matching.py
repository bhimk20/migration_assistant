import builtins
import random

from app.dependency.ingest.matching import resolve_identities
from app.dependency.records import ServerRecord


def _rec(source: str, row: int, **kwargs) -> ServerRecord:
    return ServerRecord(source=source, source_file=f"{source}.csv", source_row=row, **kwargs)


def _by_member(servers, source: str, row: int):
    for server in servers:
        for member in server.members:
            if member.source == source and member.source_row == row:
                return server
    raise AssertionError(f"no server contains {source} row {row}")


def test_serial_tier_merges_across_sources_with_high_confidence():
    records = [
        _rec("cmdb", 1, short_name="app01", serial="abc123"),
        _rec("rvtools", 7, short_name="app01-vm", serial="abc123"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "serial"
    assert servers[0].confidence == "high"
    assert len(servers[0].members) == 2
    assert reviews == []


def test_same_source_duplicate_with_same_serial_merges():
    records = [
        _rec("rvtools", 1, short_name="db01", serial="s1"),
        _rec("rvtools", 2, short_name="db01", serial="s1"),
    ]
    servers, _ = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "serial"


def test_config_item_tier_merges_only_across_sources():
    records = [
        _rec("cmdb", 1, short_name="web01", config_item_id="CI-9"),
        _rec("axonius", 4, short_name="web01x", config_item_id="CI-9"),
    ]
    servers, _ = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "config_item"
    assert servers[0].confidence == "high"


def test_config_item_same_source_does_not_merge():
    records = [
        _rec("cmdb", 1, short_name="web01", config_item_id="CI-9"),
        _rec("cmdb", 2, short_name="web02", config_item_id="CI-9"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 2
    assert all(s.match_method == "single_source" for s in servers)
    assert reviews == []


def test_fqdn_tier_merges_on_exact_fqdn():
    records = [
        _rec("cmdb", 1, short_name="api01", fqdn="api01.corp.example.com"),
        _rec("axonius", 2, short_name="api01", fqdn="api01.corp.example.com"),
    ]
    servers, _ = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "fqdn"
    assert servers[0].confidence == "high"


def test_hostname_ip_tier_merges_with_medium_confidence():
    records = [
        _rec("cmdb", 1, short_name="mq01", ip="10.0.0.5"),
        _rec("rvtools", 3, short_name="mq01", ip="10.0.0.5"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "hostname_ip"
    assert servers[0].confidence == "medium"
    assert reviews == []


def test_strongest_method_is_recorded_when_tiers_chain():
    # a-b linked by serial, b-c linked only by hostname_ip: cluster reports serial.
    records = [
        _rec("cmdb", 1, short_name="x01", serial="s9"),
        _rec("axonius", 2, short_name="x01-alt", serial="s9", ip="10.1.1.1"),
        _rec("rvtools", 3, short_name="x01-alt", ip="10.1.1.1"),
    ]
    servers, _ = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "serial"
    assert len(servers[0].members) == 3


def test_short_name_only_is_not_merged_and_is_reviewed():
    records = [
        _rec("cmdb", 1, short_name="appsrv01", ip=None),
        _rec("rvtools", 2, short_name="appsrv01", ip="10.2.0.9"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 2
    assert all(s.match_method == "single_source" for s in servers)
    assert len(reviews) == 1
    assert reviews[0].reason == "short_name_only"
    assert reviews[0].short_name == "appsrv01"
    assert {c.source for c in reviews[0].candidates} == {"cmdb", "rvtools"}


def test_ip_only_is_not_merged_and_not_reviewed():
    records = [
        _rec("cmdb", 1, short_name="alpha", ip="10.3.3.3"),
        _rec("rvtools", 2, short_name="beta", ip="10.3.3.3"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 2
    assert reviews == []


def test_same_short_name_different_ips_is_ip_conflict():
    records = [
        _rec("cmdb", 1, short_name="fs01", ip="10.4.0.1"),
        _rec("rvtools", 2, short_name="fs01", ip="10.4.0.2"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 2
    assert [r.reason for r in reviews] == ["ip_conflict"]
    assert len(reviews[0].candidates) == 2


def test_serial_conflict_through_fqdn_is_refused():
    records = [
        _rec("cmdb", 1, short_name="core01", serial="aaa", fqdn="core01.corp.example.com"),
        _rec("axonius", 2, short_name="core01", serial="bbb", fqdn="core01.corp.example.com"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 2
    assert [r.reason for r in reviews] == ["identifier_conflict"]
    assert {c.source for c in reviews[0].candidates} == {"cmdb", "axonius"}


def test_fqdn_conflict_through_serial_is_refused():
    records = [
        _rec("cmdb", 1, short_name="edge01", serial="same", fqdn="edge01.a.example.com"),
        _rec("rvtools", 2, short_name="edge01b", serial="same", fqdn="edge01.b.example.com"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 2
    assert [r.reason for r in reviews] == ["identifier_conflict"]


def test_status_conflict_yields_unknown_and_review():
    records = [
        _rec("cmdb", 1, short_name="old01", serial="z1", status="operational"),
        _rec("rvtools", 2, short_name="old01", serial="z1", status="retired"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].status == "unknown"
    assert [r.reason for r in reviews] == ["status_conflict"]


def test_retired_agreement_keeps_retired_status_without_review():
    records = [
        _rec("cmdb", 1, short_name="old02", serial="z2", status="retired"),
        _rec("rvtools", 2, short_name="old02", serial="z2", status="retired"),
    ]
    servers, reviews = resolve_identities(records)
    assert servers[0].status == "retired"
    assert reviews == []


def test_unknown_status_is_never_defaulted_to_operational():
    records = [_rec("cmdb", 1, short_name="mystery01")]
    servers, _ = resolve_identities(records)
    assert servers[0].status == "unknown"


def test_single_record_is_single_source_low_confidence():
    records = [_rec("axonius", 5, short_name="lonely01", os="Linux", cpu=2.0)]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 1
    assert servers[0].match_method == "single_source"
    assert servers[0].confidence == "low"
    assert servers[0].hostname == "lonely01"
    assert servers[0].cpu == 2.0
    assert reviews == []


def test_canonical_field_precedence():
    records = [
        _rec(
            "rvtools",
            1,
            short_name="host1",
            serial="p1",
            ip="10.9.9.1",
            os="rv-os",
            cpu=4.0,
            ram_gb=16.0,
        ),
        _rec(
            "cmdb",
            2,
            short_name="host1-cmdb",
            serial="p1",
            ip="10.9.9.2",
            os="cmdb-os",
            fqdn="host1.corp.example.com",
            cpu=8.0,
        ),
        _rec(
            "axonius",
            3,
            short_name="host1-ax",
            serial="p1",
            os="ax-os",
            ram_gb=64.0,
            status="operational",
        ),
    ]
    servers, _ = resolve_identities(records)
    server = servers[0]
    assert server.hostname == "host1-cmdb"
    assert server.ip == "10.9.9.2"  # cmdb first for ip
    assert server.os == "cmdb-os"  # cmdb first for os
    assert server.fqdn == "host1.corp.example.com"
    assert server.cpu == 4.0  # axonius has no cpu, so rvtools beats cmdb
    assert server.ram_gb == 64.0  # axonius preferred for ram
    assert server.status == "operational"


def test_resource_id_is_deterministic_under_shuffled_input():
    records = [
        _rec("cmdb", 1, short_name="s1", serial="k1", ip="10.0.1.1"),
        _rec("rvtools", 2, short_name="s1", serial="k1"),
        _rec("axonius", 3, short_name="s2", ip="10.0.1.2"),
        _rec("rvtools", 4, short_name="s2", ip="10.0.1.2"),
        _rec("cmdb", 5, short_name="s3", fqdn="s3.corp.example.com"),
        _rec("axonius", 6, short_name="s3x", fqdn="s3.corp.example.com"),
        _rec("rvtools", 7, short_name="s4", ip="10.0.1.4"),
        _rec("cmdb", 8, short_name="s5", ip="10.0.1.4"),
        _rec("rvtools", 9, short_name="s5", ip="10.0.1.5"),
    ]

    def signature(servers, reviews):
        return (
            [
                (
                    s.resource_id,
                    s.match_method,
                    s.confidence,
                    s.status,
                    sorted((m.source, m.source_row) for m in s.members),
                )
                for s in servers
            ],
            [
                (r.reason, r.short_name, sorted((c.source, c.source_row) for c in r.candidates))
                for r in reviews
            ],
        )

    expected = signature(*resolve_identities(records))
    rng = random.Random(1234)
    for _ in range(10):
        shuffled = records[:]
        rng.shuffle(shuffled)
        assert signature(*resolve_identities(shuffled)) == expected


def test_resolve_identities_needs_no_io(monkeypatch):
    def _no_io(*args, **kwargs):
        raise AssertionError("matching must not perform IO")

    monkeypatch.setattr(builtins, "open", _no_io)
    records = [
        _rec("cmdb", 1, short_name="pure01", serial="pp"),
        _rec("rvtools", 2, short_name="pure01", serial="pp"),
    ]
    servers, reviews = resolve_identities(records)
    assert len(servers) == 1
    assert reviews == []


def test_empty_input_gives_empty_output():
    assert resolve_identities([]) == ([], [])
