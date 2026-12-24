"""Check the real fixed-origin catalog with the native core selectors.

Only the reviewed candidate ref is supplied explicitly before publication.
No upstream archive download or application lifecycle is repeated here:
existing native acquisition/recovery tests cover those unchanged mechanisms.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import marketplace as theme, marketplace_content as content
from core import marketplace_collections as collections
from core import content_index, collection_index

PRIOR = "c35bb83a4e637f7e4a53c9a8a947564b77ec2361"


def indexes(commit):
    theme.match(commit, theme.COMMIT)
    themes = theme.validate(theme.parse(theme.fetch(
        theme.RAW_BASE + commit + "/catalog/index.json", theme.MAX_BYTES)))
    _, data = content.retrieve(commit=commit)
    _, groups = collections.retrieve(commit=commit)
    return themes, data, groups


def check(commit):
    target = (Path(__file__).resolve().parents[1] / "core/VERSION").read_text().strip()
    versions = tuple(dict.fromkeys(("1.3.0", "2.0.0", "2.0.1", "2.0.2", target)))
    old_themes, old_data, old_groups = indexes(PRIOR)
    themes, data, groups = indexes(commit)
    theme.transition(old_themes, themes)
    content_index.transition(old_data, data)
    collection_index.transition(old_groups, groups)
    for old, new in zip((old_themes, old_data, old_groups), (themes, data, groups)):
        prior = {e["manifest"]["id"] for e in old["catalog"]["packages"]}
        current = {e["manifest"]["id"] for e in new["catalog"]["packages"]}
        assert prior <= current, "Existing Marketplace listing disappeared"

    for entry in themes["catalog"]["packages"]:
        m = entry["manifest"]
        for version in versions:
            assert theme.select_theme(themes, m["id"], m["version"],
                m["artifact"]["sha256"], version) == entry
        package = theme.download_theme(commit, entry)
        assert package["version"] == m["version"]
    for entry in data["catalog"]["packages"]:
        m = entry["manifest"]
        for version in versions:
            assert content.select(data, m["id"], m["version"],
                entry["manifest_sha256"], version) == entry
    for entry in groups["catalog"]["packages"]:
        m = entry["manifest"]
        optional = [item["id"] for item in m["items"] if not item["required"]]
        for version in versions:
            plan = collection_index.resolve(m, themes, data, version, optional)
            assert len(plan["items"]) == len(m["items"])
            assert len(collections.selected_entries(plan, themes, data)) == len(m["items"])
    print("Native Marketplace selection and collection resolution passed for", versions,
          len(themes["catalog"]["packages"]), "themes,",
          len(data["catalog"]["packages"]), "content packages,",
          len(groups["catalog"]["packages"]), "collections; exact theme bytes verified.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", help="Exact reviewed Marketplace commit; omit for actual main")
    args = parser.parse_args()
    check(args.candidate or theme.resolve_commit())
