# Representative large-region routing acceptance

Development only; follow [issue #124](https://github.com/ramseys1990/AfterGrid/issues/124). Pacific and Northeast have passed hosted native routing checks. Northeast source-only acquisition and actual Valhalla acceptance passed in [job 153803267723](https://github.com/ramseys1990/AfterGrid/actions/runs/49905283973/job/153803267723); packaged regression is separate.

## South: capacity gate before acquisition

Use a dedicated disposable Ubuntu/Debian VM, not an active AfterGrid appliance, a shared low-memory host, or a default 16 GiB hosted runner. Obtain operator approval for its allocation first. For the initial experiment require **32 GiB actually available memory** and **64 GiB available routing storage**, in addition to separately planned backup/restore capacity. Nominal 32 GiB provisioned RAM may not satisfy this conservative gate; allocate more if needed. These are starting test thresholds, not supported hardware minimums.

Create an empty fixture directory on the intended routing filesystem, then run:

```sh
python3 tests/routing_capacity_preflight.py /path/to/disposable-routing-fixture
```

The read-only command checks Linux MemAvailable, current cgroup v2 ancestor headroom and free filesystem space. Nonzero exit means stop. Unknown or inaccessible cgroup information is a refusal. The check neither downloads data nor builds a graph and does not authorize using a live system. Verify that the actual build container has the same or greater effective memory headroom and that retained data, staging and recovery have sufficient capacity; a host preflight does not prove the container allocation. Recheck immediately before acquisition/build. Other workloads and changes in free space can invalidate a pass.

## Native acceptance scope

- Resolve only the official US South index record. Re-read provider size, dated snapshot and checksum. Production currently refuses this region; do not increase its cap for testing. Any future exception must be bounded to that exact official record and a disposable test process.
- Reuse the accepted native downloader, publisher checksum and disconnected Osmium validation, then the existing Valhalla build/serve scripts. Use the existing native timeouts initially; if a timeout or resource limit fails, record that outcome rather than silently override it. Pull the reviewed image before transfer.
- Prepare a candidate while retaining a small active graph; verify the active route during the build. Record actual source bytes, transfer time, build duration, cgroup peak and limit, sampled filesystem high-water use, final graph size and both slots' integrity. Check explicit activation and rollback, insufficient-space refusal and interruption without changing production data.
- Verify driving, walking and cycling across a suitable state boundary within the official extract. Record actual outputs; disconnected verification remains mandatory.
- Verify one representative managed routing content snapshot with an exact-manifest full read and native Kopia restore into an isolated replacement environment, checking source/graph hashes and offline routes. Backup and restore storage is additional to the test's routing free-space threshold.
- Keep current production admission limits until measured evidence supports a conservative capacity envelope. Midwest/West do not require redundant full rehearsals if within that validated envelope. No universal memory-to-PBF multiplier or guaranteed storage requirement can be inferred from Pacific/Northeast alone.

Do not run this acceptance on a household appliance or treat a preflight pass as proof that South can be built successfully.
