import pytest

from worker import core_release_approval as approval
from test_updater_release_approval import publisher, MAIN, PLATFORM


CORE = {"version": "2.1.0", "commit": "1"*40, "archive_sha256": "2"*64,
        "source_sha256": "3"*64, "asset_id": 7, "size": 1234, "approval_commit": MAIN}


@pytest.fixture
def contract(publisher):
    document, _, data, calls = publisher
    target = {key: CORE[key] for key in ("version","commit","archive_sha256","source_sha256")}
    row = {"target":target,"minimum_source":"2.0.0","minimum_updater":"1.1.0","protocol":1}
    data[approval.RAW+"/"+MAIN+"/releases/core-compatibility.json"] = {"format":1,"release":row}
    return row, document, data, calls


@pytest.mark.parametrize("installed", ["2.0.0","2.0.1","2.0.9"])
def test_direct_upgrade_and_skipped_versions(contract, installed):
    _,_,_,calls=contract
    plan=approval.compatible_update(CORE,installed,"1.1.0",PLATFORM)
    assert plan=={"core":CORE,"minimum_source":"2.0.0","minimum_updater":"1.1.0","updater":None}
    assert calls==[approval.RAW+"/"+MAIN+"/releases/core-compatibility.json"]


def test_only_required_replacement(contract):
    plan=approval.compatible_update(CORE,"2.0.0","1.0.0",PLATFORM)
    assert plan["updater"]["version"]=="1.1.0"
    assert plan["updater"]["approval_commit"]==CORE["approval_commit"]
    assert plan["updater"]["platform"]==PLATFORM


@pytest.mark.parametrize("installed", ["1.3.0","2.1.0","2.2.0"])
def test_unsupported_source_refused(contract,installed):
    with pytest.raises(ValueError,match="outside"):
        approval.compatible_update(CORE,installed,"1.1.0",PLATFORM)


@pytest.mark.parametrize("change", ["target","protocol","minimum_source","minimum_updater","empty","extra"])
def test_invalid_contract_refused(contract,change):
    row,_,data,_=contract
    if change=="target":row["target"]["source_sha256"]="f"*64
    elif change=="protocol":row["protocol"]=2
    elif change=="minimum_source":row["minimum_source"]="2.1.0"
    elif change=="minimum_updater":row["minimum_updater"]="latest"
    elif change=="empty":data[approval.RAW+"/"+MAIN+"/releases/core-compatibility.json"]["release"]=None
    else:row["command"]="sh"
    with pytest.raises(ValueError):
        approval.compatible_update(CORE,"2.0.0","1.1.0",PLATFORM)


def test_missing_required_updater(contract):
    _,document,_,_=contract
    document["release"]=None
    with pytest.raises(ValueError,match="not approved"):
        approval.compatible_update(CORE,"2.0.0","1.0.0",PLATFORM)


def test_changed_publisher_commit_refused(contract,monkeypatch):
    replacement=approval.resolve_updater("1.0.0",PLATFORM)
    monkeypatch.setattr(approval,"resolve_updater",lambda *a:{**replacement,"approval_commit":"0"*40})
    with pytest.raises(ValueError,match="not approved"):
        approval.compatible_update(CORE,"2.0.0","1.0.0",PLATFORM)
