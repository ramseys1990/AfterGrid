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

## December 9: next content review

The published catalog has 11 knowledge/education archives, one map preset and eight collections. Build on those collections rather than add another content system. Keep a compact recommended selection and optional larger references; do not automatically download every item. Existing required/optional collection members, the native library, Kolibri and Notes are sufficient. The following are candidates, not approved listings.

| Collection | Next useful references | Source quality and limitations |
| --- | --- | --- |
| Household preparedness and disaster recovery | Ready.gov (already byte/read verified), CDC emergency water and food guidance, NWS hazard preparedness; Kiwix post-disaster library | Agency guidance first; official material may contain third-party works. Mixed-document ZIM needs per-document provenance and terms. Not live alerts. |
| Medical reference | NHS Medicines A to Z, MedlinePlus, Hesperian first aid, IFRC first-aid guidelines; optional full WikiMed | Keep the current compact WikiMed. Medication references are not first-aid training or treatment protocols. Check date, jurisdiction, reuse exclusions and exact archive coverage. |
| Homesteading, food and agriculture | Based.Cooking, cooking Q&A, USDA Complete Guide to Home Canning, local land-grant extension, food preparation library | Prefer the USDA/extension for preservation safety; ordinary recipes and historical manuals are not tested canning instructions. Use one recipe reference rather than duplicate forks. |
| Power, water, sanitation and shelter | CDC drinking-water guidance, Appropedia, CD3WD appropriate technology, Hundred Rabbits, DOE solar operation/maintenance | Appropedia defaults to CC BY-SA 4.0 except noted material; current official archive not yet confirmed. CD3WD and mixed PDF packs need document-level rights and currency review. Hundred Rabbits is field experience, not electrical or water safety certification; CC BY-NC-SA 4.0. |
| Mechanical and home repair | Existing vehicle Q&A, iFixit (already byte/read verified), woodworking and home improvement Q&A; owner-provided equipment manuals | Retain source attribution and manufacturer safety limitations. iFixit optional noncommercial use only pending final attribution review. |
| Emergency communications | Existing amateur radio Q&A, CISA PACE guidance, NOAA Weather Radio, official radio/device documentation | Use current local licensing rules; do not present a static archive as live frequencies, forecasts or emergency dispatch. Keep household PACE records in core. |
| Education and reference | Existing science mini archives, Milne Open Textbooks, Wikibooks, Simple English Wikipedia, optional full encyclopedia and native Kolibri channels | Prefer age-appropriate courses in Kolibri. Milne has peer-reviewed open textbooks with title-specific terms; verify archived books and links. Avoid requiring large overlapping editions. |
| Computing and practical technology | MDN Web Docs, official Python/Linux documentation, basic networking and electronics reference | Documentation and community Q&A, not a requirement for ordinary appliance use. Verify licenses for specific documentation and examples. |

Publisher references for the independent source review:

- [CDC emergency water](https://www.cdc.gov/water-emergency/about/), [CDC food safety after emergencies](https://www.cdc.gov/food-safety/foods/keep-food-safe-after-emergency.html), [NWS preparedness](https://www.weather.gov/safety/preparedness), [FEMA Ready.gov](https://www.ready.gov/).
- [Hesperian downloadable health materials](https://languages.hesperian.org/pages/en/pdf.html), [IFRC first aid guidelines](https://www.ifrc.org/document/ifrc-international-first-aid-resuscitation-and-education-guidelines-2025), [NHS terms](https://www.nhs.uk/our-policies/terms-and-conditions/), [MedlinePlus reuse conditions](https://medlineplus.gov/about/using/usingcontent/).
- [USDA canning guide](https://nchfp.uga.edu/resources/category/usda-guide), [Based.Cooking publisher repository and public-domain statement](https://github.com/LukeSmithxyz/based.cooking), [Appropedia documentation terms](https://www.appropedia.org/Appropedia:Intellectual_property/Documentation_licenses), [Hundred Rabbits content license](https://github.com/hundredrabbits/100r.co/blob/main/LICENSE.by-nc-sa-4.0.md), [DOE PV maintenance](https://www.energy.gov/cmei/femp/life-cycle-photovoltaic-systems-operate-and-maintain-existing-photovoltaic-system).
- [CISA PACE reference](https://www.cisa.gov/sites/default/files/2025-02/Updated_PACE_Flyer_022025.pdf), [Milne Open Textbooks](https://milneopentextbooks.org/), [Kolibri native channels](https://kolibri-studio.readthedocs.io/en/latest/kolibri_channels.html), [MDN licensing](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Attrib_copyright_license).

### First metadata batch

The official [Kiwix Zimit directory](https://lb.download.kiwix.org/zim/zimit/) lists Based.Cooking (Nov 2026, 22 MiB), NHS medicines (Sep 2026b, 15 MiB), Hundred Rabbits (Nov 2026, 169 MiB), CD3WD (Nov 2026, 546 MiB), Milne Open Textbooks (Nov 2026, 1.5 GiB) and MDN (Nov 2026, 560 MiB). Check these and candidate cooking, woodworking and DIY Stack Exchange archives through the existing metadata probe. The latter candidate filenames still require confirmation. Metadata review is not a licensing decision or native download test. Exact bytes, SHA-256 and date come from official metadata/directory evidence, never approximate size estimates or a third-party catalog. Mixed-source medical, water, food and post-disaster PDF libraries are held for rights/provenance review; do not publish them on the basis of availability alone.

### AfterGrid-authored practical material

Develop short, printable, plain-language household checklists: first 24 hours, outage and evacuation checklist, household roles and meeting points, PACE exercise, emergency supply rotation, seasonal garden planning, equipment maintenance and manual inventory, and an offline library readiness checklist. Build on existing core PACE, Grocy, Homebox, Notes and offline help rather than add a new app or duplicate household data. Use blank examples; never bundle private household information. For safety-critical subjects, point to named publisher guidance and dates; don't create unreviewed medical, electrical, or canning procedures. Start with Markdown/print-friendly documents that can be kept in native Notes. If a good official ZIM is unavailable, use existing native document attachments or separately request a maintained upstream archive. Don't create a new scraper, package format or PDF service just for these sources. Original checklists can be openly licensed after review; third-party material retains its own terms.

Next: review the metadata evidence and publisher terms, then batch real native downloads/offline reading for cleared candidates. Stage immutable metadata and updated collections only after that. Reuse representative recovery evidence. No production code or catalog change in this review.

### Expansion metadata and first native batch

All nine exact metalinks passed [metadata run 48421301289](https://github.com/ramseys1990/AfterGrid/actions/runs/48421301289/job/148722982848). Combined archive size: 5,437,237,830 bytes (5.06 GiB), not peak storage. See the candidate script for exact paths.

| Candidate | Bytes | SHA-256 |
| --- | ---: | --- |
| Based.Cooking | 23023253 | `54f071a598988c7a548ee57854391ad4bb283ca1d78b5a79455ceaec7274725a` |
| NHS Medicines | 15322705 | `349f7bc833aa1cfedd1cdd10fbb9ae575aac63b22e17639bfaee6568b6668b62` |
| Hundred Rabbits | 177612817 | `9e67d457c87ad2b7e3da62136d12877d7b59261b252e0d9fe9b717f55be8f921` |
| CD3WD | 572637480 | `17043a699b43dac79b8a3887c99e67cc754d97cfa8df887c2a746bd0c64ed53c` |
| Milne Open Textbooks | 1630353553 | `035c3ca2c0763fe689e8e7b50c6aa833bff4a9877ecab81dd00ada3fa0703e09` |
| MDN | 587508281 | `f129084fd06c56de9ff77b0a4270fe3e4364c197beabb521aacb1285eb0521f9` |
| Cooking Q&A | 238098128 | `b5dc3a79b681be1afea32dd65e837c604e7dd7072f51622414a7a1d61fc52541` |
| Woodworking Q&A | 106657287 | `2ba925d1028f9442c153569701868b5b7abc6dbb2551c620680a92be9272b062` |
| Home Improvement Q&A | 2086024326 | `df795a094698282164ddee422814f88bf84841a2413c89ac23401efd71f22731` |

First native batch: Based.Cooking (publisher declares its content public domain: [license](https://github.com/LukeSmithxyz/based.cooking/blob/master/LICENSE.md)); three Stack Exchange Q&A archives (applicable [contribution licenses](https://stackoverflow.com/help/licensing), retain credits and separate media terms); MDN (documentation CC BY-SA, code samples and older examples subject to [MDN terms](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Attrib_copyright_license)). Metadata-only listings will link to official Kiwix acquisition, preserve notices, and distinguish cooking from tested canning procedures, community repair advice from manufacturer requirements, and general web documentation from AfterGrid administration. Native smoke acquires and verifies exact bytes and reads each indexed archive without external networking. No per-archive recovery repetition.

Hold NHS until the archive's retained date, [OGL attribution and excluded content](https://www.nhs.uk/our-policies/terms-and-conditions/) are reviewed, including [reuse exclusions](https://www.nhs.uk/our-policies/terms-and-conditions/content-not-licensed-for-re-use/). UK medication information is not universal treatment guidance. Hold Milne until title coverage and mixed title-specific licenses (including noncommercial titles) are verified; [example](https://milneopentextbooks.org/interpersonal-communication-a-mindful-2nd/). Hold Hundred Rabbits and CD3WD for exact scope and rights review, not simply because they have a valid metalink. No new native test is needed for the already verified iFixit and Ready.gov bytes unless their identity changes; their rights reviews remain separate.

### December 9: publication and rights decisions

Marketplace [#30](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/30) and [#31](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/31) are merged. The five expansion archives passed [native offline reading](https://github.com/ramseys1990/AfterGrid/actions/runs/48425686632); catalog now has 17 content packages (including a map preset) and 10 collections. No core release or duplicate recovery test is needed.

- iFixit: publisher [terms](https://about.ifixit.com/Info/Licensing) explicitly allow attributed noncommercial use under CC BY-NC-SA 3.0; Kiwix [offers the original offline archive](https://hub.kiwix.org/weblog/2022/08/turn-your-phone-into-encyclopedia-of-fixing-things/). Metadata-only opt-in listing is a strong candidate. Confirm retained credit, license and source links from the actual pinned archive before publication; prior native smoke confirms reading but not those notices. Do not mirror or imply commercial permission.
- NHS: section 3.6 of the [current terms](https://www.nhs.uk/our-policies/terms-and-conditions/) distinguishes a dated, unchanged copy from refreshed/adapted content, specifies attribution for each use and a prominent OGL notice; section 3.5 excludes third-party material. Offline archives are not automatically prohibited, but precise retained date, attribution, exclusions and any adaptations remain unverified. Do not introduce a mandatory refresh service. Hold this listing until evidence or permission is available.
- Ready.gov: keep its native-tested archive on hold until retained rights and third-party notices can be reviewed. Link the original official household resources in the meantime.
- For water and food preservation, use the publisher references in the [Field Guide](FIELD_GUIDE.md) as the first small, useful step. No verified official ZIM for these specific resources yet; native Notes attachments remain sufficient for permitted individual copies. No scraper or new document module.

The first original Field Guide is supplied as a standalone printable Markdown document. It covers household planning and readiness rather than unreviewed clinical or technical instructions. It is not installed automatically or exposed through a new core UI. A later offline Help link or bundled copy can be considered after reviewing actual usability.

### Focused archive notice review

[iFixit's own offline archive announcement](https://www.ifixit.com/News/64006/download-every-ifixit-guide-for-free) explicitly describes Kiwix downloads for all supported languages. Its [content license](https://about.ifixit.com/Info/Licensing) permits attributed noncommercial use and its [terms](https://www.ifixit.com/Info/Terms_of_Use) distinguish API access and reuse. This supports an optional metadata-only link to Kiwix, not commercial permission or mirroring. The remaining check concerns retained article credits and original notices in the exact archive. The native review now samples a small number of local HTML pages for attribution, source links and license/date indicators; this is not a license-compliance oracle. Reacquire only iFixit for the new evidence (the old disposable fixture was removed) and NHS for its first native acceptance. No recovery or prior expansion re-run is needed. Review actual sampled results before listing either.

For authoritative small documents, CDC explicitly offers downloadable [safe-water factsheets](https://www.cdc.gov/water-emergency/communication-resources/) for use and sharing, including its [2022 public-domain emergency water handout](https://stacks.cdc.gov/view/cdc/128149). The National Center for Home Food Preservation provides the [USDA Complete Guide to Home Canning, 2015 revision](https://nchfp.uga.edu/resources/entry/about-the-usda-guide-to-home-canning-2015-revision) and individual guides in [its download collection](https://nchfp.uga.edu/resources/category/usda-guide). Use current publisher guidance and preserve original notices; prefer these to generic canning advice. Both are linked in the Field Guide and can be saved as individual native Notes attachments without changing the Marketplace content contract. No native archive identified for these specific publications; no automatic download or claimed bundled PDF.

### Archive review results and publication — December 9

[Native review run 48439755835](https://github.com/ramseys1990/AfterGrid/actions/runs/48439755835) passed exact-byte acquisition, indexing and disconnected HTML reading for both archives. The initial notice sampler assumed the OPDS link was already an article URL; it was corrected to use the resolved local reader path. No production code changed.

- iFixit: [sample job](https://github.com/ramseys1990/AfterGrid/actions/runs/48439755835/job/148787978127) found Creative Commons markers on all 12 sampled pages and Written By labels on the ten sampled guides (one marked deleted). Direct license/publisher hyperlinks were not detected by the sampler. The publisher explicitly offers the original Kiwix archive, and the listing includes original publisher/source/license links and a noncommercial-only restriction. [Marketplace #32](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/32) merged after source checks passed. The published catalog is now revision 10 (18 content packages including the map preset); collection catalog revision 8 (10 collections). iFixit is optional in Mechanical & Home Repair. No archive mirroring, claim of comprehensive rights review or core release.
- NHS: [sample job](https://github.com/ramseys1990/AfterGrid/actions/runs/48439755835/job/148787978596) found Crown Copyright metadata, original publisher links and date/review indicators, but no explicit Open Government Licence marker or link in the 12 sampled pages. Keep NHS unlisted until the publisher's conditions and exclusions are resolved; no need to download it again unless the archive changes or new evidence requires it. Ready.gov, CD3WD, Hundred Rabbits and Milne retain their separate pending rights/scope reviews.

### Small authoritative documents for household use

Use the Field Guide's direct publisher download references for CDC emergency water and outage food safety, USDA's printable 2015 canning guides, and IFRC's 2025 edition first-aid guidelines (posted March 18, 2026). CDC Stacks expressly marks the selected water and food factsheets public domain. USDA's publisher page offers a free printable edition; IFRC's public download does not itself establish redistribution permission. These are individual user-saved documents, not Marketplace packages. Keep dates and notices, prefer current publisher corrections, and do not describe these links as bundled content or live advice. Existing Notes attachments or a local folder are enough; no new import type, downloader or service is needed for this first set.

## December 14 — broad offline reference candidates

[Metadata run 49210238924](https://github.com/ramseys1990/AfterGrid/actions/runs/49210238924/job/151388012508) passed both official metalink lookups. These are optional additions, not dependencies of the starter collections.

| Archive | Exact bytes | SHA-256 |
| --- | ---: | --- |
| `wikibooks_en_all_nopic_2026-10.zim` | 3,544,612,812 | `bda3410005656daeb523c81774e151b750cd5a8828f081ded0848cd7fdccba7c` |
| `wikipedia_en_all_mini_2026-09.zim` | 14,386,799,064 | `350d8956ee3d7abe2839c464c3a983f93d6934a16c7f04b10715b49439dfd349` |

Directory dates and archive types were reviewed in #299. Wikibooks is the first native test (about 3.30 GiB, no illustrations). Wikipedia Mini contains article introductions, not full Wikipedia; defer its much larger 13.40 GiB native acquisition until the storage and runner-time budget is reviewed separately. Keep the existing smaller subject-specific references available. See [Wikimedia terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use) for attribution and separate media rights. No new catalog entry, backup mechanism, or publication approval. The Ready.gov notice review remains separate in #298.

Wikibooks native acceptance passed in [run 49432748334](https://github.com/ramseys1990/AfterGrid/actions/runs/49432748334/job/152161779073): exact bytes and SHA-256, native indexing and disconnected HTML reading. The runner measured 896.4 seconds for acquisition and indexing, with free space changing from 93,814,964,224 to 90,272,182,272 bytes. This is a runner observation, not a download-speed guarantee or peak storage requirement. No individual Kopia recovery was performed.

Ready.gov's [focused notice sample](https://github.com/ramseys1990/AfterGrid/actions/runs/49207660455/job/151379718794) passed; all twelve pages retained FEMA policy links, date markers and non-endorsement language. Nine were translated versions of the power-outage page, and no explicit license marker was detected. Retain the sampler and the existing manual test group, but leave the archive unlisted pending rights clarification. Do not repeat this sample without new evidence needs.

## December 14 — large reference acceptance budget

Wikibooks is published in [Marketplace revision 12](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/37). The source checks validated the new catalog with the published v2.0.0 selector and compatibility ranges for 1.3.0 and 2.0.0. Existing collection membership is unchanged.

Wikipedia Mini is 14,386,799,064 bytes (13.40 GiB). The observed Wikibooks throughput would imply roughly 61 minutes for this archive if conditions were comparable, but mirror performance can vary substantially. Use one native test group with a 90-minute acquisition deadline and a 100-minute runner limit. Require 20 GiB free after building the test image; this is a runner guard, not a new appliance storage minimum. Verify the official metalink and exact bytes, native indexing and disconnected HTML using the existing download manager and reader. Keep the large group separate from the ordinary manual matrix. No backup rehearsal or archive copies are required for this unchanged acquisition mechanism; no runtime limits change. Hold publication until native evidence and source review are complete. If the runner cannot complete the download within the bounded budget, retain the result and revisit on the acceptance appliance rather than repeatedly retrying the same expensive test.
