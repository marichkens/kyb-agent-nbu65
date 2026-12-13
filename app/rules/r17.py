"""R17 — legal form and ownership structure (Reg. 65, Annex 19 sec. I p. 4).

Flags bearer shares, nominee ownership or management, trust relations and an
unusually complex structure (legal entities between the client and its UBOs,
in the register's chain or in the structure the client submitted). For a
complex structure the bank finds out why it is used (Annex 6 p. 4(3)).

A new client of the bank (p. 4(1)) is always the case at onboarding: it is
recorded as a risk criterion without points.
"""

from __future__ import annotations

import networkx as nx

from app.ownership.graph import root_name
from app.rules.base import Context, Finding, Status, Text, doc, evs

MARKERS = {
    "bearer": (("на пред'явника", "bearer"), "акції (паї) на пред'явника", "bearer shares"),
    "nominee": (("номінальн", "nominee"), "елемент номінального управління/власності", "nominee management/ownership"),
    "trust": (("траст", "trust", "довірч"), "довірчі (трастові) відносини у структурі власності", "trust relations in the ownership"),
}


def _layers(edges: list[dict], unresolved: list[dict], root: str) -> int:
    """Legal entities on the longest chain from a natural person (or an undisclosed owner) to the client."""
    if not edges:
        return 0
    g = nx.DiGraph()
    for e in edges:
        g.add_edge(e["src"], e["dst"])
    if root not in g:
        return 0
    starts = [n for n in g if g.in_degree(n) == 0]
    longest = max((len(path) - 1 for s in starts for path in nx.all_simple_paths(g, s, root)), default=0)
    sources_are_unresolved = {u["name"] for u in unresolved} & set(starts)
    # a chain ending in a person has (len-1) edges and (len-2) legal entities; one ending in an
    # undisclosed legal owner counts that owner as a further layer of unknown depth
    return longest - (0 if sources_are_unresolved else 1)


def check(ctx: Context) -> Finding:
    p, th = ctx.profile, ctx.th
    texts = [(p.ownership_structure_note.value, p.ownership_structure_note.evidence),
             (p.kbv_absence_reason.value, p.kbv_absence_reason.evidence),
             (p.authority_limits.value, p.authority_limits.evidence),
             *[(f.name, f.evidence) for f in p.founders]]
    if ctx.questionnaire and ctx.questionnaire.ownership:
        texts += [(link.owner, None) for link in ctx.questionnaire.ownership.links]

    found_uk, found_en, ev, criteria = [], [], [], []
    for _key, (words, uk, en) in MARKERS.items():
        hit = [(t, e) for t, e in texts if t and any(w in t.casefold() for w in words)]
        if hit:
            found_uk.append(uk)
            found_en.append(en)
            ev += [e for _, e in hit]
            criteria.append(Text(uk=f"{uk} (дод. 19 розд. I п. 4)", en=en))

    root = root_name(p)
    depth = _layers(ctx.ownership.edges, ctx.ownership.unresolved, root)
    if ctx.client_ownership:
        depth = max(depth, _layers(ctx.client_ownership.edges, ctx.client_ownership.unresolved, root))
    if depth >= th["complex_structure_levels"]:
        found_uk.append(f"незвично складна структура: {depth} рівні(в) юросіб між клієнтом і КБВ")
        found_en.append(f"unusually complex structure: {depth} layers of legal entities between the client and its UBOs")
        criteria.append(Text(uk=f"незвично складна структура власності ({depth} рівні) (дод. 19 розд. I п. 4 пп. 3)",
                             en=f"unusually complex ownership structure ({depth} layers)"))
        ev.append(p.ownership_structure_note.evidence)

    new_client = Text(uk="новий клієнт банку — менше 3 місяців ділових відносин (дод. 19 розд. I п. 4 пп. 1); без балів",
                      en="new client of the bank — under 3 months of business relations (Annex 19 sec. I p. 4(1)); no points")
    if not found_uk:
        return Finding(Status.PASS, "Ознак складної чи непрозорої структури немає.",
                       "No signs of a complex or opaque structure.", criteria=[new_client])
    return Finding(Status.WARN, "; ".join(found_uk).capitalize() + ".", "; ".join(found_en).capitalize() + ".",
                   evs(*ev), [doc("Пояснення причин використання такої структури власності та/або реєстрації "
                                  "в цій юрисдикції (дод. 6 п. 4 пп. 3)",
                                  "Explanation of why this ownership structure and/or jurisdiction is used (Annex 6 p. 4(3))")],
                   criteria=[*criteria, new_client])
