# Integration, Rollback & Versioning Rules

- Document ID: GDAF-CC-004
- Version: 0.1.1
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-CC-001, GDAF-CC-003, GDAF-WF-002, GDAF-WF-004
- Date: 2026-12-19

## 1. Integration prerequisites
Before integration, verify:
- Task state is VERIFIED with linked test evidence.
- G7 integration approval is explicit for exact artifact/diff and target.
- Final diff matches the reviewed and tested artifact; no unreviewed edits occurred.
- Target branch/version and backup/rollback plan are recorded.
- Working tree is clean or all unrelated changes are safely isolated.

## 2. Human-only integration
Only the Human Project Owner or explicitly delegated human may perform merge, commit to protected main, tag, package, publish or release. AI may prepare instructions or summarize a diff but must not execute these actions.

## 3. Versioning and traceability
- Use the project's chosen versioning convention; do not impose semantic versioning where the project has not adopted it.
- Record commit hash, PR/change reference, target branch, artifact manifest, Task ID, Change ID, approver and timestamp.
- Governance documents use explicit document version and review record.
- Never rewrite history to hide a failed or superseded change.

## 4. Rollback
Each medium/high-risk change must define:
- Trigger conditions for rollback.
- Exact files/commit/version to restore.
- Backup location and integrity check.
- Human responsible for rollback.
- Post-rollback validation steps.

Rollback is a new auditable human-authorized change. Preserve failed artifacts and evidence for diagnosis; do not overwrite the audit record.

## 5. Post-integration
Run agreed smoke/regression checks, record results, update affected docs/registries, and close the Task only through P1.3 G8.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history) | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.4-001 (Human Project Owner) | APPROVED |
