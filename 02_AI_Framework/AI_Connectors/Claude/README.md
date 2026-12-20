# Claude Manual Bridge — P3 (bản tối thiểu)

Adapter Human-in-the-loop giữa GDAF và Claude Free. **Không** tự động hóa claude.ai (Anthropic Consumer Terms; GDAF-GOV-002 §6). Python standard library, Python 3.11+, không cài thêm gì.

| Thành phần | Vị trí |
|---|---|
| Prompt exporter + context packager | `gdaf_bridge/exporter.py`, `Prompt_Template.md` |
| Inbox importer (parse, validate, quarantine, G3) | `gdaf_bridge/importer.py` |
| Kiểm tra path/secret | `gdaf_bridge/safety.py`, giới hạn trong `config.py` |
| Audit log (chuỗi hash) | `gdaf_bridge/audit.py` → `07_Logs/audit.jsonl` |
| Result schema | `Result_Import_Spec.md` |
| Hướng dẫn handoff | `Manual_Handoff.md` |
| Kiểm thử | `tests/test_bridge.py`, `scripts/Test-P3-ClaudeBridge.ps1` |

## Quan hệ với P2 (đã có trên `main` từ commit 35828ed)
P3 tối thiểu được viết khi P2 chưa tồn tại, nên **chưa tuân theo hợp đồng dữ liệu của P2** (`02_AI_Framework/Templates/Task_Record_Schema.md`, `Prompt_Template.md`). Hai hệ thống hiện chạy song song và không dùng chung dữ liệu:

| Hạng mục | P2 (nguồn sự thật) | P3 tối thiểu |
|---|---|---|
| Bản ghi Task | `03_Task_Manager\<ID>\task.json`: trường `id`; `acceptance_criteria` là object `{id,text,result,evidence}`; không có `allowed_paths` | `task.json` riêng: `task_id`; `acceptance_criteria` là chuỗi; có `allowed_paths` |
| Audit | `03_Task_Manager\<ID>\audit.jsonl`: `seq, ts, task_id, event, actor, from, to, gate, detail, prev_hash, hash` | `07_Logs\audit.jsonl`: định dạng và cách tính hash khác, không tương thích |
| Mẫu prompt | `Templates\Prompt_Template.md` (GDAF-TPL-002), placeholder `{{...}}`, manifest và context hash | `Prompt_Template.md` riêng trong thư mục này |
| Định dạng kết quả | `## FILE: <đường dẫn>` + khối mã, kết thúc bằng `## NOTES` | `GDAF-RESULT v1` (`-----FILE: ...-----`) |
| Trạng thái Task | Công cụ P2 quản lý state và gate | P3 không đổi state |

Việc làm cho P3 dùng chung `task.json`, manifest, audit và mẫu prompt của P2 là một thay đổi riêng (cần Task/revision mới và qua lại G3, G4).

## Không làm (đúng chủ đích)
Không bot/browser automation; không gọi mạng; không ghi vào dự án chính; không commit/push/merge; không tự đặt VERIFIED; không tự phê duyệt G2/G3 (G3 chỉ chạy khi người nhập tên người duyệt + hash của đúng gói).

## Chạy kiểm thử
```powershell
.\scripts\Test-P3-ClaudeBridge.ps1
```
