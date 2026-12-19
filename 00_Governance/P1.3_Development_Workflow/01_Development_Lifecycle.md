# GDAF Development Lifecycle
- Document ID: GDAF-WF-001
- Version: 0.1.1
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-GOV-001, GDAF-GOV-002, GDAF-GOV-003, GDAF-GOV-004
- Date: 2026-12-19

## Purpose
Quy định vòng đời phát triển dùng chung cho nhiều dự án GDAF.

## Lifecycle
1. Request Intake: tiếp nhận yêu cầu, requester, project.
2. Analyze: mục tiêu, scope, constraints, risks, dependencies.
3. Plan: phân rã Task, acceptance criteria, dependency.
4. Approve: Human Project Owner duyệt Task và quyền.
5. Prepare: context, prompt, workspace/sandbox, checklist.
6. Execute: thực hiện theo Agent, Provider và permission scope.
7. Handoff & Import: nhận output; phê duyệt riêng trước import.
8. Validate: manifest, allowlist, diff, integrity, policy.
9. Review: correctness, architecture, security, impact.
10. Test: test đã duyệt, log và evidence.
11. Integrate: chỉ người có thẩm quyền tích hợp.
12. Close & Learn: đóng Task, cập nhật tài liệu, ghi lessons.

## Workflow classes
- Planning/design: request → analysis → proposal → human review → approved documentation update.
- Code: task approval → sandbox → provider/manual handoff → import approval → validation → review → test approval → evidence → human integration.
- Debug: reproduce → evidence → root-cause hypothesis → approved fix Task → sandbox patch → validation/review/test.
- Documentation: scope → source selection → draft → consistency review → human approval → versioned update.
- Impact analysis: change request → dependency scan → impact report → decision.

## Universal rules
Không bỏ qua state/gate; không gộp review, test và integration approvals; free-tier unavailable thì pause/queue/resume; output ngoài là untrusted; mọi Task có ID, owner, scope, criteria, permission scope và evidence refs. Khi thiếu dữ liệu/quyền hoặc xung đột policy: BLOCK/ESCALATE.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history) | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.3-001 (Human Project Owner) | APPROVED |
