"""Phase 6: In-memory NetworkX dependency graph and bounded traversal queries.

Builds a derived ``nx.MultiDiGraph`` from the normalized inventory, relationship,
shared-infrastructure, classification, and component tables without writing back
to SQLite. Retired and decommissioned servers are excluded from the active graph.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

import networkx as nx

from app.dependency.store import Store

MAX_TRAVERSAL_DEPTH: int = 6

NODE_TYPES: tuple[str, ...] = (
    "Business Application",
    "Application Service",
    "Server",
    "Virtual Machine",
    "Database",
    "Network Endpoint",
    "Shared Infrastructure",
)

EDGE_TYPES: tuple[str, ...] = (
    "CONSUMES_SERVICE",
    "DEPENDS_ON",
    "HOSTED_ON",
    "CONNECTS_TO",
    "ACCESSES_DATABASE",
    "SHARES_RESOURCE",
)

_CANONICAL_EDGE_TYPES = frozenset(EDGE_TYPES)
_RETIRED_STATUSES = frozenset({"retired", "decommissioned"})
_VALID_STATUS_FILTERS = frozenset({"all", "confirmed", "inferred"})
_STRENGTH_RANK: dict[str, int] = {
    "confirmed": 3,
    "inferred": 2,
    "candidate": 1,
    "unknown": 0,
}


def _norm(value: str | None) -> str:
    return (value or "").strip().lower()


def _is_retired(server: dict[str, Any]) -> bool:
    return _norm(server.get("status")) in _RETIRED_STATUSES


def _weaker_status(a: str, b: str) -> str:
    rank_a = _STRENGTH_RANK.get(_norm(a), 0)
    rank_b = _STRENGTH_RANK.get(_norm(b), 0)
    return a if rank_a <= rank_b else b


def _stronger_status(a: str, b: str) -> str:
    rank_a = _STRENGTH_RANK.get(_norm(a), 0)
    rank_b = _STRENGTH_RANK.get(_norm(b), 0)
    return a if rank_a >= rank_b else b


def _normalize_rel_type(
    raw_rel_type: str | None,
    src_type: str,
    tgt_type: str,
) -> str:
    """Map raw relationship types to the canonical Phase 6 edge vocabulary."""
    rel = (raw_rel_type or "").strip().upper()
    if rel in _CANONICAL_EDGE_TYPES:
        return rel
    if src_type == "Business Application" and tgt_type == "Application Service":
        return "CONSUMES_SERVICE"
    if tgt_type == "Database":
        return "ACCESSES_DATABASE"
    if tgt_type in {"Server", "Virtual Machine", "Shared Infrastructure"}:
        return "HOSTED_ON"
    return "CONNECTS_TO"


def build_dependency_graph(store: Store) -> nx.MultiDiGraph:
    """Build an in-memory NetworkX MultiDiGraph from Phases 1-5 store tables."""
    graph = nx.MultiDiGraph()

    applications = store.list_applications()
    services = store.list_services()
    servers = store.list_servers()
    relationships = store.list_relationships()
    shared_resources = {sr["resource_id"]: sr for sr in store.list_shared_resources()}
    peers = store.list_application_peers(include_retired_history=False)
    classifications = store.list_dependency_classifications()
    components = store.list_components()

    components_by_app: dict[str, list[dict[str, Any]]] = defaultdict(list)
    components_by_res: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for comp in components:
        components_by_app[comp["application_id"]].append(
            {
                "component_id": comp["component_id"],
                "component_type": comp["component_type"],
                "technology": comp.get("technology"),
                "validation_status": comp["validation_status"],
            }
        )
        if rid := comp.get("resource_id"):
            components_by_res[rid].append(
                {
                    "component_id": comp["component_id"],
                    "application_id": comp["application_id"],
                    "component_type": comp["component_type"],
                    "technology": comp.get("technology"),
                    "validation_status": comp["validation_status"],
                }
            )

    for app in applications:
        app_id = app["application_id"]
        graph.add_node(
            app_id,
            node_type="Business Application",
            label=app["application_name"],
            status=app.get("disposition"),
            metadata={
                "environment": app.get("environment"),
                "criticality": app.get("criticality"),
                "architecture_type": app.get("architecture_type"),
                "application_type": app.get("application_type"),
                "application_category": app.get("application_category"),
                "platform": app.get("platform"),
                "technology_stack": app.get("technology_stack"),
                "components": components_by_app.get(app_id, []),
            },
        )

    for svc in services:
        svc_id = svc["service_id"]
        graph.add_node(
            svc_id,
            node_type="Application Service",
            label=svc["service_name"],
            status=None,
            metadata={
                "environment": svc.get("environment"),
                "service_classification": svc.get("service_classification"),
            },
        )

    for srv in servers:
        if _is_retired(srv):
            continue
        rid = srv["resource_id"]
        sr_info = shared_resources.get(rid, {})
        is_shared = bool(sr_info.get("is_shared", False))
        node_type = "Shared Infrastructure" if is_shared else "Server"
        graph.add_node(
            rid,
            node_type=node_type,
            label=srv["hostname"],
            status=srv.get("status"),
            metadata={
                "hostname": srv.get("hostname"),
                "fqdn": srv.get("fqdn"),
                "ip_address": srv.get("ip_address"),
                "os": srv.get("os"),
                "cpu": srv.get("cpu"),
                "ram_gb": srv.get("ram_gb"),
                "disk_gb": srv.get("disk_gb"),
                "match_method": srv.get("match_method"),
                "confidence": srv.get("confidence"),
                "is_shared": is_shared,
                "components": components_by_res.get(rid, []),
            },
        )

    seen_edges: set[tuple[str, str, str, str, str, str]] = set()

    def _add_edge(
        source: str,
        target: str,
        *,
        rel_type: str,
        evidence_source: str,
        evidence_reference: str,
        validation_status: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        if source not in graph or target not in graph:
            return
        key = (source, target, rel_type, evidence_source, evidence_reference, validation_status)
        if key in seen_edges:
            return
        seen_edges.add(key)
        attrs: dict[str, Any] = {
            "rel_type": rel_type,
            "evidence_source": evidence_source,
            "evidence_reference": evidence_reference,
            "validation_status": validation_status,
        }
        if extra:
            attrs.update(extra)
        graph.add_edge(source, target, **attrs)

    confirmed_app_pairs: set[tuple[str, str]] = {
        (row["source_id"], row["target_id"])
        for row in classifications
        if _norm(row.get("category")) == "confirmed"
        and row["source_id"] in graph
        and row["target_id"] in graph
        and graph.nodes[row["source_id"]]["node_type"] == "Business Application"
        and graph.nodes[row["target_id"]]["node_type"] == "Business Application"
    }

    for rel in relationships:
        src = rel["source_id"]
        tgt = rel["target_id"]
        if src not in graph or tgt not in graph:
            continue
        src_type = graph.nodes[src]["node_type"]
        tgt_type = graph.nodes[tgt]["node_type"]
        rel_type = _normalize_rel_type(rel.get("rel_type"), src_type, tgt_type)
        val_status = _norm(rel.get("validation_status")) or "unknown"
        ev_source = (rel.get("evidence_source") or "").strip() or "unknown"
        ev_ref = (rel.get("evidence_reference") or "").strip() or f"{src}->{tgt}"

        # Never add a direct DEPENDS_ON edge between two Business Applications
        # unless backed by a confirmed row in dependency_classification.
        if (
            src_type == "Business Application"
            and tgt_type == "Business Application"
            and rel_type == "DEPENDS_ON"
            and (src, tgt) not in confirmed_app_pairs
        ):
            continue

        _add_edge(
            src,
            tgt,
            rel_type=rel_type,
            evidence_source=ev_source,
            evidence_reference=ev_ref,
            validation_status=val_status,
        )

    for row in classifications:
        if _norm(row.get("category")) != "confirmed":
            continue
        src = row["source_id"]
        tgt = row["target_id"]
        if src not in graph or tgt not in graph:
            continue
        if (
            graph.nodes[src]["node_type"] == "Business Application"
            and graph.nodes[tgt]["node_type"] == "Business Application"
        ):
            _add_edge(
                src,
                tgt,
                rel_type="DEPENDS_ON",
                evidence_source=(row.get("evidence_source") or "").strip() or "servicenow",
                evidence_reference=(row.get("evidence_reference") or "").strip() or f"{src}->{tgt}",
                validation_status="confirmed",
            )

    for peer in peers:
        if peer.get("is_retired_history"):
            continue
        app_id = peer["app_id"]
        peer_app_id = peer["peer_app_id"]
        shared_rid = peer["shared_resource_id"]
        if app_id not in graph or peer_app_id not in graph or shared_rid not in graph:
            continue
        _add_edge(
            app_id,
            peer_app_id,
            rel_type="SHARES_RESOURCE",
            evidence_source=(peer.get("evidence_source") or "").strip() or "baas",
            evidence_reference=(peer.get("evidence_reference") or "").strip()
            or f"shared_resource:{shared_rid}:{app_id}:{peer_app_id}",
            validation_status="inferred",
            extra={"shared_resource_id": shared_rid},
        )

    return graph


def _edge_matches_status(edge_data: dict[str, Any], status: str) -> bool:
    if status == "all":
        return True
    return _norm(edge_data.get("validation_status")) == status


def query_application_graph(
    store: Store,
    apm_id: str,
    depth: int = 2,
    status: str = "all",
    max_depth: int = MAX_TRAVERSAL_DEPTH,
) -> dict[str, Any] | None:
    """Query a bounded subgraph for ``apm_id`` with status filtering and path strength."""
    if depth < 1 or depth > max_depth:
        raise ValueError(f"depth must be between 1 and {max_depth}")

    status_norm = _norm(status)
    if status_norm not in _VALID_STATUS_FILTERS:
        raise ValueError(f"status must be one of 'all', 'confirmed', 'inferred', got {status!r}")

    graph = build_dependency_graph(store)
    if (
        apm_id not in graph
        or graph.nodes[apm_id].get("node_type") != "Business Application"
    ):
        return None

    node_depth: dict[str, int] = {apm_id: 0}
    node_strength: dict[str, str] = {apm_id: "confirmed"}
    queue: deque[str] = deque([apm_id])
    traversed_edges: list[tuple[str, str, dict[str, Any]]] = []
    seen_traversed: set[tuple[str, str, str, str, str, str]] = set()

    while queue:
        current = queue.popleft()
        cur_depth = node_depth[current]
        if cur_depth >= depth:
            continue

        cur_strength = node_strength[current]

        # Depth 0->1 and 1->2 follow outgoing edges; depth 2+ also traverses
        # incoming edges so shared infrastructure connects to peer services/apps.
        candidate_steps: list[tuple[str, dict[str, Any]]] = [
            (nbr, data) for _, nbr, data in graph.out_edges(current, data=True)
        ]
        if cur_depth >= 2:
            candidate_steps.extend(
                (nbr, data) for nbr, _, data in graph.in_edges(current, data=True)
            )

        best_step_strength: dict[str, str] = {}
        for nbr, data in candidate_steps:
            if not _edge_matches_status(data, status_norm):
                continue
            edge_strength = _norm(data.get("validation_status")) or "unknown"
            if nbr not in best_step_strength:
                best_step_strength[nbr] = edge_strength
            else:
                best_step_strength[nbr] = _stronger_status(best_step_strength[nbr], edge_strength)

        for nbr, step_strength in best_step_strength.items():
            cand_strength = _weaker_status(cur_strength, step_strength)
            next_depth = cur_depth + 1
            if nbr not in node_depth:
                node_depth[nbr] = next_depth
                node_strength[nbr] = cand_strength
                queue.append(nbr)
            elif node_depth[nbr] == next_depth:
                node_strength[nbr] = _stronger_status(node_strength[nbr], cand_strength)

    for u, v, data in graph.edges(data=True):
        if u not in node_depth or v not in node_depth:
            continue
        if not _edge_matches_status(data, status_norm):
            continue
        du = node_depth[u]
        dv = node_depth[v]
        # Include only edges that could be traversed within the depth bound.
        can_traverse_forward = du < depth and dv <= du + 1
        can_traverse_reverse = dv >= 2 and dv < depth and du <= dv + 1
        if not (can_traverse_forward or can_traverse_reverse):
            continue
        edge_key = (
            u,
            v,
            data["rel_type"],
            data["evidence_source"],
            data["evidence_reference"],
            data["validation_status"],
        )
        if edge_key not in seen_traversed:
            seen_traversed.add(edge_key)
            traversed_edges.append((u, v, data))

    nodes = [
        {
            "id": nid,
            "node_type": graph.nodes[nid]["node_type"],
            "label": graph.nodes[nid]["label"],
            "depth": node_depth[nid],
            "path_strength": node_strength[nid],
            "status": graph.nodes[nid].get("status"),
            "metadata": graph.nodes[nid].get("metadata", {}),
        }
        for nid in sorted(node_depth, key=lambda n: (node_depth[n], n))
    ]

    edges = [
        {
            "source": u,
            "target": v,
            "rel_type": data["rel_type"],
            "evidence_source": data["evidence_source"],
            "evidence_reference": data["evidence_reference"],
            "validation_status": data["validation_status"],
        }
        for u, v, data in sorted(
            traversed_edges,
            key=lambda item: (item[0], item[1], item[2]["rel_type"], item[2]["validation_status"]),
        )
    ]

    return {
        "application_id": apm_id,
        "depth": depth,
        "status_filter": status_norm,
        "nodes": nodes,
        "edges": edges,
    }
