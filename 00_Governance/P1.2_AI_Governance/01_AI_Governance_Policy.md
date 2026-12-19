# AI Governance Policy
| Field | Value |
|---|---|
| Document ID | GDAF-GOV-002 |
| Version | 0.1.1 |
| Status | APPROVED |
| Owner | Human Project Owner |
| Depends on | GDAF-GOV-001 v0.1.1 |
| Date | 2026-12-19 |

## 1. Purpose
Quy định cách GDAF lựa chọn, điều phối và kiểm soát AI Provider, Agent logic, công cụ và kết quả AI. Áp dụng cho GDAF Core và mọi dự án sử dụng GDAF.

## 2. Mandatory principles
1. Human authority: con người giữ quyền phê duyệt cuối cùng.
2. Least privilege: chỉ cấp quyền tối thiểu cần thiết cho Task.
3. Explicit approval: hành động ghi/import cần phê duyệt rõ ràng.
4. No self-approval: AI không được phê duyệt kết quả do chính nó tạo ra.
5. Traceability: handoff, import, review, validation và decision phải gắn Task ID.
6. Sandboxed execution: code AI tạo/sửa chỉ được chuẩn bị trong sandbox.
7. Fail closed: quyền không rõ hoặc validation lỗi thì dừng.
8. Provider neutrality: chính sách áp dụng bất kể Provider/model.
9. Free-first: không giả định hạn mức miễn phí vô hạn; hỗ trợ queue, pause và manual handoff.

## 3. Roles
- Human Project Owner: quyết định phạm vi, quyền, ngoại lệ và tích hợp.
- Orchestrator: phân loại yêu cầu, lập kế hoạch, kiểm tra quyền và theo dõi trạng thái.
- Agent logic: phân tích/tạo đề xuất trong phạm vi Task.
- Provider/model: xử lý đầu vào và tạo đầu ra; không tự có quyền filesystem/repository.
- Validator/Reviewer: đánh giá theo tiêu chí và bằng chứng; không thay thế phê duyệt.
- Execution tool: chỉ chạy lệnh allowlist trong sandbox.
Agent là vai trò logic, không bắt buộc là model riêng. Provider không tự quyết định quyền Agent.

## 4. Prohibited actions
AI không được tự phê duyệt; ghi trực tiếp vào project chính; merge main; release; tự đặt VERIFIED khi thiếu evidence; đọc/in/truyền secrets; tự thay policy, permission matrix hoặc allowlist; tự điều khiển giao diện Claude Free; chạy lệnh hệ thống tùy ý; nâng quyền Administrator hoặc sửa thiết lập bảo mật.

## 5. Task authorization
1. Tạo Task ID, mục tiêu, phạm vi và acceptance criteria.
2. Orchestrator xác định Agent, Provider, dữ liệu và công cụ.
3. Permission matrix xác định quyền tối đa.
4. Yêu cầu Human Project Owner phê duyệt khi cần quyền có kiểm soát/ghi.
5. Ghi quyết định và scope vào Task.
6. Thực thi trong sandbox.
7. Kiểm tra output, diff và evidence.
8. Chuyển người có thẩm quyền quyết định import/tích hợp.
Một lần phê duyệt không mặc nhiên áp dụng cho Task khác.

## 6. Claude Bridge and free providers
Claude Free dùng thủ công: GDAF chuẩn bị prompt/context, người dùng tự gửi và lấy kết quả, sau đó nhập lại. Không bot điều khiển browser/UI, không tự đăng nhập. Khi hết hạn mức, hỗ trợ pause/queue/resume.

## 7. Incident handling
Khi output chứa secret, lệnh ngoài allowlist hoặc yêu cầu vượt quyền: dừng; không import/thực thi; cách ly artifact; ghi Task ID và loại vi phạm (không ghi secret); báo Human Project Owner.

## 8. Effectiveness
Chỉ có hiệu lực sau Human Project Owner approval. Ngoại lệ cần lý do, scope, thời hạn, mitigation và phê duyệt riêng.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata; §4 bổ sung 'tự thay policy' để khớp GOV-003 §3 (Change policy/permission = P0) | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.2-001 (Human Project Owner) | APPROVED |
