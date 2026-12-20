# Task Record & Manifest Schema

| Field | Value |
|---|---|
| Document ID | GDAF-TPL-001 |
| Version | 0.1.0 |
| Status | DRAFT |
| Owner | Human Project Owner |
| Depends on | GDAF-GOV-002, GDAF-GOV-004, GDAF-WF-002, GDAF-WF-004, GDAF-CC-003 |
| Date | 2026-12-20 |

> Ghi chú: tiền tố `GDAF-TPL-NNN` chưa có trong quy ước Document ID của GDAF-GOV-001 §6. Chủ dự án cần quyết định bổ sung quy ước này (thay đổi GOV theo change control).

## 1. Mục đích

Định nghĩa cấu trúc dữ liệu mà các công cụ P2 (`scripts/*.ps1`) ghi vào `03_Task_Manager\<TaskID>\`. Đây là nguồn sự thật cho P3 (Claude Manual Bridge) và P4 (Review/Sandbox).

## 2. Cấu trúc thư mục của một Task

```text
03_Task_Manager\GDAF-YYYYMMDD-XXXX\
  task.json        Bản ghi Task (nguồn sự thật, sửa qua công cụ)
  TASK.md          Bản xem sinh tự động từ task.json (không sửa tay)
  audit.jsonl      Nhật ký sự kiện, append-only, nối băm SHA-256
  manifests\       M001.json, M002.json ... (giữ mọi phiên bản)
```

Vùng chạy (không đưa vào Git): `05_Sandbox\<TaskID>\` tạo khi Task vào PREPARED.

## 3. task.json

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| schema_version | string | "1.0" |
| id / change_id | string | `GDAF-YYYYMMDD-XXXX` / `GDAF-CHG-YYYYMMDD-XXXX` (change_id chỉ có khi khai báo change_class) |
| change_class | string | DOC, CODE, CONFIG, ASSET, GOV, RELEASE (CC-001 §3) |
| title, objective | string | Mô tả; không chứa secret |
| project_id | string | Dự án sử dụng GDAF |
| task_type | string | PLANNING, CODE, DEBUG, DOCUMENTATION, IMPACT_ANALYSIS (WF-001) |
| requester, owner | string | Người yêu cầu / Human Project Owner |
| scope_in, scope_out, dependencies | string[] | Phạm vi, ngoài phạm vi, phụ thuộc |
| context_refs | string[] | Đường dẫn tương đối dự kiến đưa vào context (không `..`, không tuyệt đối) |
| agent | string | Một trong các Agent của GOV-003 |
| provider | string | Claude_Manual, Local_AI, Cloud_API_Optional, Other_Manual, None |
| permission_level | string | P0..P3, không vượt mức tối đa của Agent |
| data_class | string | PUBLIC, PROJECT, CONFIDENTIAL (SECRET bị từ chối) |
| risk | string | LOW, MEDIUM, HIGH, CRITICAL |
| acceptance_criteria | object[] | `{id, text, result, evidence}` |
| state | string | Task State theo WF-002 |
| state_entered_seq | int | Số thứ tự sự kiện audit khi vào state hiện tại |
| blocked_from | string | State trước khi BLOCKED |
| pause | object | `{active, since, reason, resume_condition, state_at_pause, governance_hash}` |
| approvals | object[] | Xem §4 |
| context | object | `{current_manifest, context_hash, built_at_seq, project_root}` |
| validation_results, test_evidence, decisions | object[] | Tham chiếu kết quả (P3/P4 điền thêm) |
| closed, closed_at | bool, string | Đóng Task sau G8 |
| audit_head | object | `{seq, hash}` sự kiện audit cuối, dùng phát hiện xóa/cắt log |

## 4. Bản ghi phê duyệt (approvals[])

`{gate, decision, approver, date, scope_ref, notes, context_hash, seq, consumed_by_seq, outcome}`

- Một quyết định chỉ ghi được khi Task ở đúng state của gate (WF-004).
- `scope_ref` bắt buộc: phê duyệt phải nêu phạm vi/artifact.
- `outcome`: `USED` khi được chuyển state sử dụng; `EXPIRED` khi state đổi mà không dùng. Phê duyệt không áp dụng lan sang state khác hay Task khác.

## 5. Sự kiện audit (audit.jsonl)

Mỗi dòng: `seq, ts, task_id, event, actor, from, to, gate, detail, prev_hash, hash`.
`hash = SHA-256` của các trường (kèm độ dài) và `prev_hash`; sự kiện đầu có `prev_hash` toàn số 0.
Sự kiện: TASK_CREATED, GATE_DECISION, STATE_CHANGED, MANIFEST_CREATED, SECRET_SUSPECTED, PATH_VIOLATION, TASK_PAUSED, TASK_RESUMED, TASK_CLOSED.
Không ghi secret (GOV-004 §6): công cụ từ chối ghi chuỗi giống credential.

> Giới hạn trung thực: nhật ký chống chỉnh sửa **có thể phát hiện** (tamper-evident), không **chống được** (tamper-proof). Ai có quyền ghi tệp vẫn có thể viết lại cả hai tệp; lịch sử Git là lớp bảo vệ cuối.

## 6. Manifest (manifests\Mnnn.json, theo CC-003 §1)

`manifest_id, task_id, change_id, created_at, created_by, provider, data_class, project_root, expected_target, declared_scope, files[{path,size,type,sha256,change}], excluded[{path,reason}], totals, context_hash, validation_status (CLEAN | NEEDS_REVIEW), known_limitations, refs`.

Quy tắc loại trừ (GOV-004 §2): `.env*`, `*.pem/.key/.pfx/.p12/.kdbx`, `id_rsa*`, tên chứa `credentials/secret/token`, dữ liệu trình duyệt, `.git`, `.venv`, `node_modules`, `.godot`, thư mục chạy của GDAF, file nhị phân, file quá lớn, file có nội dung giống credential, symlink/junction.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-20 | Bản dự thảo đầu tiên cho P2 | DRAFT |
