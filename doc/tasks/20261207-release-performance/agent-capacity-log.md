# Capacity gate implementation

## Scope and status
Local isolated implementation only; no server access or live configuration changes. Worktree: `C:/SpugHandoff/release/performance-20261207`. Parent owns integration and commits. Status: implementation and targeted regression passed; ready for parent review/integration.

## Experience gates
- Trigger: release capacity contract refactor.
- Preflight check: preserve immutable package SHA, existing storage floors, recovery policy and post-stop capture checks; no budget inferred from database physical size or historical archives.
- Blocker: missing candidate identity, missing explicit checkpoint budget, unsupported image archive, insufficient same-device peak capacity.
- Verification: real disposable tar archives and pure phase/device budget tests; transport and deployment entry-point regression.
- Forbidden action: no backup-frequency changes, live writes, deletion, silent fallback or credential output.
- Evidence: this log and capacity tests. UTF-8 writes and explicit `python -B` execution.

## Design constraints
- Fallback/degradation/swallowed exceptions: no.
- Root cause and maintainability: yes; candidate facts and device budgets share one module.
- Temporary bypass: no.

## BDD
- Given free space passes old floors but cannot hold upload, expansion, image import and checkpoint, when candidate admission runs, then fail before upload or stopping writers.
- Given staging and Docker share a device, when budgeting, then sum allocations and retain the larger floor; separate devices are checked independently.
- Given a verified stage already contains the candidate, when checking before stop, then reserve only remaining checkpoint allocations and floors.
- Given checkpoint recovery without an explicit positive byte budget, when checking a candidate, then fail; a generic build diagnostic explicitly says it did not check a candidate.
- Given changed package identity, malformed sizes or unsupported image archive, when preparing capacity facts, then fail closed.
- Given space shrinks after staging, when deployment reaches writer shutdown, then recheck and reject before stopping writers.

## Configuration contract
`targets.<environment>.recoveryCheckpointBudgetBytes`: positive integer bytes reserved for the complete SQL dump, Redis/MinIO tar archives and recovery metadata. No default. Set from verified workload size plus documented growth/headroom. It is a reservation, not permission to exceed free space. Existing capture-time actual free-space checks remain mandatory; exceeding the budget must block before migration. External recovery only uses the already-authorized production policy and reserves zero local checkpoint bytes. This work does not authorize external recovery.

RED: Python 3.12.14 `-X utf8 -B -m unittest test_release_capacity` -> FAIL, expected missing release_capacity module. PATH python was WindowsApps stub; no test claim was made from that invocation.

RED (entry-point contract): candidate stage without capacity previously created its directory then raised KeyError; Runtime lacked capacity_policy. The new test failed on both before implementation.

GREEN / REGRESSION: `C:/Users/D01021/Documents/spug-handoff-work-20261030/runtime/Python312-3.12.14/python.exe -X utf8 -B -m unittest test_release_capacity test_runtime_storage test_release_precheck test_intruoyi_archive test_intruoyi_runtime test_direct_release test_database_contract_gate test_route_snapshot_handler` -> 128 tests PASS, 4.093 seconds. Existing unrelated deployment-unit fixtures now explicitly isolate the new capacity/recovery-budget gates; the new capacity suite exercises real disposable nested tar archives and the actual deploy entry point up to its capacity rejection, confirming no writer stop, recovery capture or application-before-stop evidence write.

## Implemented contract and limits
- Facts derive only from release.tar and nested Docker save layers, including compressed layers. They bind package identity, archive SHA and manifest SHA supplied by the existing validated package boundary. No additional whole-package hashing is performed. The header traversal is required to distinguish compressed from expanded layers; compressed layers are decompressed while scanning.
- Conservative allocation model: 4096-byte blocks plus metadata allowances, two copies of expanded image layers plus image archive import scratch, original archive, extracted package and configured checkpoint reservation. Filesystems whose allocation unit exceeds the model are rejected. Same `st_dev` allocations combine, with the larger of existing safety floors; separate devices are checked independently. This is a conservative reservation, not an exact filesystem-specific allocation guarantee.
- Generic build precheck returns scope=generic-only and candidateChecked=false. Candidate-specific missing facts/budget are a failure. Mutating stage entry points reject legacy requests without candidate facts before mkdir/extraction. Existing verified stage receipts remain unchanged and can be reused read-only after package/image verification plus the new capacity check.
- Remote verify-stage recalculates header facts from the uploaded original archive before extraction; mismatches reject before extraction or docker load. Immediately before writer shutdown, deployment recalculates staged facts and remaining capacity. After checkpoint capture, recovery-prefixed regular artifacts are measured against the explicit budget before any migration; existing capture-time and post-capture actual free-space checks remain.
- Recovery preflight uses an explicit operator-maintained bound; it does not infer a SQL dump bound from table physical sizes. A workload that outgrows that bound can still fail during capture, preserving existing failure/closed-writer behavior. No budget allows migration after overrun or waives actual free-space checks.
- Configuration transport verified in a real isolated Python process: the actual Runtime.call-generated SSH program loads release_capacity, validates candidate identity, and retains configured `targets.test.recoveryCheckpointBudgetBytes=34359738368` in the remote payload. The SSH network itself is not contacted.

## Deployment configuration template (not applied by this agent)
```json
{"targets":{"test":{"recoveryCheckpointBudgetBytes":34359738368}}}
```
32 GiB = 34,359,738,368 bytes. Set only where supported by separately recorded workload evidence and growth allowance. Production external mode requires no new checkpoint field and retains its existing explicit authorization. Backup checkpoint needs its own documented bound; do not copy a test estimate and describe it as verified backup evidence. Missing/nonpositive/bool/string budgets block checkpoint candidates. Over-budget results require updated evidence and a reviewed bound or additional storage, never silent budget growth or skipping recovery.

## File ownership
Added release_capacity.py and test_release_capacity.py. Modified intruoyi_runtime.py, intruoyi_runtime_agent.py, release_precheck.py and their directly affected archive/storage/precheck/deployment contract tests. No shared experience docs, live configuration, server data, branch commits or lifecycle cleanup modified by this agent. Parent owns the shared documentation updates, final full-suite regression, installation and closeout.
