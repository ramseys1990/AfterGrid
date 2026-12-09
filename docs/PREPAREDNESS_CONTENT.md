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

All eight official metadata records passed in [run 48320098922](https://github.com/ramseys1990/AfterGrid/actions/runs/48320098922). The native test now pins the seven candidates below to their verified exact archive identities. iFixit (3,570,695,757 bytes) was subsequently included in the native test below; listing remains subject to licensing and attribution review.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `outdoors.stackexchange.com_en_all_2026-10.zim` | 141,820,374 | `73752057bd2253af6cf80c69caf0def158bcf378188f0fbc7ab8ed07bbbe9bc5` |
| `wikipedia_en_medicine_mini_2026-10.zim` | 174,350,854 | `c66f27274775870cec7e0c230c7e7626d367633b1f26c4a74499c249ddac0822` |
| `sustainability.stackexchange.com_en_all_2026-10.zim` | 27,687,333 | `1516f252827b1409b7b55c1a44671e7e59b857bf2bb3732f3af62c996e40412f` |
| `ham.stackexchange.com_en_all_2026-10.zim` | 77,108,284 | `cb8a0cd7ae0078279ace1cd2a05e60505aa2494c29e82dac1942bf4cd54fcf9c` |
| `gardening.stackexchange.com_en_all_2026-10.zim` | 933,097,375 | `8079b77ba40d830c31cdfa0e3f43a100e9d9488d856b10ffb3aca4e829594e6e` |
| `mechanics.stackexchange.com_en_all_2026-10.zim` | 341,672,133 | `3b8790dcde480f466d0d55fae23941cdb1f06ff464a77168f27110f98d8eb923` |
| `ready.gov_en_all_2026-10.zim` | 2,063,895,408 | `c88ce03db2a6dd855c1075d87abb6dceac678718e0dd3fa7912009469b9ca225` |

Use separate runner groups for smaller references, gardening/vehicle repair, and Ready.gov. Record elapsed time and free disk before/after acquisition (not peak staging usage or minimum hardware guarantees). Verify native indexing and actual offline HTML with the existing reader. Do not copy the library or run per-archive recovery again. Source rights and suitability gates remain separate; a successful read does not establish medical authority or licensing clearance. Native results are recorded below.

## December 9 follow-up: expanded references

The six initial starter collections are published in [Marketplace #28](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/28). All seven original native archive checks passed in [run 48321763019](https://github.com/ramseys1990/AfterGrid/actions/runs/48321763019). [Staged collection acceptance](https://github.com/ramseys1990/AfterGrid/actions/runs/48329715636) passed all six plans and one representative acquisition; no full per-archive recovery claim.

- **iFixit:** [publisher licensing](https://about.ifixit.com/Info/Licensing) specifies CC BY-NC-SA 3.0, attribution, and share-alike. [Kiwix's own announcement](https://hub.kiwix.org/weblog/2022/8/turn-your-phone-into-encyclopedia-of-fixing-things/) explicitly distributes the offline archive, and its [preparedness bundle](https://get.kiwix.org/en/solutions/hotspots/content-bundles/preppers/) includes iFixit. A metadata-only listing linking to the native Kiwix download is a reasonable candidate for personal/noncommercial use, with the original license, author credits, links and safety notices preserved. Do not claim commercial permission, mirror or relicense bytes, or bundle it by default. The exact 3,570,695,757-byte archive (SHA-256 `9bb5f3408707fd0300c6ef47a425c3217187f144cd9154a928183816aa72eead`) passed native acquisition, exact-byte verification, indexing and offline article serving in [run 48331685935](https://github.com/ramseys1990/AfterGrid/actions/runs/48331685935/job/148401615903). The runner recorded 20.4 seconds for acquisition and free disk of 93,815,500,800 bytes before and 90,244,599,808 bytes after; these are runner observations, not minimum hardware or speed guarantees. Inspect retained attribution and license information before listing. The [December 2026 API announcement](https://www.ifixit.com/News/120847/announcing-api-upgrades-what-can-you-build-with-ifixit) concerns API access and commercial licensing; AfterGrid does not scrape or call that API.
- **Ready.gov:** [FEMA reuse policy](https://www.fema.gov/about/website-information) and [USAGov](https://www.usa.gov/government-copyright/) distinguish federal work from third-party content. Archive has passed native technical checks. Keep the rights question open for embedded restricted materials, retain attribution and avoid implied endorsement. No blanket public-domain declaration or mirror.
- **Medical:** Kiwix offers MedlinePlus, but [NLM reuse terms](https://medlineplus.gov/about/using/usingcontent/) restrict some material. The official Zimit directory also lists NHS medicines (September 2026); [NHS reuse conditions](https://www.nhs.uk/our-policies/terms-and-conditions/) include date/attribution and exclusions. Neither is a first-aid manual. [IFRC 2025 first aid guidelines](https://www.ifrc.org/document/ifrc-international-first-aid-resuscitation-and-education-guidelines-2025) are an authoritative candidate, but native archive and redistribution permissions remain unverified. Do not create a custom scraper or importer solely for this.
- **Water/power:** [Practical Action water and sanitation briefs](https://practicalaction.org/schools/technical-briefs-water-and-sanitation/) and related technical publications are candidates for practical reference. Confirm exact archive/source licensing and currency before listing. No verified native ZIM yet. Keep sustainability Q&A accurately labeled as supplementary.
