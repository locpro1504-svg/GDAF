# Change Request - P5 chạy sau G4 và G5

| Field | Value |
|---|---|
| Task ID / Change ID | Chưa tạo (Owner tạo) |
| Agent | AI / Claude (REVIEW mode) |
| Status | Chờ Owner review; mọi gate PENDING |

## Lý do
GDAF-WF-004 yêu cầu G5 trước khi chạy test, nhưng P5 chạy ở VALIDATED.
Owner chọn trong hội thoại ngày 2026-12-26: sửa P5 để chạy sau G5. Đây không phải gate.

## Thay đổi
- P5 chỉ chạy ở `APPROVED_FOR_TEST`, và G4, G5 mới nhất phải là APPROVED, đã được P2 dùng (USED).
- Sửa contract P5/P6, README P5, hướng dẫn P6, unit test và `Test-P5-Verification.ps1`.
- Không sửa P2 (`GDAF.Core.ps1`) hay WF-002/WF-004.

## Hệ quả và giới hạn
- G4 được quyết định trên diff, chưa có kết quả P5. Kết quả P5 là evidence cho G6.
- G5 chưa gắn hash của package hoặc import_id; `ScopeRef` chỉ là chữ tự do.
- `contract.json` thuộc hợp đồng đã duyệt nên cần Owner chấp thuận.

## Kiểm tra (AI, Linux, Python 3.12, PowerShell 7.4.6)
- `run_all_tests.py --lint`: 225 test đạt.
- P2 113, P3-P2Link 23, P5 30, P1.5 57 kiểm tra đạt; P5P6-Contract PASS.
- Chưa chạy: Windows PowerShell 5.1, Godot, gdtoolkit, `Test-P6-Pilot` (thiếu Godot và gdlint).

## Gate
G1-G8: PENDING. PENDING không phải approval.
