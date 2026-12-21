# Prompt giao việc cho AI-B: P6 Pilot

Bạn là AI-B. Làm **Task GDAF-20261221-0002** (P6 - Pilot) cho framework GDAF.

## Đọc trước (bắt buộc)
- `00_Governance/P5_P6_Contract/contract.json` là hợp đồng. Chỉ được ghi vào `tasks.P6.may_write`, tuyệt đối không đụng `forbidden_for_all`.
- `README.md` của `02_AI_Framework/AI_Connectors/Claude/` (P3) và `02_AI_Framework/Review_Sandbox/` (P4); `docs/P2_Task_Pipeline/README_P2.md`.
- `p5_report.example.json`: hình dạng đầu ra của P5 (P5 do AI-A làm song song, **chưa có** khi bạn bắt đầu).

## Việc cần làm
Pilot: **Inventory System** cho game (GDScript; tách logic thuần để test được: thêm, bớt, stack, giới hạn ô; không phụ thuộc scene).
1. Soạn phiếu pilot `00_Governance/P6_Pilot/01_P6_Task_Record.md` (mục tiêu, scope_in, tiêu chí nghiệm thu; cột gate để PENDING).
2. Soạn hướng dẫn chạy từng bước luồng P2 → P3 → P4 → P5 bằng lệnh thật của repo, tại `docs/P6_Pilot/`.
3. Chuẩn bị task package và prompt cho Claude (qua P3) để tạo code Inventory; project Godot đặt **ngoài** repo GDAF (khai báo `context.project_root`).
4. Chạy thử đến hết P4. Phần P5 chỉ viết sau khi P5 được merge vào main; nếu chưa có, **dừng ở P4 và báo cáo**, không tự viết P5 giả hay mock.

## Ràng buộc
- Không tự approve, commit lên main, push hay merge. Giao trên nhánh `p6-pilot` hoặc file patch.
- Không sửa P2, P3, P4, P5, tài liệu P1, README. Không tạo hay đổi state Task trong `03_Task_Manager/` (việc của Owner).
- Trước khi báo xong, chạy `validate_contract.py check-diff --task P6` và dán kết quả.
- Nói rõ phần nào đã chạy thật, phần nào chưa. Kết quả kỹ thuật không phải approval.
