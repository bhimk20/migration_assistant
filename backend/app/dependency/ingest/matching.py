"""Identity resolution: cluster ServerRecords from different sources into MatchedServers.

Pure: no IO, no globals mutated. Matching tiers run strongest first (serial, config item,
FQDN, short name + IP). A union is refused when the cluster would hold conflicting serials or
FQDNs, and that refusal is reported as an ``identifier_conflict`` review. Short-name-only and
IP-only overlaps are never merged; short-name overlaps are reported for human review.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from app.dependency.records import MatchedServer, MatchReview, ServerRecord

# Hostname/FQDN/OS/IP precedence (strongest source first).
_IDENTITY_ORDER = ("cmdb", "baas", "axonius", "rvtools")
# CPU/RAM/disk precedence.
_RESOURCE_ORDER = ("axonius", "rvtools", "cmdb", "baas")

_TERMINAL_RETIRED = frozenset({"retired", "decommissioned"})


@dataclass(frozen=True)
class _Tier:
    method: str
    confidence: str
    key: Callable[[ServerRecord], Hashable | None]
    cross_source_only: bool = False


_TIERS: tuple[_Tier, ...] = (
    _Tier("serial", "high", lambda r: r.serial or None),
    _Tier("config_item", "high", lambda r: r.config_item_id or None, cross_source_only=True),
    _Tier("fqdn", "high", lambda r: r.fqdn or None),
    _Tier(
        "hostname_ip",
        "medium",
        lambda r: (r.short_name, r.ip) if r.short_name and r.ip else None,
    ),
)
_NO_TIER = len(_TIERS)  # strength of a cluster that no edge has joined


def _src_rank(source: str, order: tuple[str, ...]) -> int:
    try:
        return order.index(source)
    except ValueError:
        return len(order)


def _record_key(r: ServerRecord) -> tuple[Any, ...]:
    """Total, input-order-independent sort key for a record."""
    return (
        _src_rank(r.source, _IDENTITY_ORDER),
        r.source,
        r.source_file,
        r.source_row,
        r.raw_name,
        r.short_name,
        r.ip or "",
        r.fqdn or "",
        r.serial,
        r.config_item_id,
        r.status,
    )


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


class _Clusters:
    """Union-find over record indices, tracking members and the strongest tier per cluster."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.members: dict[int, list[int]] = {i: [i] for i in range(n)}
        self.strength: dict[int, int] = dict.fromkeys(range(n), _NO_TIER)

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int, tier: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if len(self.members[ra]) < len(self.members[rb]):
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.members[ra].extend(self.members.pop(rb))
        self.strength[ra] = min(self.strength.pop(rb), self.strength[ra], tier)


def _would_conflict(clusters: _Clusters, a: int, b: int, records: list[ServerRecord]) -> bool:
    members = clusters.members[clusters.find(a)] + clusters.members[clusters.find(b)]
    serials = {records[k].serial for k in members if records[k].serial}
    fqdns = {records[k].fqdn for k in members if records[k].fqdn}
    return len(serials) > 1 or len(fqdns) > 1


def _ranked(members: list[ServerRecord], order: tuple[str, ...]) -> list[ServerRecord]:
    return sorted(members, key=lambda m: (_src_rank(m.source, order), _record_key(m)))


def _first(
    members: list[ServerRecord],
    order: tuple[str, ...],
    value: Callable[[ServerRecord], Any],
    present: Callable[[Any], bool] = lambda v: v not in (None, ""),
) -> Any:
    for member in _ranked(members, order):
        candidate = value(member)
        if present(candidate):
            return candidate
    return None


def _resolve_status(members: list[ServerRecord]) -> tuple[str, bool]:
    """Return (status, conflicting). Never defaults to operational."""
    statuses = {m.status for m in members}
    retired = statuses & _TERMINAL_RETIRED
    if "operational" in statuses:
        if retired:
            return "unknown", True
        return "operational", False
    if "decommissioned" in retired:
        return "decommissioned", False
    if "retired" in retired:
        return "retired", False
    return "unknown", False


def _resource_id(members: list[ServerRecord]) -> str:
    serials = sorted({m.serial for m in members if m.serial})
    fqdns = sorted({m.fqdn for m in members if m.fqdn})
    hosts = sorted({f"{m.short_name}|{m.ip or ''}" for m in members if m.short_name or m.ip})
    rows = sorted({f"{m.source}|{m.source_file}|{m.source_row}" for m in members})
    if serials:
        basis = f"serial:{serials[0]}"
    elif fqdns:
        basis = f"fqdn:{fqdns[0]}"
    elif hosts:
        basis = f"host:{hosts[0]}"
    else:
        basis = f"row:{rows[0]}"
    return "srv-" + hashlib.sha1(basis.encode("utf-8")).hexdigest()[:10]


def resolve_identities(
    records: list[ServerRecord],
) -> tuple[list[MatchedServer], list[MatchReview]]:
    """Cluster records into MatchedServers and collect reviews for ambiguous overlaps."""
    # Iterate in a canonical order so the outcome does not depend on input order.
    ordered = sorted(range(len(records)), key=lambda i: _record_key(records[i]))
    clusters = _Clusters(len(records))
    refused: set[tuple[int, int]] = set()

    for rank, tier in enumerate(_TIERS):
        groups: dict[Hashable, list[int]] = {}
        for i in ordered:
            key = tier.key(records[i])
            if key is not None:
                groups.setdefault(key, []).append(i)
        for group in groups.values():
            for a, b in combinations(group, 2):
                if tier.cross_source_only and records[a].source == records[b].source:
                    continue
                if clusters.find(a) == clusters.find(b):
                    continue
                if _would_conflict(clusters, a, b, records):
                    refused.add(_pair(a, b))
                    continue
                clusters.union(a, b, rank)

    reviews: list[MatchReview] = []

    for a, b in refused:
        candidates = sorted([records[a], records[b]], key=_record_key)
        reviews.append(
            MatchReview(
                reason="identifier_conflict",
                short_name=candidates[0].short_name or candidates[1].short_name,
                candidates=candidates,
            )
        )

    # Same short name, different clusters, not merged: never merge on name alone.
    by_short: dict[str, list[int]] = {}
    for i in ordered:
        if records[i].short_name:
            by_short.setdefault(records[i].short_name, []).append(i)
    review_groups: dict[tuple[str, str], list[int]] = {}
    for short_name, group in by_short.items():
        for a, b in combinations(group, 2):
            if clusters.find(a) == clusters.find(b) or _pair(a, b) in refused:
                continue
            ip_a, ip_b = records[a].ip, records[b].ip
            if ip_a and ip_b:
                if ip_a == ip_b:  # would have merged on hostname_ip unless refused above
                    continue
                reason = "ip_conflict"
            else:
                reason = "short_name_only"
            bucket = review_groups.setdefault((reason, short_name), [])
            bucket.extend(i for i in (a, b) if i not in bucket)
    for (reason, short_name), indices in review_groups.items():
        candidates = sorted((records[i] for i in indices), key=_record_key)
        reviews.append(MatchReview(reason=reason, short_name=short_name, candidates=candidates))

    servers: list[MatchedServer] = []
    for root, indices in clusters.members.items():
        members = sorted((records[i] for i in indices), key=_record_key)
        hostname = _first(members, _IDENTITY_ORDER, lambda m: m.short_name) or ""
        status, conflicting = _resolve_status(members)
        server = MatchedServer(
            resource_id=_resource_id(members),
            hostname=hostname,
            fqdn=_first(members, _IDENTITY_ORDER, lambda m: m.fqdn),
            ip=_first(members, _IDENTITY_ORDER, lambda m: m.ip),
            os=_first(members, _IDENTITY_ORDER, lambda m: m.os) or "",
            status=status,
            cpu=_first(members, _RESOURCE_ORDER, lambda m: m.cpu, lambda v: v is not None),
            ram_gb=_first(members, _RESOURCE_ORDER, lambda m: m.ram_gb, lambda v: v is not None),
            disk_gb=_first(members, _RESOURCE_ORDER, lambda m: m.disk_gb, lambda v: v is not None),
            match_method="single_source"
            if len(members) == 1
            else _TIERS[clusters.strength[root]].method,
            confidence="low" if len(members) == 1 else _TIERS[clusters.strength[root]].confidence,
            members=members,
        )
        servers.append(server)
        if conflicting:
            reviews.append(
                MatchReview(reason="status_conflict", short_name=hostname, candidates=members)
            )

    servers.sort(key=lambda s: s.resource_id)
    reviews.sort(key=lambda rv: (rv.reason, rv.short_name, [_record_key(c) for c in rv.candidates]))
    return servers, reviews
