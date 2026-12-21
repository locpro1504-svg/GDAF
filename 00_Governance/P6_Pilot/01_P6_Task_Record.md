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
| 1 | Chạy hết P2-P4 bằng lệnh thật | DAT (Owner) |
| 2 | P5 chạy sau khi P5 merge | DAT (Owner) |
| 3 | Có bằng chứng trong 06_Test_Evidence | DAT (Owner) |

## Gate
G1 đã ghi trong task.json của P2. G2-G8: PENDING.

## Điểm cần Owner quyết định
1. Scope của Task này không chứa mã nguồn, trong khi P3 dùng scope_in làm đường dẫn được phép: cần Task con.
2. P5 chạy ở VALIDATED, trước G5, trong khi WF-004 yêu cầu G5 trước khi chạy test.
3. Lớp `python_unittest` dùng kiểm tra tĩnh trên tệp GDScript; hành vi được test bằng Godot.
4. Test và thiết kế do AI soạn; Owner cần đọc trước khi tin kết quả.

## Ket qua pilot (2026-12-21)
- Task con GDAF-20261221-0004: INTEGRATED va da dong (G1-G8).
- P4 PASS; P5 PASS ca 3 lop. Bang chung: 06_Test_Evidence/GDAF-20261221-0004/
- Commit trong GDAF_P6_Game: 724235e6e109
- Gioi han: code va test do cung mot AI soan; P5 chay truoc G5 (lech WF-004).
- Task GDAF-20261221-0002 van o state APPROVED; tieu chi cho Owner danh gia.

Owner locpro1504-svg danh gia ca 3 tieu chi DAT (2026-12-21); AI ghi ho theo yeu cau cua Owner.
Bang chung thuoc Task con GDAF-20261221-0004. Day khong phai gate; Task 0002 van o state APPROVED.
