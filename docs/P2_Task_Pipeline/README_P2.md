# P2 — Task Pipeline: hướng dẫn cài đặt và sử dụng

P2 biến quy trình đã duyệt ở P1 (WF-002 state machine, WF-004 gate, CC-003 manifest, GOV-004 dữ liệu) thành công cụ chạy được. **P2 không gọi AI, không xuất prompt, không nhập kết quả** (đó là P3). P2 chỉ quản lý Task, phê duyệt, ngữ cảnh và nhật ký.

> Công cụ là **kiểm soát quy trình và hỗ trợ audit**, không phải rào chắn bảo mật: người có quyền ghi tệp vẫn sửa được tệp. Lịch sử Git là lớp bảo vệ cuối.

## 1. Cài đặt (Windows PowerShell 5.1, không cần Administrator)

1. Giải nén gói, chép **giữ nguyên cấu trúc** vào `C:\GDAF` (các thư mục `scripts\`, `02_AI_Framework\`, `00_Governance\`, `docs\`).
2. Mở **Windows PowerShell** (không phải pwsh 7) và chạy:

```powershell
cd C:\GDAF
Get-ChildItem .\scripts -Recurse -Filter *.ps1 | Unblock-File
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-P2-TaskPipeline.ps1
```

Kết quả mong đợi: `[RESULT] PASS (P2 task pipeline: ... 0 failed ...)`. Test chỉ ghi vào thư mục tạm trong `%TEMP%` rồi xóa; không ghi vào `C:\GDAF`. Bước symlink có thể `[SKIP]` nếu máy không cho tạo symlink.

3. Chạy lại các test cũ để chắc không có gì hỏng: `.\scripts\Test-P1.5-GovernanceValidation.ps1`.

## 2. Quy ước PowerShell của GDAF (P2 tuân theo, các script sau nên giữ)

| Quy ước | Lý do |
|---|---|
| Windows PowerShell 5.1, mã nguồn **ASCII-only** | Nhất quán P0–P1.5; tránh lỗi mã hóa |
| Tệp `.ps1` dùng CRLF (đã có trong `.gitattributes`) | Nhất quán repo |
| Tham số `-GdafRoot` mặc định `C:\GDAF` | Nhất quán các script cũ |
| Mã thoát `0` = thành công, `1` = lỗi/FAIL | Script gộp (như P1.5) bắt được kết quả |
| Nhãn `[PASS] [FAIL] [WARN] [SKIP] [OK] [ERROR]` | Đọc kết quả nhanh |
| Tên `Verb-GDAFNoun`; thư viện dùng chung ở `scripts\lib\` | Một nguồn logic |
| Không dùng `??`, `?.`, `&&`, `-AsHashtable`, `GetRelativePath`, `Join-Path` 3 tham số | Chỉ có ở PowerShell 7 / .NET Core |
| Dữ liệu JSON/MD ghi UTF-8 **không BOM**; đọc bằng UTF-8 tường minh | Tiếng Việt không vỡ giữa 5.1 và 7 |
| Không Administrator, không mạng, không tự động hóa giao diện, không chạy git | GOV-002, CC-001 §5 |

`Test-P2-TaskPipeline.ps1` kiểm tra tự động các điều trên cho mã P2.

## 3. Quy trình mẫu một Task (từ PROPOSED đến VERIFIED)

Chạy trong `C:\GDAF`. Các lệnh có **bước của con người** sẽ hỏi bạn gõ lại Task ID để xác nhận; chúng từ chối chạy nếu đầu vào bị chuyển hướng (không tự động hóa được).

```powershell
# 1. Tạo Task (G0). Chưa phải phê duyệt.
.\scripts\New-GDAFTask.ps1 -Title "Inventory co ban" -Objective "Them he thong inventory" `
   -TaskType CODE -Agent "Gameplay Programmer" -PermissionLevel P3 -ChangeClass CODE `
   -ScopeIn "scripts/inventory.gd" -ScopeOut "UI" -AcceptanceCriteria "Them/xoa item dung" `
   -ContextRefs "docs/design.md","scripts/player.gd"
# -> in ra Task ID, ví dụ GDAF-20261220-0002

# 2. Chủ dự án duyệt Task (G1), rồi chuyển state
.\scripts\Set-GDAFTaskGate.ps1  -TaskId GDAF-20261220-0002 -Gate G1 -Decision APPROVED -Approver "Ten ban" -ScopeRef "Pham vi trong TASK.md"
.\scripts\Set-GDAFTaskState.ps1 -TaskId GDAF-20261220-0002 -To APPROVED

# 3. Dựng manifest ngữ cảnh, rồi PREPARED (tạo 05_Sandbox\<TaskID>)
.\scripts\New-GDAFManifest.ps1  -TaskId GDAF-20261220-0002 -ProjectRoot C:\Games\MyGame
.\scripts\Set-GDAFTaskState.ps1 -TaskId GDAF-20261220-0002 -To PREPARED

# 4. Duyệt gửi đi (G2) rồi HANDED_OFF. (P3 sẽ xuất prompt; bạn tự gửi qua claude.ai)
.\scripts\Set-GDAFTaskGate.ps1  -TaskId GDAF-20261220-0002 -Gate G2 -Decision APPROVED -Approver "Ten ban" -ScopeRef "Claude_Manual, PROJECT, manifest M001"
.\scripts\Set-GDAFTaskState.ps1 -TaskId GDAF-20261220-0002 -To HANDED_OFF

# 5. Xem hàng đợi, chi tiết, kiểm tra audit
.\scripts\Get-GDAFTask.ps1 -Queue
.\scripts\Get-GDAFTask.ps1 -Id GDAF-20261220-0002 -Audit
.\scripts\Get-GDAFTask.ps1 -Verify
```

Các bước sau HANDED_OFF (G3 → IMPORTED, VALIDATED, review, test) dùng cùng hai lệnh `Set-GDAFTaskGate` và `Set-GDAFTaskState`; bảng dưới cho biết cần gì. Phần xuất/nhập gói sẽ do P3 làm.

## 4. Bảng chuyển state

| Từ → Đến | Gate cần (ghi bằng Set-GDAFTaskGate) | Điều kiện kèm theo |
|---|---|---|
| PROPOSED → APPROVED | G1 APPROVED | — |
| PROPOSED → REJECTED | G1 REJECTED | `-Reason` |
| APPROVED → PREPARED | — | Manifest dựng sau khi vào state; tạo sandbox |
| PREPARED → HANDED_OFF | G2 APPROVED | Provider khác None; CONFIDENTIAL chỉ Local_AI; G2 đúng context hiện tại; file context không đổi |
| HANDED_OFF → IMPORTED | G3 APPROVED | `-ScopeRef` nêu artifact |
| IMPORTED → VALIDATED | — | `-ValidationRef` |
| IMPORTED / VALIDATED → FAILED_VALIDATION | — | `-Reason` |
| VALIDATED → REVIEW_REQUIRED | — | — |
| REVIEW_REQUIRED → APPROVED_FOR_TEST | **G4 APPROVED và G5 APPROVED** (hai quyết định riêng) | — |
| REVIEW_REQUIRED → REVISION_REQUIRED / REJECTED | G4 REVISION_REQUIRED / REJECTED | `-Reason` |
| APPROVED_FOR_TEST → VERIFIED | G6 APPROVED | `-EvidenceRef` = tệp trong `06_Test_Evidence` (lưu SHA-256) |
| APPROVED_FOR_TEST → FAILED_VERIFICATION | G6 FAILED | `-EvidenceRef` |
| REVISION_REQUIRED / FIX_REQUIRED → PREPARED | G1 APPROVED | Dựng lại manifest |
| VERIFIED → INTEGRATED | G7 APPROVED | `-ChangeRef` = commit hash, `PR#N` hoặc URL https |
| INTEGRATED / CANCELLED → (đóng) | G8 APPROVED | `Close-GDAFTask.ps1` |
| Bất kỳ → BLOCKED / CANCELLED, BLOCKED → trước đó | (không gate) | Quyết định của người: `-Approver`, `-Reason`, xác nhận gõ Task ID |

Quy tắc xuyên suốt: phê duyệt chỉ hiệu lực trong state mà nó được ghi và **hết hạn khi state đổi**; không áp dụng cho Task khác; AI/agent không thể là Approver.

## 5. Pause / Resume khi hết hạn mức Claude Free

```powershell
.\scripts\Set-GDAFTaskPause.ps1 -TaskId <ID> -Action Pause  -Reason "Het han muc Claude Free" -ResumeCondition "Han muc reset ngay mai"
.\scripts\Set-GDAFTaskPause.ps1 -TaskId <ID> -Action Resume -ResumeNotes "Da kiem tra: policy khong doi, G2 con hieu luc"
```
Khi Resume, công cụ so lại hash Governance và hash file ngữ cảnh. Nếu đổi, bạn phải xem xét rồi thêm `-AcknowledgePolicyChange` / `-AcknowledgeContextChange`.

## 6. Manifest: loại trừ gì

`.env*`, khóa (`.pem .key .pfx .p12 .kdbx`, `id_rsa*`), tên chứa `credentials` / `secret` / `token`, dữ liệu trình duyệt, `.git`, `.venv`, `node_modules`, `.godot`, các thư mục chạy của GDAF, file nhị phân, file lớn hơn `-MaxFileKB` (256), vượt tổng `-MaxTotalKB` (1024), file có nội dung giống credential, symlink/junction. Đường dẫn tuyệt đối hoặc có `..` làm **hỏng cả lần dựng** và ghi sự kiện `PATH_VIOLATION`. Bộ quét secret dựa trên mẫu nên có thể báo nhầm hoặc sót; luôn tự xem lại ngữ cảnh trước khi gửi.

## 7. Ánh xạ báo cáo "Claude Bridge" ↔ repo

| Báo cáo Bridge | Trong repo hiện tại |
|---|---|
| `.gdaf_work\` (inbox, sandbox, patches) | `04_Workspace\{Incoming,Prepared,Review,Rejected}`, `05_Sandbox\` |
| Task schema, task queue, audit log (P2 của báo cáo) | `03_Task_Manager\<TaskID>\` (task.json, audit.jsonl, manifests) |
| Prompt template | `02_AI_Framework\Templates\Prompt_Template.md` (P3 sẽ điền và xuất) |
| ContextPackager (loại secrets) | `New-GDAFManifest.ps1` (P3 sẽ đóng gói từ manifest) |
| Vòng đời task của báo cáo | WF-002 (có thêm REVISION_REQUIRED, FIX_REQUIRED, BLOCKED...) |

## 8. Giới hạn đã biết

- **Chưa kiểm chứng trên PowerShell 5.1** bởi AI (chỉ chạy được PowerShell 7.4.6); bạn chạy test ở mục 1 để xác nhận.
- Nhật ký audit **phát hiện** chỉnh sửa/xóa, không **ngăn** được. Hãy commit `03_Task_Manager` vào Git thường xuyên.
- Một người dùng một lúc; không có khóa chống chạy đồng thời.
- Thư mục dự án nằm trong **OneDrive** có thể bị coi là reparse point và bị loại; đặt dự án ngoài OneDrive hoặc tắt "Files On-Demand".
- Manifest lưu đường dẫn tuyệt đối khi ProjectRoot ngoài `C:\GDAF`; `03_Task_Manager` được Git theo dõi nên hãy kiểm tra không lộ thông tin cá nhân.
- Task không có đích tích hợp (G7 = N/A) hiện không đóng được từ VERIFIED; xem "Điểm cần Owner quyết định" trong phiếu Task P2.
