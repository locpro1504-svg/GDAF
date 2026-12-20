# P3 Review Record — Claude Manual Bridge

| Field | Value |
|---|---|
| Review ID | GDAF-REV-P3-001 |
| Task ID / Change ID | GDAF-20261220-0002 / GDAF-CHG-20261220-0002 |
| Gate | G4 Review decision (GDAF-WF-004) |
| Reviewer | Human Project Owner (Claude hỗ trợ kỹ thuật; Claude là tác giả nên KHÔNG được làm reviewer — GDAF-WF-003) |
| Artifact reviewed | Lần 1: revision 2, hash gói e23e207edc20 → REVISION_REQUIRED. Lần 2: revision 3, hash gói b59e91ddfc5b (xem P3_artifact_manifest.json) → APPROVED |
| Date | 2026-12-20 |
| Review outcome | Lần 1 (rev 2): **REVISION_REQUIRED**. Lần 2 (rev 3): **APPROVED** (Owner quyết định trong hội thoại, 2026-12-20) |

## Checklist (GDAF-CC-003 §3)
Cột "AI hỗ trợ" là bằng chứng kỹ thuật, KHÔNG phải quyết định. Cột "Owner xác nhận" do Owner điền.

| # | Câu hỏi | AI hỗ trợ đánh giá | Owner xác nhận |
|---|---|---|---|
| 1 | Mọi file thay đổi thuộc phạm vi được duyệt? | Có: 17 file mới trong đúng phạm vi G1; không sửa/xóa/ghi đè file nào của repo; không sửa tài liệu Governance P1.1–P1.4 | |
| 2 | Thay đổi truy vết được tới tiêu chí nghiệm thu? | Tiêu chí 1–8 có test tương ứng; tiêu chí 9 (Windows 5.1) và 10 (đổi provider) CHƯA có bằng chứng | |
| 3 | Có secret hoặc dữ liệu cá nhân? | Quét regex: 0 kết quả ở revision 2. Quét theo mẫu nên có thể bỏ sót | |
| 4 | Dependency, giấy phép, file sinh tự động? | Chỉ Python standard library; không dependency; không file sinh tự động (`__pycache__` đã loại) | |
| 5 | Xử lý lỗi, hiệu năng, tương thích, bảo trì chấp nhận được? | Xử lý lỗi theo hướng fail closed. Có phát hiện F1–F4 bên dưới. Chưa chạy trên Windows/PowerShell 5.1/Python 3.11. Hiệu năng không đáng kể (giới hạn kích thước nhỏ) | |
| 6 | Test và bằng chứng đã liên kết? | Có (22 test ở revision 2); bằng chứng do AI chạy trên Linux, Owner chưa chạy | |
| 7 | Loại trừ định dạng/refactor không liên quan? | Có | |

## Findings
| ID | Mức | Nội dung | Xử lý (quyết định của Owner) |
|---|---|---|---|
| F1 | Trung bình–thấp | `promote`/`reject` không kiểm tra `task_id`/`import_id` từ dòng lệnh; tham số có `..` làm di chuyển thư mục từ ngoài `Incoming` (đã tái hiện). Trái GDAF-CC-003 §2 | **Sửa (bắt buộc).** Đã sửa trong revision 3: kiểm tra định dạng ID + kiểm tra thư mục nằm trong Incoming; thêm 4 test; kiểm thử đột biến thấy test bắt được |
| F2 | Thấp | Danh sách thư mục loại khỏi ngữ cảnh (`04_Workspace/`, `05_Sandbox/`, `07_Logs/`) so khớp phân biệt hoa thường; Windows không phân biệt. Chưa kiểm chứng trên Windows | **Ghi là hạn chế đã biết** |
| F3 | Thấp | `.py` nằm trong danh sách đuôi file cho phép; dự án chính dùng Godot | **Ghi là hạn chế đã biết** |
| F4 | Thấp (dễ gặp) | File kết quả lưu có BOM UTF-8 bị từ chối với thông báo khó hiểu; lưu bằng UTF-16 (mặc định PowerShell 5.1 `Out-File`/`>`) bị từ chối vì "không phải UTF-8". Cả hai đều an toàn (từ chối) nhưng dễ gây khó chịu. Đã tái hiện | **Sửa (Owner chọn).** Đã sửa trong revision 3: chấp nhận BOM UTF-8; UTF-16/32 bị từ chối kèm thông báo rõ; cập nhật Manual_Handoff.md và Result_Import_Spec.md; thêm 3 test; kiểm thử đột biến thấy test bắt được |
| F5 | Thấp | `tests/test_bridge.py`: `self.root = Path(self.tmp.name)` so sánh đường dẫn chưa resolve với đường dẫn bridge đã resolve. Trên Windows, khi `%TEMP%` dùng tên 8.3 (ví dụ tên người dùng có dấu cách), 4 test lỗi: `test_accept`, `test_rejects_go_to_rejected`, `test_promote_ok`, `test_human_reject`. Lỗi ở test, bridge đúng. Phát hiện khi Owner chạy G5 trên Windows 11; tái hiện trên Linux bằng thư mục tạm qua symlink | **Đề xuất: sửa** (1 dòng trong test, đã chuẩn bị ở revision 4; sau sửa: Windows 29 test OK, Linux 29 OK, giả lập symlink OK). **Quyết định của Owner: SỬA** (xác nhận trong hội thoại 2026-12-20) |

## Xác nhận của Owner cho revision 3 (lần 2)
| Nhóm | Mục | Kết quả |
|---|---|---|
| A | 1 Phạm vi, 3 Secret, 4 Dependency, 7 Không sửa thừa | Owner xác nhận đạt |
| B | 2 Truy vết tiêu chí, 5 Chất lượng/tương thích, 6 Bằng chứng | Owner xác nhận đạt, kèm chấp nhận: tiêu chí 9 và 10 xử lý ở G5/G6; F2 và F3 là hạn chế đã biết |

Bảng "Checklist" ở trên là đánh giá của revision 2; xác nhận của Owner cho revision 3 là bảng này.

## Decision
- Lần 1 (rev 2): REVISION_REQUIRED (F1 phải sửa). Task: `REVIEW_REQUIRED → REVISION_REQUIRED` (GDAF-WF-002); revision sửa phải qua G3 lại, sau đó G4 lại.
- Lần 2 (rev 3, hash b59e91ddfc5b): **APPROVED** — F1 và F4 đã sửa; F2, F3 là hạn chế đã biết.
- Lần 3 (rev 4, `tests/test_bridge.py` SHA256 `00efd1b1c56e…`): **APPROVED** — Owner duyệt G4 trong hội thoại 2026-12-20; F5 đã sửa; F2, F3 là hạn chế đã biết. Claude là tác giả nên không làm reviewer.
- Review approval (nếu có) không phải test approval (G5), verification (G6) hay integration (G7).

## Version history
| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-20 | Tạo hồ sơ review; checklist với đánh giá hỗ trợ của AI; Decision REVISION_REQUIRED theo Owner |
| 0.2.0 | 2026-12-20 | Ghi xử lý F4 (sửa trong revision 3). Revision 3 chờ G3 và G4 lại; checklist trên là của revision 2 và cần Owner xác nhận lại cho revision 3 |
| 0.3.0 | 2026-12-20 | Owner xác nhận checklist revision 3 và quyết định G4 = APPROVED |
| 0.4.0 | 2026-12-20 | Đánh số lại Task/Change ID 0001→0002 (trùng P2); hồ sơ review này tham chiếu ID mới; xem phiếu Task mục "Đánh số lại Task ID" |
| 0.5.0 | 2026-12-20 | Thêm F5 (phát hiện ở G5 trên Windows) với đề xuất sửa; không đổi quyết định G4 đã ghi (revision 3). Revision 4 cần Owner quyết định có G3/G4 lại hay không |
| 0.6.0 | 2026-12-20 | Owner quyết định F5 = sửa và duyệt G4 cho revision 4 (trong hội thoại); ghi Decision lần 3 |
