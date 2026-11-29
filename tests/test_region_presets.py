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
