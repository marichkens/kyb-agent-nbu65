"""Ownership graph: effective (indirect) shares of natural persons.

Corporate founders registered in Ukraine are expanded through the registry;
foreign or unknown corporate founders stay unresolved, which itself is a
finding (the bank must request ownership documents).
"""

from __future__ import annotations

import networkx as nx
from pydantic import BaseModel

from app.enrich.edr_client import EdrClient
from app.extract.schema import CompanyProfile
from app.validate.normalize import norm_name

MAX_DEPTH = 6


class EffectiveOwner(BaseModel):
    name: str
    effective_pct: float
    paths: list[list[str]]


class OwnershipResult(BaseModel):
    owners: list[EffectiveOwner]
    unresolved: list[dict]  # corporate nodes we could not expand
    edges: list[dict]  # for UI: {src, dst, pct}
    coverage_pct: float  # share of capital traced to natural persons


def build(profile: CompanyProfile, edr: EdrClient) -> OwnershipResult:
    root = profile.short_name.value or profile.full_name.value or "TARGET"
    g = nx.DiGraph()
    g.add_node(root, kind="target")
    unresolved: list[dict] = []

    def add_founders(node: str, founders: list[dict], depth: int, seen: frozenset[str]) -> None:
        for f in founders:
            name = norm_name(f["name"])
            pct = float(f.get("share") or f.get("share_pct") or 0.0)
            g.add_node(name, kind=f.get("kind", "person"), country=f.get("country"), code=f.get("code"))
            g.add_edge(name, node, pct=pct)
            if f.get("kind") == "legal":
                code = f.get("code")
                rec = edr.get(code) if code and f.get("country") in (None, "UA") else None
                if rec and depth < MAX_DEPTH and code not in seen:
                    add_founders(name, rec.get("founders", []), depth + 1, seen | {code})
                else:
                    reason = "foreign entity" if f.get("country") not in (None, "UA") else "not found in registry"
                    unresolved.append({"name": name, "code": code, "country": f.get("country"),
                                       "pct_of_parent": pct, "reason": reason})

    add_founders(root, [f.model_dump() for f in profile.founders], 0, frozenset())

    owners: list[EffectiveOwner] = []
    for n, data in g.nodes(data=True):
        if data.get("kind") != "person":
            continue
        total, paths = 0.0, []
        for path in nx.all_simple_paths(g, n, root):
            share = 1.0
            for a, b in zip(path, path[1:]):
                share *= g.edges[a, b]["pct"] / 100.0
            total += share
            paths.append(path)
        owners.append(EffectiveOwner(name=n, effective_pct=round(total * 100, 2), paths=paths))
    owners.sort(key=lambda o: -o.effective_pct)
    edges = [{"src": a, "dst": b, "pct": d["pct"]} for a, b, d in g.edges(data=True)]
    return OwnershipResult(owners=owners, unresolved=unresolved, edges=edges,
                           coverage_pct=round(sum(o.effective_pct for o in owners), 2))
