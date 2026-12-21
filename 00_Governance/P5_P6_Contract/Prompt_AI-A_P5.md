# Prompt giao việc cho AI-A: P5 Verification

Bạn là AI-A. Làm **Task GDAF-20261221-0001** (P5 - Verification) cho framework GDAF.

## Đọc trước (bắt buộc)
- `00_Governance/P5_P6_Contract/contract.json` là hợp đồng. Chỉ được ghi vào các đường dẫn `tasks.P5.may_write`, tuyệt đối không đụng `forbidden_for_all`.
- `02_AI_Framework/Review_Sandbox/` (P4): làm theo cùng phong cách (Python stdlib, chuỗi hash audit, mã thoát 0/1/2, không tự đổi state).
- `00_Governance/P1.4_Code_Change_Control/` và `P1.3_Development_Workflow/`.

## Việc cần làm
Module `02_AI_Framework/Verification/gdaf_p5` với lệnh đúng `p5_interface.command` trong hợp đồng.
Ba lớp kiểm tra, mỗi lớp trả PASS, FAIL hoặc SKIPPED (kèm lý do):
1. `python_unittest` (và lint nếu có công cụ);
2. `gdscript_lint` (gdlint, gdformat nếu đã cài);
3. `godot_headless` (Godot --headless nếu tìm thấy).
Báo cáo `p5_report.json` phải đúng `report_schema` (xem `p5_report.example.json`). Tổng kết PASS chỉ khi không lớp nào FAIL hoặc SKIPPED.
Kèm unit test, `scripts/Test-P5-Verification.ps1` (chạy được trên Windows PowerShell 5.1) và phiếu Task `00_Governance/P5_Verification/01_P5_Task_Record.md` (cột gate để PENDING).

## Ràng buộc
- Không tự approve, commit lên main, push hay merge. Giao kết quả trên nhánh `p5-verification` (commit rõ ràng) hoặc file patch.
- Không sửa P2, P3, P4, tài liệu P1, README. Không tạo hay đổi state Task trong `03_Task_Manager/` (việc của Owner).
- Trước khi báo xong, chạy: `python 00_Governance/P5_P6_Contract/validate_contract.py check-diff --task P5` và `check-report` trên báo cáo mẫu do module của bạn sinh ra. Dán kết quả vào phản hồi.
- Nói rõ phần nào đã chạy thật, phần nào chưa (ví dụ chưa có Godot). Kết quả kỹ thuật không phải approval.
