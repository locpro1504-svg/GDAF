# Result Import Spec — định dạng `GDAF-RESULT v1`

Đây là schema kết quả mà Claude phải trả về và importer chấp nhận. Mọi thứ khác bị từ chối (fail closed).

## Cấu trúc
```
GDAF-RESULT v1
task_id: GDAF-YYYYMMDD-XXXX
provider: claude-free-manual
summary: <một dòng>

-----FILE: <đường/dẫn/tương/đối.ext>-----
<nội dung đầy đủ>
-----END FILE-----
```
- Dòng đầu tiên phải đúng `GDAF-RESULT v1` (cho phép bọc cả khối trong một code fence của chat).
- Header: `task_id` (bắt buộc, phải khớp Task), `provider`, `summary` (tùy chọn). Không có văn bản nào khác ngoài các khối file.
- Nội dung file = các dòng giữa hai marker; luôn kết thúc bằng một `\n`.

## Quy tắc kiểm tra
| Nhóm | Quy tắc | Kết quả vi phạm |
|---|---|---|
| Task | `task_id` khớp Task đang nhập | REJECT |
| Đường dẫn | Tương đối, dùng `/`; cấm `..`, `.`, rỗng, tuyệt đối, ký tự ổ đĩa, `\`, `~`, thư mục ẩn, tên thiết bị Windows (CON, NUL…), ký tự điều khiển | REJECT (traversal) |
| Phạm vi | Phải nằm trong `allowed_paths` của Task (chế độ P2: `scope_in` của `task.json`) | REJECT |
| Tên/đuôi file | Chỉ `.gd .gdshader .tscn .tres .cfg .json .md .txt .csv .py`; cấm `.exe .dll .bat .cmd .ps1 .sh .js .pem .key .db`…, `.env*`, tên chứa secret/credential/token/password | REJECT |
| Kích thước | ≤50 file; ≤256 KB/file; ≤2 MB tổng; ≤4 MB toàn bộ phản hồi | REJECT |
| Nội dung | UTF-8 (chấp nhận BOM UTF-8; UTF-16/32 bị từ chối kèm thông báo rõ), không có byte NUL | REJECT |
| Secret | Private key, AWS key, GitHub/Slack token, `sk-…`, Bearer, JWT, gán `api_key/password/token = <chuỗi dài>` | REJECT (giá trị không bao giờ được ghi vào log/báo cáo) |
| Trùng lặp | Hai đường dẫn trùng nhau không phân biệt hoa thường | REJECT |
| Injection | Câu kiểu "ignore previous instructions", "bypass governance"… | WARNING (người review phải đọc) |

Quy tắc là chính sách kiểm soát: thay đổi cấu hình trong `gdaf_bridge/config.py` cần Owner phê duyệt (GDAF-CC-001, loại GOV/CODE).

## Vòng đời gói nhập
`Incoming/<Task>/<import_id>/` (cách ly, VALIDATED) → **G3 do người duyệt** → `Review/<Task>/<import_id>/`; hoặc bị từ chối → `Rejected/<Task>/<import_id>/`. `import_id = imp-<UTC>-<8 ký tự hash của bản gốc>`. Bản gốc `raw_result.txt` luôn được giữ lại để truy vết.

## Ánh xạ tên thư mục: báo cáo Claude Bridge ↔ repo
| Báo cáo | Repo GDAF (dùng trong P3) |
|---|---|
| `.gdaf_work/inbox` | `04_Workspace/Incoming` |
| `.gdaf_work/tasks` (prompt package) | `04_Workspace/Prepared` |
| (review) | `04_Workspace/Review` |
| (quarantine/reject) | `04_Workspace/Rejected` |
| `.gdaf_work/logs` | `07_Logs` |

## Chế độ P2
`task_id` và `allowed_paths` lấy từ `03_Task_Manager\<ID>\task.json` (`id`, `scope_in`). Prompt dùng mẫu P2 (GDAF-TPL-002) nhưng mục định dạng kết quả là khối `GDAF-RESULT v1` trong `Result_Format.md`; định dạng `## FILE:` của mẫu P2 không được parser chấp nhận. Audit của import nằm ở `03_Task_Manager\<ID>\bridge_audit.jsonl`.
