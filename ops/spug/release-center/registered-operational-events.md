# Registered operational events

This contract retains explicitly approved, existing environment events.
Version 1 supports pending events with **no APPLY migrations**; version 2
supports completed inactive events alongside same-package verified migrations.
Neither version modifies, pauses, executes, or copies events. Ordinary releases
retain the full-schema equality requirement.

## Admission

Use `targets.<environment>.registeredOperationalEvents` only after an operator
has reviewed every event and its purpose. Bind `version` to
`registered-operational-events-v1`, `environment`, the exact candidate
`releaseTag`, an `approvalReference`, `databaseIdentitySha256`, a numeric-offset
`releaseNotAfter` timestamp, and an explicit `events` list of names and SHA256s.
The digest is SHA256 of UTF-8 `json.dumps(value, sort_keys=True)` using its
standard ASCII/spacing settings. Database identity is the inspector's complete
database name, server UUID, version, and case policy string.

Event digests cover `operational_event_metadata()` including executable body,
definer, SQL mode, schedule/timezone, status, preservation, prior execution,
creation/change timestamps, and connection/collation metadata. All observed
events must be registered exactly. Version 1 supports only pending ENABLED,
ONE TIME, PRESERVE events whose execution is after the release window. It does
not support recurring, executed, missing, or additional events.

The approved event inventory must exactly reconstruct the legacy full schema
event representation. Removing that inventory from a copy of the snapshot
must produce exactly the **same-package tested source schema**. No other
schema differences are permitted. The full target schema remains recorded and
verified throughout deployment and technical acceptance; the old test proof
and sealed package remain unchanged. Contract evidence is carried in runtime
workflow metadata and a private target receipt, never inserted into an old
package or old test result.

## Execution gates

### Completed events and migrations

`completed-operational-events-v2` is a separate reviewed registration for
DISABLED, ONE TIME, PRESERVE events with a recorded execution timestamp. It
requires every event's complete `metadata` and matching SHA256, plus
`verifiedSourceSchema`: the complete event-free schema observed on the tested
source environment after this same package's migrations. Its digest must match
the source technical acceptance proof. Do not reuse the previous release's
snapshot or silently convert an active registration.

The expected production schema is calculated by combining that exact tested
schema with the exact retained inactive event inventory. The production origin
and migration plan remain independently bound and rechecked before SQL. After
migrations and before either backend or public opening, the entire production
schema must equal this calculated result. Unknown, removed, edited or reenabled
events fail validation. Neither events nor test schemas are changed by this
contract. Its inactive events require no future execution window; version 1
retains all original pending-event and zero-migration restrictions.

The following window requirements apply to version 1:

- Before staging/deployment and again on the target before stopping writers,
  require the operation timeout (at least one hour) plus ten minutes to fit
  before `releaseNotAfter`. This is admission headroom, not a promise that an
  arbitrary failure will recover automatically.
- Recheck the exact event and full schema after stopping writers, after SQL,
  in technical acceptance, before normal backend opening and before public
  opening. Opening requires the original candidate-bound private receipt.
- An expired window, incomplete metadata, removed registration, changed event,
  unknown database, changed business schema or nonzero migration plan blocks
  the applicable action. Preserve original failure and recovery records.
- No global event-scheduler changes are performed. If the window cannot be
  respected, retain the original running service and obtain a separately
  reviewed plan. Never disable or delete an event merely to obtain equality.
- Registration is release-scoped. The event's later natural state transition
  must be reviewed before any later release; never silently update its digest.

## Installation and verification

The local executor imports `registered_operational_events.py`; the runtime
transport must ship the same module before the remote agent and inspector.
Install only committed, tested dependency-closed code into an idle executor,
with the existing atomic replacement, ACL, configuration and state preservation
gates. Keep the original complete runtime fingerprint when adopting the
explicitly reviewed origin through `register-targets`; never edit SQLite.

Run `test_registered_operational_events`,
`test_operational_event_workflow.OperationalEventWorkflowTest`,
`test_direct_release`, `test_database_contract_gate`, and affected runtime,
acceptance and recovery tests. Use real read-only MySQL metadata and the entire
SSH observation transport before installation. Unit fixtures are not evidence
of actual server publication or business acceptance.
