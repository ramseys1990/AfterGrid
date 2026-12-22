"""Curated region selection rules, independent of transfer or graph admission.

Input is the validated geographic catalog; no upstream requests or downloads.
Preset membership is an editable starting point, not a coverage assertion.
"""

PRESETS = {
    "southeast": ("Southeast", "AL AR FL GA KY LA MS NC SC TN VA WV"),
    "northeast": ("Northeast", "CT ME MA NH RI VT NJ NY PA"),
    "midwest": ("Midwest", "IL IN IA KS MI MN MO NE ND OH SD WI"),
    "pnw": ("Pacific Northwest", "WA OR ID"),
    "southwest": ("Southwest", "AZ NM NV UT"),
    "mountain-west": ("Mountain West", "CO ID MT NV UT WY"),
    "mid-atlantic": ("Mid-Atlantic", "DE DC MD NJ PA VA WV"),
    "carolinas-ga": ("Carolinas and Georgia", "NC SC GA"),
    "gulf-coast": ("Gulf Coast", "TX LA MS AL FL"),
    "great-lakes": ("Great Lakes", "IL IN MI MN NY OH PA WI"),
}

MAX_SELECTION = 32


def search_presets(presets, query):
    """Only exact group aliases/name matches; do not guess a place scope."""
    q=" ".join(query.casefold().replace("-"," ").split())
    if not q:return []
    return [p for p in presets if q in (
        p["id"].replace("-"," "),p["name"].casefold(),
        p["name"].casefold()+" pack",
        "pacific northwest" if p["id"]=="pnw" else p["id"].replace("-"," ")+" pack",
    )]


def resolve_preset(rows, key):
    """Resolve exact US subdivision codes; never guess a provider ID.

    Missing or ambiguous members are explicit, including in the limited
    built-in catalog. Combined provider extracts are not substituted here:
    their actual boundary/membership requires separate review.
    """
    if key not in PRESETS:
        raise ValueError("Unknown region preset")
    label, codes = PRESETS[key]
    members, missing, ambiguous = [], [], []
    for code in codes.split():
        matches = [
            row for row in rows
            if row["path"] and (
                "US-" + code in row["codes"] or (
                    code in row["codes"]
                    and row["id"] == code.lower()
                    and "United States" in row["hierarchy"]
                    and row["parent"] is None
                )
            )
        ]
        if len(matches) == 1:
            members.append(matches[0])
        elif not matches:
            missing.append(code)
        else:
            ambiguous.append(code)
    return {"id": key, "name": label, "members": members,
            "missing": missing, "ambiguous": ambiguous,
            "complete": not missing and not ambiguous}


def resolve_selection(rows, selected):
    """Deduplicate exact IDs and identify hierarchical/unknown overlap.

    Hierarchy is not a proof of spatial coverage (special combined extracts
    may overlap siblings). Preserve explicitly selected child IDs and report
    potential redundancy rather than silently changing requested coverage.
    """
    if (not isinstance(selected, list) or not 1 <= len(selected) <= MAX_SELECTION
            or any(not isinstance(i, str) or not i or len(i) > 160 for i in selected)):
        raise ValueError("Invalid region selection")
    by_id = {row["id"]: row for row in rows}
    ids = list(dict.fromkeys(selected))
    if any(i not in by_id or not by_id[i]["path"] for i in ids):
        raise ValueError("Region is unavailable")
    chosen = set(ids)
    nested = []
    for ident in ids:
        parent = by_id[ident]["parent"]
        seen = {ident}
        while parent in by_id:
            if parent in seen:
                raise ValueError("Invalid region hierarchy")
            seen.add(parent)
            if parent in chosen:
                nested.append({"parent": parent, "child": ident})
            parent = by_id[parent]["parent"]
    return {"regions": [by_id[i] for i in ids], "duplicates_removed": len(selected) - len(ids),
            "nested": nested, "overlap_unverified": len(ids) > 1,
            "requires_review": len(ids) > 1}


def admit_pack(rows, selected, geometry=None):
    """Never silently expand scope or transfer duplicate provider paths.

    Nested regions are potential redundancy, not proof of containment.
    Require an explicit narrower OR broader selection. For map extracts,
    identical or contained bounding rectangles at the same build/zoom
    would request redundant tile areas, so reject them before estimating.
    Partial overlap still needs an honest estimate including all bytes.
    """
    review=resolve_selection(rows,selected)
    regions=review["regions"]
    if review["nested"]:
        raise ValueError("Choose a broader region or its smaller regions, not both")
    if len({r["path"] for r in regions})!=len(regions):
        raise ValueError("Selected regions use the same provider extract; choose one")
    if geometry is not None:
        for i,row in enumerate(regions):
            a=geometry.get(row["id"],{}).get("bbox")
            if a is None:
                raise ValueError("A selected region has no saved boundary")
            for other in regions[i+1:]:
                b=geometry.get(other["id"],{}).get("bbox")
                if b is None:
                    raise ValueError("A selected region has no saved boundary")
                def contains(x,y):
                    return x[0]<=y[0] and x[1]<=y[1] and x[2]>=y[2] and x[3]>=y[3]
                if contains(a,b) or contains(b,a):
                    raise ValueError("One selected map extent contains another; choose the desired scope")
    return regions


def pack_options(rows, ident, resolved=None):
    """Reverse lookup by exact catalog ID, entirely from the saved catalog.

    Curated memberships are explicit. A downloadable ancestor is a broader
    provider candidate, not proof of polygon containment or an exact combined
    pack. Unrelated siblings and ambiguous codes are never inferred as packs.
    """
    by_id = {row["id"]: row for row in rows}
    if ident not in by_id:
        raise ValueError("Unknown geographic region")
    row = by_id[ident]
    presets = resolved if resolved is not None else [resolve_preset(rows,k) for k in PRESETS]
    groups = [p for p in presets if (p["id"] != "carolinas-ga" or p["complete"]) and any(m["id"] == ident for m in p["members"])]
    parents, seen = [], {ident}
    parent = row["parent"]
    while parent in by_id:
        if parent in seen or len(seen) > 16:
            raise ValueError("Invalid region hierarchy")
        seen.add(parent)
        candidate = by_id[parent]
        if candidate["path"]:
            parents.append(candidate)
        parent = candidate["parent"]
    return {"region": row, "individual": row if row["path"] else None,
            "presets": groups, "broader_regions": parents}
