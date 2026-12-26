# P6 Pilot - Inventory: chạy từng bước (Windows PowerShell 5.1)

Mọi lệnh đều chỉ rõ `C:\GDAF_P6` vì mặc định của công cụ là `C:\GDAF`.
Gate G1-G6 là quyết định của bạn. Dừng ngay khi có `[ERROR]`, `FAIL` hoặc `BLOCKED`.

## 0. Chuẩn bị
```powershell
cd C:\GDAF_P6
git log -1 --oneline          # cần eb9c637 hoặc mới hơn (đã có P5); nếu cũ: git checkout main; git pull
pip install gdtoolkit
Copy-Item -Recurse .\docs\P6_Pilot\game_template C:\GDAF_P6_Game
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
Get-ChildItem .\scripts -Recurse -Filter *.ps1 | Unblock-File
.\scripts\Test-P6-Pilot.ps1
```
Godot 4.3+: chép bản `console.exe` cùng `.exe` chính vào `C:\GDAF_P6\tools\`, hoặc đặt biến `GDAF_GODOT`.

## 1. P2: tạo Task viết mã
Task `GDAF-20261221-0002` chỉ cho ghi `docs/` và `governance`, nên P3 sẽ từ chối mã Inventory.
Vì vậy cần một Task con (không sửa tay `task.json`):
```powershell
.\scripts\New-GDAFTask.ps1 -GdafRoot C:\GDAF_P6 -Title "P6 Inventory code" -Objective "Viet scripts/inventory.gd theo docs/inventory_design.md va qua cac test co san" -TaskType CODE -Agent "Gameplay Programmer" -PermissionLevel P3 -ChangeClass CODE -ScopeIn "scripts/inventory.gd" -ScopeOut "tests/" -AcceptanceCriteria "Godot test dat","gdlint va gdformat sach" -ContextRefs "docs/inventory_design.md","tests/test_inventory.gd","tests/test_inventory_contract.py"

$T = "GDAF-YYYYMMDD-XXXX"     # thay bằng Task ID vừa in ra
$me = "Tên của bạn"
.\scripts\Set-GDAFTaskGate.ps1  -GdafRoot C:\GDAF_P6 -TaskId $T -Gate G1 -Decision APPROVED -Approver $me -ScopeRef "Pham vi trong TASK.md"
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To APPROVED
.\scripts\New-GDAFManifest.ps1  -GdafRoot C:\GDAF_P6 -TaskId $T -ProjectRoot C:\GDAF_P6_Game
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To PREPARED
.\scripts\Set-GDAFTaskGate.ps1  -GdafRoot C:\GDAF_P6 -TaskId $T -Gate G2 -Decision APPROVED -Approver $me -ScopeRef "Claude_Manual, PROJECT, manifest M001"
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To HANDED_OFF
```

## 2. P3: xuất prompt, gửi Claude, nhập kết quả
```powershell
cd C:\GDAF_P6\02_AI_Framework\AI_Connectors\Claude
python -m gdaf_bridge --root C:\GDAF_P6 export --task-id $T
```
Mở cuộc trò chuyện Claude mới, dán `prompt.md`, lưu câu trả lời (UTF-8) vào `C:\GDAF_P6\04_Workspace\result.txt`.
```powershell
python -m gdaf_bridge --root C:\GDAF_P6 import --task-id $T --file C:\GDAF_P6\04_Workspace\result.txt
$I = "imp-..."                # import_id vừa in
```
Đọc các file trong gói, rồi duyệt G3 bằng 12 ký tự hash vừa in:
```powershell
python -m gdaf_bridge --root C:\GDAF_P6 promote --task-id $T --import-id $I --approver $me --confirm <12-ky-tu>
cd C:\GDAF_P6
.\scripts\Set-GDAFTaskGate.ps1  -GdafRoot C:\GDAF_P6 -TaskId $T -Gate G3 -Decision APPROVED -Approver $me -ScopeRef "P3 import $I"
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To IMPORTED
```

## 3. P4: kiểm tra gói
```powershell
cd C:\GDAF_P6\02_AI_Framework\Review_Sandbox
python -m gdaf_p4 --root C:\GDAF_P6 validate --task $T --import-id $I
cd C:\GDAF_P6
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To VALIDATED -ValidationRef "04_Workspace/Review/$T/$I/p4_report.json"
```

## 4. Review, G4 và G5 (trước khi chạy test)
Đọc toàn bộ `p4_diff\` và kế hoạch test. Chỉ duyệt khi bạn đồng ý cho chạy mã.
```powershell
cd C:\GDAF_P6
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To REVIEW_REQUIRED
.\scripts\Set-GDAFTaskGate.ps1  -GdafRoot C:\GDAF_P6 -TaskId $T -Gate G4 -Decision APPROVED -Approver $me -ScopeRef "P4 diff $I"
.\scripts\Set-GDAFTaskGate.ps1  -GdafRoot C:\GDAF_P6 -TaskId $T -Gate G5 -Decision APPROVED -Approver $me -ScopeRef "P5 test $I"
.\scripts\Set-GDAFTaskState.ps1 -GdafRoot C:\GDAF_P6 -TaskId $T -To APPROVED_FOR_TEST
```

## 5. P5: chạy test
P5 thực thi mã do AI sinh và hỏi bạn gõ lại Task ID.
```powershell
cd C:\GDAF_P6\02_AI_Framework\Verification
python -m gdaf_p5 --root C:\GDAF_P6 verify --task $T --import-id $I
```
Kết quả nằm ở `C:\GDAF_P6\06_Test_Evidence\$T\`. Cả ba lớp PASS thì tổng là PASS.

## 6. Sau P5 (quyết định của bạn)
G6 -> `VERIFIED` (`-EvidenceRef "$T\p5_report.json"`). Chỉ chép `inventory.gd` vào project game sau khi bạn đã duyệt.
