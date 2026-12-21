# P6 Task Record - Pilot Inventory

| Field | Value |
|---|---|
| Task ID | GDAF-20261221-0002 |
| Change ID | GDAF-CHG-20261221-0002 |
| Agent / Provider | AI-B / Claude (thủ công, giao patch) |
| Status | Chờ Owner chạy pilot và review |

## Mục tiêu
Chạy thử quy trình P2 -> P5 bằng Inventory System (GDScript).

## Scope in
`00_Governance/P6_Pilot/`, `docs/P6_Pilot/`, `scripts/Test-P6-*.ps1`.
Mã Inventory thuộc một Task con do Owner tạo (scope_in `scripts/inventory.gd`), project `C:\GDAF_P6_Game`.

## Tiêu chí nghiệm thu (theo task.json)
| # | Tiêu chí | Kết quả (Owner điền) |
|---|---|---|
| 1 | Chạy hết P2-P4 bằng lệnh thật | PENDING |
| 2 | P5 chạy sau khi P5 merge | PENDING |
| 3 | Có bằng chứng trong 06_Test_Evidence | PENDING |

## Gate
G1 đã ghi trong task.json của P2. G2-G8: PENDING.

## Điểm cần Owner quyết định
1. Scope của Task này không chứa mã nguồn, trong khi P3 dùng scope_in làm đường dẫn được phép: cần Task con.
2. P5 chạy ở VALIDATED, trước G5, trong khi WF-004 yêu cầu G5 trước khi chạy test.
3. Lớp `python_unittest` dùng kiểm tra tĩnh trên tệp GDScript; hành vi được test bằng Godot.
4. Test và thiết kế do AI soạn; Owner cần đọc trước khi tin kết quả.
