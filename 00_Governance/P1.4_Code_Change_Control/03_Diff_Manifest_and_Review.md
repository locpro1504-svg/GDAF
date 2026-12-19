# Diff, Manifest & Review Standard

- Document ID: GDAF-CC-003
- Version: 0.1.2
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-CC-001, GDAF-WF-003
- Date: 2026-12-19

## 1. Required artifact manifest
Each handoff/import package must include:
- Related Task ID and Change ID.
- Source/provider and handoff date.
- List of added, modified, deleted, and renamed files.
- Relative path, file size, file type, and SHA-256 where available.
- Expected target path and declared scope.
- Validation status and known limitations.
- References to raw output, prompt/context version, and approvals.

Do not include credentials, `.env`, tokens, private keys, browser profile data, or unrelated repository content.

## 2. Diff requirements
- Diff must be generated against the approved baseline/commit.
- Review added, modified, deleted, renamed and binary files separately.
- Reject absolute paths, `..` traversal, unexpected symlinks, unexpected binaries, and files outside allowlist.
- A deletion or rename requires explicit scope and approval.
- Large/binary assets require preview or an appropriate content-specific inspection; text diff alone is insufficient.
- No diff or unknown baseline means review is blocked.
- Path traversal protection: normalize and validate every file path before reading, writing, copying or importing; reject any path traversal attempt, including any path that resolves outside the approved project or sandbox directory or that follows an unexpected symlink or redirect.
- Any path traversal violation rejects the import (`FAILED_VALIDATION → IMPORT_REJECTED`) and is recorded in the audit log. AI agents must not bypass these restrictions or modify the approved import boundaries.


## 3. Review checklist
- Does every changed file belong to the approved scope?
- Are changes traceable to acceptance criteria?
- Are secrets or personal data present?
- Are dependencies/licences and generated files understood?
- Are error handling, performance, compatibility and maintainability acceptable?
- Are tests and evidence linked?
- Are unrelated formatting/refactoring changes excluded?

## 4. Review outcomes
- APPROVED: all findings resolved; may proceed to test approval.
- REVISION_REQUIRED: specific findings and required corrections recorded.
- REJECTED: unsafe/out-of-scope/unacceptable change; quarantine package.
- BLOCKED: missing baseline, evidence, approval, or required information.

Review approval is not test approval, verification, or integration approval.

Review outcome là tập giá trị riêng, không phải Task State; ánh xạ sang state xem GDAF-WF-002 ("Ánh xạ Review outcome sang Task State").

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history); gộp mục Path Traversal vào §2 (bỏ trùng lặp, thêm normalize/resolve/audit); ghi chú ánh xạ Review outcome → Task State | REVIEW_REQUIRED |
| 0.1.2 | 2026-12-19 | Sửa lỗi hồi quy: giữ cụm "Path traversal protection" ở §2 để bộ kiểm thử Test-P1.4 nhận diện | REVIEW_REQUIRED |
| 0.1.2 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.4-001 (Human Project Owner) | APPROVED |
