# GDAF Code Change Control Policy

- Document ID: GDAF-CC-001
- Version: 0.1.1
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-GOV-001, GDAF-GOV-002, GDAF-GOV-003, GDAF-WF-002, GDAF-WF-004
- Date: 2026-12-19
- Applies to: All GDAF-managed projects

## 1. Purpose
Kiểm soát mọi thay đổi đối với source code, configuration, project assets và tài liệu có ảnh hưởng kỹ thuật. Tài liệu này bổ sung cho AI Governance (P1.2) và Development Workflow (P1.3), không thay thế các phê duyệt đã quy định ở đó.

## 2. Core principles
1. Human Project Owner giữ quyền quyết định cuối cùng.
2. AI không ghi trực tiếp vào working tree/branch chính hoặc tự merge/release.
3. Mọi thay đổi phải gắn Task ID, scope, approval, author/provider, manifest và evidence.
4. Thay đổi được chuẩn bị trong sandbox riêng; chỉ artifact được duyệt mới được đưa vào review workspace.
5. Không có approval record thì không có quyền import, test có tác động, integrate hoặc release.
6. Không xóa audit trail; sửa đổi được ghi thành revision/change mới.

## 3. Change classes
| Class | Examples | Minimum control |
|---|---|---|
| DOC | Markdown, design docs | Scope review, diff, human approval |
| CODE | Source code, scripts | Isolated branch/worktree or sandbox, diff, validation, review, tests |
| CONFIG | Project/build/runtime config | Impact analysis, backup, diff, validation, human approval |
| ASSET | Images, audio, models, scenes/resources | Manifest, format/size checks, preview, dependency review |
| GOV | Governance/policy/permission docs | Human Project Owner approval; AI may propose only |
| RELEASE | Version/tag/package/release | Human-only approval and execution |

## 4. Change lifecycle
Request → Task approved (P1.3 G1) → change plan → sandbox preparation → implementation → artifact manifest/diff → import approval (G3) → validation → review (G4) → test approval (G5) → verification decision (G6) → integration approval (G7) → human integration → audit/closure (G8).

## 5. Prohibited actions
AI must not: edit protected governance without explicit human authorization; write directly to main; commit/push/merge/tag/release; delete or overwrite files outside approved scope; run unapproved commands; change permissions or security controls; include secrets; claim tests passed without logs/evidence; approve or verify its own output; control the Claude Free interface or any provider UI by automation; elevate to Administrator privileges.

## 6. Exceptions
Emergency changes still require a human decision, a narrowly scoped record, backup/rollback plan, and retrospective evidence. No exception grants AI autonomous merge or release authority.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history); §5 bổ sung cấm tự approve/verify, điều khiển giao diện Claude Free, nâng quyền Administrator để khớp GOV-001/GOV-002 | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.4-001 (Human Project Owner) | APPROVED |
