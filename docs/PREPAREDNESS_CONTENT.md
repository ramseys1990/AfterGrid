# Preparedness Marketplace content expansion

Continue the six remaining collection themes together. The English archives below are present in the official Kiwix directories as of December 9, 2026. Listed sizes are approximate and not a storage promise. No new listings or native application changes are included in this review.

| Collection | Archive | Directory date (UTC) | Approximate size | Scope |
| --- | --- | --- | ---: | --- |
| household | `ready.gov_en_all_2026-10.zim` | 2026-10-15 | 1.9 GiB | FEMA Ready.gov; preparedness planning, not current warnings. Government-origin material; third-party rights must be preserved and reviewed. |
| household | `outdoors.stackexchange.com_en_all_2026-10.zim` | 2026-10-20 | 135 MiB | Community outdoor Q&A; not certified survival or rescue instructions. Optional alongside already published Knots. |
| homesteading | `gardening.stackexchange.com_en_all_2026-10.zim` | 2026-10-19 | 890 MiB | Gardening and landscaping Q&A; not a complete farming manual. |
| repair | `mechanics.stackexchange.com_en_all_2026-10.zim` | 2026-10-20 | 326 MiB | Vehicle maintenance Q&A; use official service information for safety-critical work. |
| medical reference | `wikipedia_en_medicine_mini_2026-10.zim` | 2026-10-12 | 166 MiB | General medical reference only. No emergency treatment endorsement; authoritative first-aid resource still needed. |
| power and water | `sustainability.stackexchange.com_en_all_2026-10.zim` | 2026-10-20 | 26 MiB | Sustainability Q&A; supplemental, not a safe water or electrical installation manual. |
| communications | `ham.stackexchange.com_en_all_2026-10.zim` | 2026-10-20 | 74 MiB | Amateur radio Q&A; verify local licensing and current regulations. |
| repair (optional review) | `ifixit_en_all_2025-12.zim` | 2025-12-23 | 3.3 GiB | Repair manuals; noncommercial license and larger-file acceptance require separate review before listing. |

Sources: [Kiwix Zimit directory](https://lb.download.kiwix.org/zim/zimit/), [Stack Exchange directory](https://lb.download.kiwix.org/zim/stack_exchange/), [Wikipedia directory](https://lb.download.kiwix.org/zim/wikipedia/), [iFixit directory](https://lb.download.kiwix.org/zim/ifixit/).

## Rights and scope

- Stack Exchange contributions have CC BY-SA 2.5, 3.0 or 4.0 terms depending on contribution date: [publisher licensing](https://stackoverflow.com/help/licensing). Preserve native author credits, revision links and applicable media terms. Do not claim Q&A is certified instruction or professionally reviewed. 
- Wikipedia text generally uses CC BY-SA 4.0 with separate media terms. Follow its [medical disclaimer](https://en.wikipedia.org/wiki/Wikipedia:Medical_disclaimer). List the medicine archive as general reference, not a treatment protocol or an emergency medical manual. The emergency medical collection still needs an appropriately licensed authoritative first-aid reference; investigate [Hesperian](https://en.hesperian.org/hhg/Where_There_Is_No_Doctor_Series) and other native-provider options. Do not list an entire MedlinePlus scrape as public domain: [NLM reuse policy](https://medlineplus.gov/about/using/usingcontent/) identifies restricted third-party material.
- Ready.gov: federal preparedness guidance, US-focused, no live alerts. [US government copyright guidance](https://www.usa.gov/government-copyright/) explains that government sites can include third-party material. Review archive rights and retained notices before listing. No implied agency endorsement.
- iFixit uses [CC BY-NC-SA](https://about.ifixit.com/Info/Licensing). Keep optional, verify the precise terms and distribution approach before listing, and do not relicense content as MIT. Native archive is substantially larger than prior tests.
- For off-grid power and water, supplement community sustainability Q&A with authoritative water and power resources when suitable licensed native archives are found; [Appropedia](https://www.appropedia.org/Homepage) is a candidate source, but an exact current archive is not verified. Do not label the first collection a complete technical manual.

## Acceptance

1. Run the existing official metadata probe for this batch, retain exact sizes and SHA-256. A failure for one source must not conceal results for the others. No archive bytes are downloaded by this step.
2. Review sources and exact versions; verify native download and readability in bounded batches. For significantly larger archives, measure storage and download behavior rather than assume the previous small-file envelope. No blanket increase in product limits.
3. Stage data-only package manifests and exact collection references in the existing Marketplace. Keep prior revisions and histories intact. Verify catalog compatibility and representative native collection admission; publish only reviewed entries.
4. Reuse representative backup/recovery and module lifecycle evidence under AGENTS.md. Repeat those tests only for changed mechanisms, formats, resource envelopes or relevant regressions, not routinely for each standard ZIM.

The initial scope is a useful starting collection per topic, not an exhaustive library. No extra download engine, custom importer, content service or new dependency.

## Metadata results and next checks

All eight official metadata records passed in [run 48320098922](https://github.com/ramseys1990/AfterGrid/actions/runs/48320098922). The native test now pins the seven candidates below to their verified exact archive identities. iFixit (3,570,695,757 bytes) remains metadata-only pending licensing and larger-file review.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `outdoors.stackexchange.com_en_all_2026-10.zim` | 141,820,374 | `73752057bd2253af6cf80c69caf0def158bcf378188f0fbc7ab8ed07bbbe9bc5` |
| `wikipedia_en_medicine_mini_2026-10.zim` | 174,350,854 | `c66f27274775870cec7e0c230c7e7626d367633b1f26c4a74499c249ddac0822` |
| `sustainability.stackexchange.com_en_all_2026-10.zim` | 27,687,333 | `1516f252827b1409b7b55c1a44671e7e59b857bf2bb3732f3af62c996e40412f` |
| `ham.stackexchange.com_en_all_2026-10.zim` | 77,108,284 | `cb8a0cd7ae0078279ace1cd2a05e60505aa2494c29e82dac1942bf4cd54fcf9c` |
| `gardening.stackexchange.com_en_all_2026-10.zim` | 933,097,375 | `8079b77ba40d830c31cdfa0e3f43a100e9d9488d856b10ffb3aca4e829594e6e` |
| `mechanics.stackexchange.com_en_all_2026-10.zim` | 341,672,133 | `3b8790dcde480f466d0d55fae23941cdb1f06ff464a77168f27110f98d8eb923` |
| `ready.gov_en_all_2026-10.zim` | 2,063,895,408 | `c88ce03db2a6dd855c1075d87abb6dceac678718e0dd3fa7912009469b9ca225` |

Use separate runner groups for smaller references, gardening/vehicle repair, and Ready.gov. Record elapsed time and free disk before/after acquisition (not peak staging usage or minimum hardware guarantees). Verify native indexing and actual offline HTML with the existing reader. Do not copy the library or run per-archive recovery again. Source rights and suitability gates remain separate; a successful read does not establish medical authority or licensing clearance. Native tests are pending.
