import pytest

from core.region_presets import PRESETS, resolve_preset, resolve_selection


def row(ident, codes=(), parent=None, path=True, hierarchy=()):
    return {"id": ident, "name": ident, "codes": list(codes), "parent": parent,
            "path": "/fixture" if path else None, "hierarchy": list(hierarchy)}


def test_pnw_uses_actual_catalog_ids_and_reports_missing():
    rows = [row("provider-wa", ["US-WA"]), row("or", ["OR"], hierarchy=["United States"]),
            row("unrelated-id", ["ID"]), row("unavailable", ["US-ID"], path=False)]
    result = resolve_preset(rows, "pnw")
    assert [r["id"] for r in result["members"]] == ["provider-wa", "or"]
    assert result["missing"] == ["ID"] and not result["complete"]
    rows.append(row("provider-id", ["US-ID"]))
    assert resolve_preset(rows, "pnw")["complete"]


def test_ambiguous_codes_are_not_silently_selected():
    rows = [row("one", ["US-WA"]), row("two", ["US-WA"])]
    result = resolve_preset(rows, "pnw")
    assert result["ambiguous"] == ["WA"]
    assert result["members"] == []
    assert not result["complete"]


def test_presets_have_unique_members():
    for key, (_, members) in PRESETS.items():
        codes = members.split()
        assert len(codes) == len(set(codes)), key


def test_selection_preserves_requested_scope_and_reports_overlap():
    rows = [row("parent"), row("child", parent="parent"), row("sibling")]
    result = resolve_selection(rows, ["child", "parent", "child", "sibling"])
    assert [r["id"] for r in result["regions"]] == ["child", "parent", "sibling"]
    assert result["duplicates_removed"] == 1
    assert result["nested"] == [{"parent": "parent", "child": "child"}]
    assert result["overlap_unverified"] and result["requires_review"]
    assert not resolve_selection(rows, ["child", "child"])["requires_review"]


@pytest.mark.parametrize("selected", [[], ["unknown"], ["unavailable"], "child", [None], ["child"] * 33])
def test_invalid_selections(selected):
    with pytest.raises(ValueError):
        resolve_selection([row("child"), row("unavailable", path=False)], selected)


def test_invalid_preset_and_cycle():
    with pytest.raises(ValueError):
        resolve_preset([], "unknown")
    with pytest.raises(ValueError):
        resolve_selection([row("a", parent="b"), row("b", parent="a")], ["a"])


def test_preset_api_requires_admin_and_explicit_review(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from core.app import create_app
    from core import geographic_index as g
    origin={"Origin":"http://testserver"}
    (tmp_path/"setup-token").write_text("token")
    rows=[row("one",["US-WA"]),row("two",["US-OR"]),row("three",["US-ID"])]
    monkeypatch.setattr(g,"seed_bundled",lambda db:False)
    monkeypatch.setattr(g,"fallback",lambda:rows)
    with TestClient(create_app(tmp_path)) as client:
        endpoint="/api/admin/geography"
        assert client.get(endpoint+"/presets").status_code==401
        assert client.post("/api/setup",json={"token":"token","username":"admin","password":"disposable test password"},headers=origin).status_code==201
        result=client.get(endpoint+"/presets").json()
        pnw=next(p for p in result["presets"] if p["id"]=="pnw")
        assert pnw["complete"] and len(pnw["members"])==3
        assert client.post(endpoint+"/selection",json={"regions":["one","two"]}).status_code==403
        result=client.post(endpoint+"/selection",json={"regions":["one","two","one"]},headers=origin).json()
        assert result["duplicates_removed"]==1 and result["overlap_unverified"]
        assert client.post(endpoint+"/selection",json={"regions":["unknown"]},headers=origin).status_code==400


def test_location_first_pack_lookup_uses_exact_membership():
    from core.region_presets import pack_options
    rows=[row("us",["US"]),row("provider-sc",["US-SC"],parent="us"),
          row("provider-ga",["US-GA"],parent="us"),row("unrelated",["SC"]),
          row("special-south",parent="us")]
    options=pack_options(rows,"provider-sc")
    assert options["individual"]["id"]=="provider-sc"
    assert [p["id"] for p in options["presets"]]==["southeast"]
    assert [m["id"] for m in options["presets"][0]["members"]]==["provider-ga","provider-sc"]
    assert not options["presets"][0]["complete"]
    assert [p["id"] for p in options["broader_regions"]]==["us"]
    assert not pack_options(rows,"unrelated")["presets"]
    rows.append(row("ambiguous-sc",["US-SC"]))
    assert not pack_options(rows,"provider-sc")["presets"]
    with pytest.raises(ValueError):pack_options(rows,"unknown")


def test_pack_discovery_api_is_local_and_admin_only(tmp_path,monkeypatch):
    from core import geographic_index as g
    from core.app import create_app
    from fastapi.testclient import TestClient
    rows=[row("us",["US"]),row("provider-sc",["US-SC"],parent="us")]
    monkeypatch.setattr(g,"seed_bundled",lambda db:False)
    monkeypatch.setattr(g,"fallback",lambda:rows)
    def forbidden(*args,**kwargs):raise AssertionError("Unexpected provider request")
    monkeypatch.setattr(g,"request_index",forbidden)
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        endpoint="/api/admin/geography"
        assert c.get(endpoint+"/packs",params={"id":"provider-sc"}).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers={"Origin":"http://testserver"}).status_code==201
        match=c.get(endpoint,params={"q":"US-SC"}).json()["regions"][0]
        assert match["pack_names"]==["Southeast"]
        assert match["broader_region_names"]==["us"]
        assert c.get(endpoint+"/packs",params={"id":"provider-sc"}).json()["presets"][0]["id"]=="southeast"
        assert c.get(endpoint+"/packs",params={"id":"unknown"}).status_code==400


def test_pack_admission_prevents_redundant_source_and_map_extent():
    from core.region_presets import admit_pack
    parent=row("parent")
    child={**row("child",parent="parent"),"path":"/child"}
    other={**row("other"),"path":"/other"}
    with pytest.raises(ValueError,match="broader"):
        admit_pack([parent,child,other],["parent","child"])
    alias={**row("alias"),"path":"/other"}
    with pytest.raises(ValueError,match="same provider"):
        admit_pack([other,alias],["other","alias"])
    geometry={"parent":{"bbox":[0,0,4,4]},"other":{"bbox":[1,1,2,2]}}
    with pytest.raises(ValueError,match="contains"):
        admit_pack([parent,other],["parent","other"],geometry)
    geometry["other"]["bbox"]=[3,3,5,5]
    assert [r["id"] for r in admit_pack([parent,other],["parent","other","parent"],geometry)]==["parent","other"]
    with pytest.raises(ValueError,match="no saved boundary"):
        admit_pack([parent,other],["parent","other"],{})


def test_preset_search_is_exact_and_local():
    from core.region_presets import search_presets
    presets=[resolve_preset([],k) for k in PRESETS]
    for query in ("PNW","Pacific Northwest","Pacific Northwest Pack"):
        assert [p["id"] for p in search_presets(presets,query)]==["pnw"]
    assert [p["id"] for p in search_presets(presets,"mid-atlantic")]==["mid-atlantic"]
    assert not search_presets(presets,"South Carolina")
    assert not search_presets(presets,"")
