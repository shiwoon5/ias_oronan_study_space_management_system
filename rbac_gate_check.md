# RBAC gate check evidence (G1-G8)

**System:** Study.Space  
**Evidence basis:** source and automated test files in this project. The assignment's official wording for G1-G8 was not provided; the gate names below are explicit project interpretations. If the instructor supplied a different gate checklist, map these results to that checklist before submission.

## Gate results

| Gate | Check and pass condition | Evidence in this project | Result |
|---|---|---|---|
| G1 | Complete role-permission matrix: Guest, Member (Student), Admin, and Auditor receive only the listed permissions. | `tests/test_authz_matrix.py::test_complete_role_permission_matrix`; permission seed in `data/schema.sql`. The test checks all 24 permission identifiers against each role. | Pass; included in fresh 48-test run on 2026-12-14. |
| G2 | Deny unauthenticated, inactive, and unknown-permission requests; record unknown permission denial. | `tests/test_authz_matrix.py::test_deactivated_user_and_unknown_permission_are_denied` and `::test_last_admin_cannot_be_removed_and_unauthenticated_is_denied`. | Pass; included in fresh 48-test run on 2026-12-14. |
| G3 | Enforce ownership boundaries for user check-ins and reservations; an unrelated member cannot read/check out/cancel another member's records. | `tests/test_authz_matrix.py::test_ownership_blocks_other_members`; service-level checks in `app/services/checkin_service.py` and `app/services/reservation_service.py`. | Pass; included in fresh 48-test run on 2026-12-14. |
| G4 | Preserve least privilege and separation of duties: Auditor is read-only and exclusive, and cannot resolve an incident it reported. | `tests/test_authz_matrix.py::test_auditor_can_read_but_not_write_and_admin_cannot_self_escalate`, `::test_auditor_role_is_exclusive`, and `::test_incident_reporter_cannot_resolve_own_report`. | Pass; included in fresh 48-test run on 2026-12-14. |
| G5 | Protect privileged account changes: prevent self-role escalation and removal/demotion of the last active Admin. | `tests/test_authz_matrix.py::test_auditor_can_read_but_not_write_and_admin_cannot_self_escalate`, `::test_last_admin_cannot_be_removed_and_unauthenticated_is_denied`; service guards in `app/services/user_service.py`. | Pass; included in fresh 48-test run on 2026-12-14. |
| G6 | Protect authentication and session lifecycle: reject invalid/tampered/expired tokens, apply login throttling/lockout, and revoke sessions on logout/deactivation. | `tests/test_auth.py` (generic login failures, lockout, expired lockout, token rejection); `tests/test_study_spaces.py::test_deactivating_a_user_closes_their_active_space_session`; `app/auth.py`. | Pass; included in fresh 48-test run on 2026-12-14. |
| G7 | Protect confidential data and make security-relevant access traceable: encrypt specified fields and incident narratives; detect audit edits/truncation. | `tests/test_crypto.py::test_incident_narrative_is_encrypted_at_rest_and_decrypts`; `tests/test_study_spaces.py::test_profile_private_fields_are_encrypted_at_rest`; `tests/test_audit.py` edit, truncation, and concurrency checks. | Pass; included in fresh 48-test run on 2026-12-14. |
| G8 | Preserve audit and recovery evidence: a backup restored to a separate database retains rows and a verifiable audit chain. | `tests/test_backup.py::test_backup_restore_to_separate_database_preserves_rows_and_hash`; `app/db.py::backup_database` and `restore_database`. | Test passes; a production backup schedule, protected backup storage, and timed recovery exercise have not been evidenced. |

## Overall disposition

The project test suite was run on 2026-12-14 with the project's virtual environment and project root added to `PYTHONPATH`: **48 passed**. The test report also records Bandit with no production-code findings and `pip-audit` with no known vulnerabilities from the existing scan outputs. These are automated project checks, not independent certification or an external penetration test.

## Evidence still required for final sign-off

- Replace the interpreted G1-G8 descriptions with the instructor's exact gate definitions, if available.
- Attach or identify the fresh test-run output and scanner outputs produced from the final submitted revision.
- Obtain reviewer/peer sign-off and record the reviewer, date, and findings. No peer-review record was supplied.
- Record any manual verification required by the rubric separately; automated tests do not prove deployment configuration, operational backup protection, or live UI behavior.
