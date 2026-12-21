# Claude Manual Bridge — P3 (bản tối thiểu)

Adapter Human-in-the-loop giữa GDAF và Claude Free. **Không** tự động hóa claude.ai (Anthropic Consumer Terms; GDAF-GOV-002 §6). Python standard library, Python 3.11+, không cài thêm gì.

| Thành phần | Vị trí |
|---|---|
| Prompt exporter + context packager | `gdaf_bridge/exporter.py`, `Prompt_Template.md` |
| Inbox importer (parse, validate, quarantine, G3) | `gdaf_bridge/importer.py` |
| Kiểm tra path/secret | `gdaf_bridge/safety.py`, giới hạn trong `config.py` |
| Audit log (chuỗi hash) | `gdaf_bridge/audit.py` → `07_Logs/audit.jsonl` (độc lập) hoặc `03_Task_Manager/<ID>/bridge_audit.jsonl` (có P2) |
| Nối với P2 (chỉ đọc) | `gdaf_bridge/p2link.py`, `Result_Format.md` |
| Result schema | `Result_Import_Spec.md` |
| Hướng dẫn handoff | `Manual_Handoff.md` |
| Kiểm thử | `tests/test_bridge.py`, `tests/test_p2link.py`, `scripts/Test-P3-ClaudeBridge.ps1`, `scripts/Test-P3-P2Link.ps1` (đầu-cuối với P2 và P4 thật) |

## Quan hệ với P2 (đã nối — Task GDAF-20261220-0004)
Khi Task có hồ sơ P2 (`03_Task_Manager\<ID>\task.json`), P3 chạy ở **chế độ P2** (`--task-id`). P2 là nguồn sự thật; P3 **chỉ đọc** file của P2 và không bao giờ ghi vào chúng (`gdaf_bridge/p2link.py`).

| Hạng mục | Chế độ P2 (`--task-id`) |
|---|---|
| Bản ghi Task | Đọc `task.json` của P2. `scope_in` được dùng làm `allowed_paths` (cùng quy ước với P4): đường dẫn file, hoặc thư mục kết thúc bằng `/`, tính từ thư mục gốc dự án, dùng `/` |
| Ngữ cảnh | Lấy danh sách file từ manifest hiện tại (`context.current_manifest`); P3 tính lại `context_hash`, kiểm tra từng file chưa đổi so với manifest, rồi quét secret như cũ |
| Điều kiện state | Xuất prompt, nhập kết quả, duyệt/từ chối G3: Task phải ở **`HANDED_OFF`** (P2 đã bắt buộc G2 gắn với đúng context hash); P3 kiểm tra lại G2, Task chưa đóng/tạm dừng, provider `Claude_Manual`, data class `PUBLIC/PROJECT` |
| Mẫu prompt | Điền `Templates\Prompt_Template.md` (GDAF-TPL-002) của P2; mục *Định dạng kết quả bắt buộc* được thay bằng khối `GDAF-RESULT v1` (`Result_Format.md`) vì parser P3 an toàn hơn khi file chứa dấu ```. Mẫu P2 đổi cấu trúc thì P3 từ chối chạy (fail closed) |
| Audit | `03_Task_Manager\<ID>\bridge_audit.jsonl`: chuỗi hash **riêng** của P3, mỗi dòng ghi kèm state và `audit_head` của P2 lúc đó. P3 không ghi vào `audit.jsonl` của P2 vì chuỗi đó gắn với `audit_head` trong `task.json` |
| State và gate | P3 **không** đổi state và không ghi gate. Sau `promote`, P3 in ra lệnh `Set-GDAFTaskGate.ps1 -Gate G3` và `Set-GDAFTaskState.ps1 -To IMPORTED` để người chạy; sau đó P4 validate |

Chế độ độc lập (`--task <file>`, log ở `07_Logs\audit.jsonl`) vẫn dùng được cho Task **không** có hồ sơ P2. Nếu Task đã có hồ sơ P2 thì chế độ độc lập bị từ chối (tránh đi vòng qua kiểm tra state/G2).

## Không làm (đúng chủ đích)
Không bot/browser automation; không gọi mạng; không ghi vào dự án chính; không commit/push/merge; không tự đặt VERIFIED; không tự phê duyệt G2/G3 (G3 chỉ chạy khi người nhập tên người duyệt + hash của đúng gói).

## Chạy kiểm thử
```powershell
.\scripts\Test-P3-ClaudeBridge.ps1   # test đơn vị P3 (gồm test nối P2)
.\scripts\Test-P3-P2Link.ps1         # đầu-cuối: P2 -> P3 -> P2 -> P4 trong thư mục tạm
```
