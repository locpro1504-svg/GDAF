# GDAF P4 - Review & Sandbox (minimal)

Phiên bản 0.1.0 · Python 3.11+ (chỉ stdlib, đúng GDAF-GOV-001 §8) · Windows 11 / PowerShell 5.1

Mục tiêu (báo cáo Claude Bridge §10, P4): **không thể ghi nhầm vào main**. P4 chỉ đọc gói từ `04_Workspace\Incoming`,
chỉ ghi vào `04_Workspace\Review`, `04_Workspace\Rejected`, `05_Sandbox`, `07_Logs`. P4 **không** có lệnh áp patch vào
nhánh làm việc hay main (đó là G7 do con người, CC-004 §2).

## Hợp đồng đầu vào (cho người làm P2/P3)

```
04_Workspace\Incoming\<TaskID>\
    manifest.json            (mẫu: templates\p4_manifest.template.json)
    files\<đường dẫn tương đối>\...
03_Task_Manager\Approvals\<TaskID>.approval.json   (Owner tạo; mẫu: templates\p4_approval.template.json)
```
- Chỉ được có `manifest.json` và `files\` trong gói. Mỗi file thật phải được liệt kê (path, action, type, size, SHA-256).
- `artifact_ref` trong G3 = SHA-256 của chính `manifest.json`. Sửa manifest sau khi duyệt thì G3 mất hiệu lực.
- Output audit: `07_Logs\p4_audit.jsonl` (mỗi dòng có `prev` = SHA-256 dòng trước, để phát hiện sửa log; không chứa secret).

## Lệnh

```powershell
cd C:\GDAF\02_AI_Framework\Review_Sandbox
python -m gdaf_p4 --root C:\GDAF init-sandbox --task GDAF-20261220-0001
python -m gdaf_p4 --root C:\GDAF import   --task GDAF-20261220-0001 --baseline D:\baseline_snapshot
python -m gdaf_p4 --root C:\GDAF validate --task GDAF-20261220-0001 --baseline D:\baseline_snapshot
python -m gdaf_p4 check-transition --from IMPORTED --to INTEGRATED --actor human   # bị từ chối
```
Mã thoát: `0` PASS · `1` FAILED · `2` BLOCKED.

| Bước | Kiểm tra | Kết quả |
|---|---|---|
| `import` (HANDED_OFF→IMPORTED) | G3 hợp lệ; path (tuyệt đối, `..`, ổ đĩa, ADS, tên thiết bị Windows); symlink/junction; manifest↔file (thiếu/thừa/size/hash); deny list; allowlist đuôi file; scope; xóa/đổi tên cần `allow_delete_rename` | PASS: copy vào `Review\<Task>` rồi kiểm lại hash. FAILED: chỉ ghi `report.json` vào `Rejected`, **không copy**. BLOCKED: không làm gì |
| `validate` (→VALIDATED→REVIEW_REQUIRED) | kiểm lại toàn bộ + quét secret (không in giá trị) + so với baseline + sinh diff | PASS: `report.json/md`, `diff\*.diff`. FAILED: chuyển cả thư mục sang `Rejected`. Không có baseline: BLOCKED |

Kết quả kỹ thuật **không** phải G4. Người duyệt đọc `report.md` và `diff\` rồi tự quyết định.

## Cấu hình
`p4_config.json` ghi đè mặc định (approvers, đuôi file được phép, giới hạn). Deny list có `*token*`, `*secret*`... giống `.gitignore`
nên có thể chặn nhầm file hợp lệ (ví dụ `token_parser.gd`); khi đó đổi tên file hoặc Owner sửa config có version.

## Giới hạn đã biết (cần Owner biết)
1. G3 là file JSON: ngăn nhầm lẫn và thiếu approval, **không** chống được kẻ cố ý giả file. Không cho AI quyền ghi `03_Task_Manager`.
2. P4 không sở hữu trạng thái Task (thuộc P2). Nó chỉ ghi sự kiện audit và `proposed_state`.
3. WF-002 chưa có đường `IMPORTED/HANDED_OFF → IMPORT_REJECTED` (CC-003 §2 yêu cầu "reject import" khi path traversal). Tool chỉ đề xuất `IMPORT_REJECTED`; cần Owner làm rõ ở lần bảo trì Governance.
4. File binary (png, wav...) bị từ chối mặc định (CC-003 §2: cần kiểm tra riêng). Muốn nhận phải thêm đuôi vào `binary_extensions_allowed` theo change control.
5. Bảo vệ ghi dựa trên đường dẫn đã resolve; thư mục gốc GDAF không được là junction/symlink.
