# GDAF Framework Governance

| Trường | Giá trị |
|---|---|
| Document ID | GDAF-GOV-001 |
| Tên | Framework Governance |
| Version | 0.1.1 |
| Status | APPROVED |
| Owner | Human Project Owner |
| Depends on | — (tài liệu gốc) |
| Applies to | GDAF framework và mọi dự án được GDAF hỗ trợ |
| Last updated | 2026-12-19 |

## 1. Mục đích

Tài liệu xác định cách GDAF được quản trị, thay đổi và tái sử dụng. GDAF là framework hỗ trợ quy trình phát triển phần mềm/game bằng AI; GDAF không thay thế quyền quyết định, trách nhiệm hoặc phán đoán của con người.

## 2. Phạm vi quản trị

GDAF quản lý và điều phối:
- Yêu cầu, kế hoạch và Task.
- Project Knowledge và tài liệu tham chiếu.
- Agent logic, Skill và Prompt Template.
- Provider/Connector và quy tắc chuyển giao tác vụ.
- Kết quả AI, review, kiểm thử và bằng chứng nghiệm thu.
- Quy trình chuẩn bị thay đổi trong sandbox và bàn giao cho người có thẩm quyền.

GDAF không mặc nhiên được quyền:
- Tự quyết định thay đổi mục tiêu hoặc phạm vi dự án.
- Tự đưa code vào nhánh chính hoặc phát hành sản phẩm.
- Tự phê duyệt kết quả do chính nó tạo ra.
- Truy cập bí mật, tài khoản hoặc hệ thống ngoài phạm vi được cấp quyền.
- Vượt qua các giới hạn của gói dịch vụ AI miễn phí hoặc tự động điều khiển giao diện Claude Free.

## 3. Nguyên tắc nền tảng

1. Human authority: con người giữ quyền quyết định cuối cùng.
2. Least privilege: chỉ cấp quyền tối thiểu cần thiết cho từng tác vụ.
3. Review before integration: kết quả AI phải được kiểm tra trước khi tích hợp.
4. Evidence-based verification: trạng thái VERIFIED phải có bằng chứng kiểm thử phù hợp.
5. Traceability: quyết định, Task, thay đổi và kết quả phải truy vết được.
6. Separation of concerns: tài liệu, vai trò, Skill, Provider và workflow được tách riêng nhưng liên kết bằng ID và version.
7. Reusability: framework không được phụ thuộc cứng vào một game hoặc một nhà cung cấp AI.
8. Cost constraint: thiết kế mặc định theo Free-first; không giả định API trả phí hoặc hạn mức miễn phí không giới hạn.
9. Fail safely: khi thiếu dữ liệu, lỗi xác thực hoặc không rõ quyền, dừng và yêu cầu người có thẩm quyền xử lý.

## 4. Mô hình quyền quyết định

| Chủ thể | Trách nhiệm |
|---|---|
| Human Project Owner | Phê duyệt mục tiêu, phạm vi, chính sách, thay đổi lớn và tích hợp cuối |
| Orchestrator | Tiếp nhận yêu cầu, điều phối Task, kiểm tra trạng thái và yêu cầu phê duyệt |
| Agent logic | Thực hiện phân tích/đề xuất trong phạm vi Skill và quyền được giao |
| Provider/Connector | Cung cấp năng lực mô hình; không có quyền quản trị dự án độc lập |
| Validator/Reviewer | Kiểm tra theo tiêu chí; không tự cấp quyền tích hợp |
| Execution environment | Chạy thao tác được cho phép trong sandbox; không tự mở rộng quyền |

## 5. Tách biệt Framework và Project

- GDAF Core chứa quy tắc và năng lực dùng chung.
- Project Configuration chứa cấu hình riêng của từng dự án.
- Project Knowledge chứa vision, design, architecture, registry và quyết định riêng.
- Project-specific rule không được âm thầm ghi đè Governance cấp framework.
- Nếu có xung đột, phải tạo change request và chờ Human Project Owner quyết định.

## 6. Quản lý tài liệu và thay đổi

Mỗi tài liệu quản trị phải có Document ID, Version, Status, Owner và ngày cập nhật. Không ghi đè quyết định đã được phê duyệt mà không có lịch sử thay đổi.

Trạng thái tài liệu:
- DRAFT: đang soạn.
- REVIEW_REQUIRED: chờ rà soát.
- APPROVED: đã được chủ dự án phê duyệt.
- SUPERSEDED: được thay thế bởi phiên bản mới.
- ARCHIVED: lưu trữ, không còn áp dụng.
- TEMPLATE: biểu mẫu tái sử dụng (ví dụ GDAF-CC-002); không phải quyết định hay chính sách, không cần APPROVED để dùng làm mẫu nhưng thay đổi mẫu vẫn theo change control.

Quy tắc phiên bản: khi một tài liệu đã APPROVED được sửa, bản mới mang version mới và trạng thái REVIEW_REQUIRED; phiên bản APPROVED trước đó vẫn là phiên bản có hiệu lực cho đến khi bản mới được APPROVED.

Quy ước Document ID:
- Tài liệu quản trị: `GDAF-GOV-NNN`; Workflow: `GDAF-WF-NNN`; Code Change Control: `GDAF-CC-NNN`; Review record: `GDAF-REV-Px.y-NNN`.
- Task: `GDAF-YYYYMMDD-XXXX`; Change: `GDAF-CHG-YYYYMMDD-XXXX`.

Không gian tên trạng thái: Document Status (mục này), Task State (GDAF-WF-002) và Review outcome (GDAF-CC-003 §4) là ba tập giá trị độc lập dù có tên trùng (ví dụ REVIEW_REQUIRED, APPROVED). Khi trích dẫn ngoài ngữ cảnh, dùng tiền tố `Doc:`, `Task:` hoặc `Review:`.

Mọi thay đổi Governance cần có:
1. Lý do và phạm vi thay đổi.
2. Tài liệu/Module bị ảnh hưởng.
3. Đánh giá tác động và rủi ro.
4. Người đề xuất và người phê duyệt.
5. Version mới và lịch sử thay đổi.

## 7. Quy tắc ưu tiên khi có xung đột

Thứ tự xử lý:
1. Pháp luật, điều khoản dịch vụ và yêu cầu an toàn áp dụng.
2. Quyết định được Human Project Owner phê duyệt.
3. Framework Governance đã APPROVED.
4. Project Governance đã APPROVED, miễn không xung đột cấp cao hơn.
5. Workflow, Skill, Agent instructions và Task-specific instructions.
6. Đề xuất chưa được phê duyệt.

Không dùng một chỉ dẫn trong Task để vô hiệu hóa chính sách bảo mật hoặc quyền phê duyệt.

## 8. Định hướng kiến trúc và khả năng tái sử dụng

GDAF phải hỗ trợ nhiều Provider thông qua adapter, nhiều dự án thông qua cấu hình riêng, và nhiều Agent logic thông qua định nghĩa vai trò/Skill. Không yêu cầu mỗi Agent phải có một mô hình AI riêng.

Thiết kế triển khai ban đầu ưu tiên Python standard library và SQLite; chỉ thêm dependency khi có lý do, đánh giá rủi ro và phê duyệt.

## 9. Điều kiện vận hành

Tài liệu này chỉ có hiệu lực sau khi Human Project Owner phê duyệt. Trong thời gian DRAFT, nó là cơ sở rà soát và không được dùng để tự động cấp quyền cho bất kỳ thành phần nào.

## 10. Lịch sử phiên bản

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên cho P1.1 | DRAFT |
| 0.1.1 | 2026-12-19 | Thêm TEMPLATE vào trạng thái tài liệu; quy tắc phiên bản mới chờ duyệt; quy ước Document ID; tách không gian tên Document Status / Task State / Review outcome | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.1-001 (Human Project Owner) | APPROVED |
