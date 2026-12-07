"""Tests for Phase 3 shared infrastructure detection and peer queries."""

from __future__ import annotations

import pytest

from app.dependency.records import MatchedServer, MatchReview, ServerRecord
from app.dependency.shared import (
    SHARED_INFRASTRUCTURE_REL,
    VALIDATION_NOTE,
    detect_shared_infrastructure,
    get_application_shared,
)
from app.dependency.store import Store


def _server(
    resource_id: str,
    hostname: str,
    *,
    status: str = "operational",
    ip: str = "10.0.0.10",
    environment: str | None = "Production",
    support_group: str | None = None,
    cmdb_support_group: str | None = None,
) -> MatchedServer:
    baas_extra: dict[str, str] = {}
    if environment:
        baas_extra["u_server_1.environment"] = environment
    if support_group:
        baas_extra["u_server_1.support_group"] = support_group

    cmdb_extra: dict[str, str] = {}
    if cmdb_support_group:
        cmdb_extra["support_group"] = cmdb_support_group

    members = [
        ServerRecord(
            source="baas",
            source_file="BA_AS.csv",
            source_row=1,
            raw_name=hostname,
            short_name=hostname,
            fqdn=f"{hostname}.example.internal",
            ip=ip,
            serial=f"SN-{hostname}",
            status=status,
            extra=baas_extra,
        ),
        ServerRecord(
            source="cmdb",
            source_file="cmdb.csv",
            source_row=1,
            raw_name=hostname,
            short_name=hostname,
            fqdn=f"{hostname}.example.internal",
            ip=ip,
            serial=f"SN-{hostname}",
            status=status,
            extra=cmdb_extra,
        ),
    ]
    return MatchedServer(
        resource_id=resource_id,
        hostname=hostname,
        fqdn=f"{hostname}.example.internal",
        ip=ip,
        os="Red Hat Enterprise Linux 8.9",
        status=status,
        cpu=4.0,
        ram_gb=16.0,
        disk_gb=100.0,
        match_method="serial",
        confidence="high",
        members=members,
    )


@pytest.fixture
def populated_store(tmp_path) -> Store:
    store = Store(tmp_path / "shared.db")
    store.init_schema()

    apps = [
        ("APM0000001", "Sample Monitoring App"),
        ("APM0000002", "Alpha Advisor Site"),
        ("APM0000003", "Alpha Balancing Engine"),
        ("APM0000004", "Beta Event Publisher"),
        ("APM0000005", "Beta Audit Service"),
        ("APM0000006", "Gamma Member Service"),
        ("APM0000007", "Gamma Security Service"),
    ]
    store.insert_applications(
        [{"application_id": aid, "application_name": name} for aid, name in apps]
    )
    store.insert_services(
        [
            {
                "service_id": f"BSN000000{i}",
                "service_name": f"{name} - AS",
            }
            for i, (_, name) in enumerate(apps, start=1)
        ]
    )

    store.insert_servers(
        [
            _server("res-appsrv01", "appsrv01", ip="10.0.0.11"),
            _server("res-appsrv02", "appsrv02", ip="10.0.0.12"),
            _server("res-dbsrv01", "dbsrv01", ip="10.0.0.13"),
            _server("res-dbsrv02", "dbsrv02", ip="10.0.0.14"),
            _server("res-appsrv03", "appsrv03", status="retired", ip="10.0.0.15"),
            _server(
                "res-shrsrv01",
                "shrsrv01",
                ip="10.0.0.31",
                environment="Production",
                support_group="Platform Linux",
            ),
            _server(
                "res-shrsrv02",
                "shrsrv02",
                ip="10.0.0.32",
                environment="Production",
                cmdb_support_group="Core Infra",
            ),
            _server("res-shrsrv03", "shrsrv03", ip="10.0.0.33"),
            _server("res-retshr01", "retshr01", status="retired", ip="10.0.0.99"),
        ]
    )

    # Open identity review for shrsrv02
    store.insert_reviews(
        [
            MatchReview(
                reason="ip_conflict",
                short_name="shrsrv02",
                candidates=[
                    ServerRecord(
                        source="rvtools",
                        source_file="rvtools_a.xlsx",
                        source_row=5,
                        raw_name="shrsrv02",
                        short_name="shrsrv02",
                        fqdn="shrsrv02.example.internal",
                        ip="10.0.0.132",
                        serial="SN-shrsrv02",
                    )
                ],
            )
        ]
    )

    rels: list[dict] = []
    for i in range(1, 8):
        rels.append(
            {
                "source_id": f"APM000000{i}",
                "target_id": f"BSN000000{i}",
                "rel_type_raw": "Uses::Used by",
                "rel_type": "CONSUMES_SERVICE",
                "evidence_source": "baas",
                "evidence_reference": f"BA_AS.csv:row={i}",
                "validation_status": "confirmed",
            }
        )

    service_to_servers = {
        "BSN0000001": ["res-appsrv01", "res-appsrv02", "res-dbsrv01", "res-dbsrv02", "res-appsrv03"],
        "BSN0000002": ["res-shrsrv01", "res-retshr01"],
        "BSN0000003": ["res-shrsrv01"],
        "BSN0000004": ["res-shrsrv02", "res-retshr01"],
        "BSN0000005": ["res-shrsrv02"],
        "BSN0000006": ["res-shrsrv03"],
        "BSN0000007": ["res-shrsrv03"],
    }
    row_num = 10
    for svc_id, res_ids in service_to_servers.items():
        for rid in res_ids:
            row_num += 1
            rels.append(
                {
                    "source_id": svc_id,
                    "target_id": rid,
                    "rel_type_raw": "Depends on::Used by",
                    "rel_type": "DEPENDS_ON",
                    "evidence_source": "baas",
                    "evidence_reference": f"BA_AS.csv:row={row_num}",
                    "validation_status": "confirmed",
                }
            )

    # Unconfirmed edge must be ignored.
    rels.append(
        {
            "source_id": "BSN0000001",
            "target_id": "res-shrsrv03",
            "rel_type_raw": "Depends on::Used by",
            "rel_type": "DEPENDS_ON",
            "evidence_source": "baas",
            "evidence_reference": "BA_AS.csv:row=999",
            "validation_status": "unconfirmed",
        }
    )

    store.replace_relationships(rels)
    return store


def test_detect_shared_infrastructure_pairs_and_paths(populated_store: Store) -> None:
    shared_rows, peer_rows = detect_shared_infrastructure(populated_store)

    by_res = {r["resource_id"]: r for r in shared_rows}
    assert by_res["res-shrsrv01"]["is_shared"] is True
    assert by_res["res-shrsrv01"]["app_ids"] == ["APM0000002", "APM0000003"]
    assert by_res["res-shrsrv02"]["is_shared"] is True
    assert by_res["res-shrsrv02"]["app_ids"] == ["APM0000004", "APM0000005"]
    assert by_res["res-shrsrv03"]["is_shared"] is True
    assert by_res["res-shrsrv03"]["app_ids"] == ["APM0000006", "APM0000007"]

    # Pilot dedicated servers are not shared
    assert by_res["res-appsrv01"]["is_shared"] is False
    assert by_res["res-appsrv01"]["distinct_app_count"] == 1

    # Retired server used by >1 app is excluded from current sharing and marked retired_only
    assert by_res["res-retshr01"]["is_shared"] is False
    assert by_res["res-retshr01"]["is_retired_only"] is True
    assert by_res["res-retshr01"]["app_ids"] == ["APM0000002", "APM0000004"]

    # Identity review flagged, not dropped
    assert by_res["res-shrsrv02"]["identity_status"] == "in review"
    assert by_res["res-shrsrv01"]["identity_status"] == "matched"

    # Peer rows: 3 operational pairs (6 directed) + 1 retired pair (2 directed)
    assert len(peer_rows) == 8
    for row in peer_rows:
        assert row["relationship"] == SHARED_INFRASTRUCTURE_REL
        assert row["validation_status"] == "inferred"
        assert row["evidence_source"] == "baas"
        assert row["evidence_reference"]
        assert len(row["path"]) == 5
        assert row["path"][0] == row["app_id"]
        assert row["path"][2] == row["shared_resource_id"]
        assert row["path"][4] == row["peer_app_id"]

    # Idempotent re-run does not duplicate rows
    detect_shared_infrastructure(populated_store)
    assert len(populated_store.list_application_peers(include_retired_history=True)) == 8


def test_get_application_shared_pilot_and_pairs(populated_store: Store) -> None:
    detect_shared_infrastructure(populated_store)

    assert get_application_shared(populated_store, "APM9999999") is None

    pilot = get_application_shared(populated_store, "APM0000001")
    assert pilot is not None
    assert pilot["application_id"] == "APM0000001"
    assert pilot["validation_note"] == VALIDATION_NOTE
    assert pilot["shared_resources"] == []
    assert pilot["retired_shared_history"] == []

    alpha = get_application_shared(populated_store, "APM0000002")
    assert alpha is not None
    assert len(alpha["shared_resources"]) == 1
    shr1 = alpha["shared_resources"][0]
    assert shr1["resource_id"] == "res-shrsrv01"
    assert shr1["environment"] == "Production"
    assert shr1["support_group"] == "Platform Linux"
    assert shr1["identity_status"] == "matched"
    assert len(shr1["peers"]) == 1
    assert shr1["peers"][0]["peer_app_id"] == "APM0000003"
    assert shr1["peers"][0]["peer_app_name"] == "Alpha Balancing Engine"
    assert shr1["peers"][0]["path"] == [
        "APM0000002",
        "BSN0000002",
        "res-shrsrv01",
        "BSN0000003",
        "APM0000003",
    ]
    assert shr1["peers"][0]["relationship"] == "SHARED_INFRASTRUCTURE"

    # Retired shared history is reported separately
    assert len(alpha["retired_shared_history"]) == 1
    ret = alpha["retired_shared_history"][0]
    assert ret["resource_id"] == "res-retshr01"
    assert ret["peers"][0]["peer_app_id"] == "APM0000004"

    # Beta resource in review still appears with identity_status == "in review" and CMDB fallback
    beta = get_application_shared(populated_store, "APM0000004")
    assert beta is not None
    assert len(beta["shared_resources"]) == 1
    shr2 = beta["shared_resources"][0]
    assert shr2["resource_id"] == "res-shrsrv02"
    assert shr2["identity_status"] == "in review"
    assert shr2["support_group"] == "Core Infra"
