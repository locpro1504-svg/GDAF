# Workflow Execution Rules
- Document ID: GDAF-WF-003
- Version: 0.1.1
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-GOV-002, GDAF-GOV-003, GDAF-GOV-004, GDAF-WF-001, GDAF-WF-002
- Date: 2026-12-19

## Before execution
Xác nhận Task ID/state, scope, acceptance criteria, dependencies, risk, Agent/Provider, permission, context package, sandbox path, output path, command allowlist và approval còn hiệu lực.

## Provider and handoff
Route theo năng lực, dữ liệu được phép, availability và cost. Free-tier limit/unavailability → PAUSE/QUEUE/RESUME; không tự chuyển sang dịch vụ trả phí. Claude Free handoff thủ công: GDAF chuẩn bị prompt/context, người dùng tự gửi/lấy kết quả, sau đó nhập lại. Ghi Provider/model nếu biết, context version, timestamps và output reference. Provider output là untrusted.

## Execution boundaries
AI chỉ đọc allowlist và chỉ ghi sandbox khi Task có P3 approval. Chỉ chạy command allowlist với working directory/timeout xác định. Không Administrator; không `.env`, secrets, browser profiles, credential data, system folders. Không ghi project main, merge, release hoặc sửa Governance. Mở rộng scope/quyền phải dừng và xin approval.

## Result intake
Raw output vào quarantine; không tự thực thi. Tạo manifest, diff, checksum nếu có, nguồn Provider. Kiểm tra secret, path traversal, unexpected/binary files và scope. Import artifact chỉ sau approval riêng. Validation fail → quarantine và failure branch.

## Review and test
Reviewer không tự approve output của mình. Review correctness, style, architecture, security, performance, compatibility, scope. Test plan liên kết acceptance criteria. Lưu command/version/environment, exit code, logs và artifacts. Thiếu evidence thì không VERIFIED.

## Pause, resume, escalation and closure
Khi pause, lưu lý do và resume condition. Resume phải kiểm tra policy/version, approval còn hiệu lực, context thay đổi. Security risk, scope conflict hoặc quyền không rõ → ESCALATE. Close Task sau khi ghi final state, artifact/evidence refs, decision và commit/PR nếu integrated.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history) | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.3-001 (Human Project Owner) | APPROVED |
