"""Tests for app.dependency.store.Store (SQLite inventory persistence)."""

import sqlite3

import pytest

from app.dependency.records import MatchedServer, MatchReview, ServerRecord
from app.dependency.store import Store


def _member(source: str, row: int, raw: str, short: str, ip: str | None = None) -> ServerRecord:
    return ServerRecord(
        source=source,
        source_file=f"{source}.csv",
        source_row=row,
        raw_name=raw,
        short_name=short,
        ip=ip,
        serial="SN123",
        status="operational",
    )


def _server(
    resource_id: str,
    hostname: str,
    *,
    method: str = "serial",
    status: str = "operational",
    members: list[ServerRecord] | None = None,
) -> MatchedServer:
    return MatchedServer(
        resource_id=resource_id,
        hostname=hostname,
        fqdn=f"{hostname}.corp.example",
        ip="10.0.0.5",
        os="Windows Server 2019",
        status=status,
        cpu=4.0,
        ram_gb=16.0,
        disk_gb=100.0,
        match_method=method,
        confidence="high",
        members=members or [],
    )


@pytest.fixture
def store(tmp_path) -> Store:
    s = Store(tmp_path / "nested" / "inventory.db")  # parent dir does not exist yet
    s.init_schema()
    return s


def _table_names(db_path) -> set[str]:
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {r[0] for r in rows}


def test_schema_is_idempotent(store):
    store.init_schema()
    store.init_schema()
    expected = {
        "applications",
        "application_services",
        "servers",
        "source_records",
        "relationships",
        "match_reviews",
    }
    assert expected <= _table_names(store.db_path)
    assert store.summary()["server_counts_by_status"] == {}


def test_insert_servers_with_members(store):
    members = [
        _member("cmdb", 1, "WEB01.corp.example", "web01", ip="10.0.0.5"),
        _member("axonius", 7, "web01", "web01"),
    ]
    store.insert_servers([_server("res-1", "web01", members=members)])

    servers = store.list_servers()
    assert len(servers) == 1
    assert servers[0]["resource_id"] == "res-1"
    assert servers[0]["ip_address"] == "10.0.0.5"

    with sqlite3.connect(store.db_path) as conn:
        rows = conn.execute(
            "SELECT source, source_row, resource_id FROM source_records ORDER BY source"
        ).fetchall()
    assert rows == [("axonius", 7, "res-1"), ("cmdb", 1, "res-1")]

    # re-inserting replaces members rather than duplicating them
    store.insert_servers([_server("res-1", "web01", members=members[:1])])
    assert store.summary()["source_record_counts_by_source"] == {"cmdb": 1}


def test_summary_counts(store):
    store.insert_servers(
        [
            _server("a", "web01", method="serial", members=[_member("cmdb", 1, "a", "a")]),
            _server("b", "web02", method="fqdn", members=[_member("baas", 1, "b", "b")]),
            _server(
                "c",
                "db01",
                method="serial",
                status="retired",
                members=[_member("rvtools", 1, "c", "c"), _member("cmdb", 2, "c", "c")],
            ),
        ]
    )
    store.insert_applications(
        [
            {
                "application_id": "APP1",
                "application_name": "Portal",
                "environment": "prod",
                "disposition": "migrate",
                "source_file": "apps.xlsx",
                "source_row": 2,
            }
        ]
    )
    store.insert_services(
        [
            {
                "service_id": "SVC1",
                "service_name": "Auth",
                "environment": "prod",
                "source_file": "svc.csv",
                "source_row": 2,
            },
            {
                "service_id": "SVC2",
                "service_name": "Billing",
                "environment": "dev",
                "source_file": "svc.csv",
                "source_row": 3,
            },
        ]
    )
    store.insert_reviews(
        [
            MatchReview(
                reason="short_name_only",
                short_name="web02",
                candidates=[_member("cmdb", 5, "web02.a", "web02")],
            ),
            MatchReview(reason="ip_conflict", short_name="db01"),
        ]
    )

    summary = store.summary()
    assert summary["server_counts_by_status"] == {"operational": 2, "retired": 1}
    assert summary["server_counts_by_method"] == {"serial": 2, "fqdn": 1}
    assert summary["review_count"] == 2
    assert summary["reviews_by_reason"] == {"short_name_only": 1, "ip_conflict": 1}
    assert summary["source_record_counts_by_source"] == {"cmdb": 2, "baas": 1, "rvtools": 1}
    assert summary["application_count"] == 1
    assert summary["service_count"] == 2

    reviews = store.list_reviews()
    assert [r["reason"] for r in reviews] == ["short_name_only", "ip_conflict"]
    assert reviews[0]["detail"]["candidates"][0]["source"] == "cmdb"
    assert reviews[1]["detail"] == {"candidates": []}


def test_retired_servers_are_retained(store):
    store.insert_servers(
        [
            _server("live", "web01"),
            _server("old", "legacy01", status="retired", members=[_member("cmdb", 3, "l", "l")]),
        ]
    )

    retired = store.list_servers(status="retired")
    assert [s["resource_id"] for s in retired] == ["old"]
    assert len(store.list_servers()) == 2
    assert store.summary()["server_counts_by_status"]["retired"] == 1


def test_reset_clears_everything(store):
    store.insert_servers([_server("a", "web01", members=[_member("cmdb", 1, "a", "a")])])
    store.insert_reviews([MatchReview(reason="x", short_name="a")])
    store.reset()

    assert store.list_servers() == []
    assert store.list_reviews() == []
    assert store.summary() == {
        "server_counts_by_status": {},
        "server_counts_by_method": {},
        "review_count": 0,
        "reviews_by_reason": {},
        "source_record_counts_by_source": {},
        "application_count": 0,
        "service_count": 0,
    }
    # schema is recreated, so inserts work again
    store.insert_servers([_server("b", "web02")])
    assert [s["resource_id"] for s in store.list_servers()] == ["b"]
