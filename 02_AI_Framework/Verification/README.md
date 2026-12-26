# GDAF P5 - Verification

Phiên bản 0.1.1 · Python 3.11+ (stdlib) · Task GDAF-20261221-0001 · Hợp đồng GDAF-CONTRACT-P5-P6-001

## Khi nào chạy
Sau khi P4 `validate` PASS, reviewer đã duyệt G4 và G5, và Task đã ở state **APPROVED_FOR_TEST** (đúng GDAF-WF-004). Kết quả P5 là evidence cho G6.

```powershell
cd C:\GDAF\02_AI_Framework\Verification
python -m gdaf_p5 --root C:\GDAF verify --task <task_id> --import-id <import_id>
```
Mã thoát: `0` PASS · `1` FAILED · `2` BLOCKED. Tùy chọn `--timeout` (giây, mặc định 300).

## P5 làm gì
1. Kiểm tra lại: state APPROVED_FOR_TEST, G4 và G5 đã được P2 dùng, G3, `p4_report.json` PASS đúng hash, file chưa đổi.
2. Chép baseline (`context.project_root`) và gói vào `05_Sandbox\<task>\p5\`, test trên bản sao, xong thì xóa.
3. Chạy ba lớp. 4. Ghi `06_Test_Evidence\<task>\p5_report.json/.md`, log từng lớp, và `07_Logs\p5_audit.jsonl`.
Lần chạy trước được chuyển vào `history\`. P5 không đổi state, không ghi gate, không sửa baseline.

| Lớp | PASS khi | SKIPPED khi |
|---|---|---|
| `python_unittest` | mọi test `test*.py` đạt; file `.py` trong gói đúng cú pháp; ruff (nếu có, luật E4,E7,E9,F) sạch | không có test, mọi test bị skip, chưa xác nhận |
| `gdscript_lint` | `gdlint` (và `gdformat --check` nếu có) sạch trên file `.gd` **trong gói** | không có file `.gd`, thiếu `gdlint` |
| `godot_headless` | `--import` và từng `tests/test_*.gd` thoát 0, không có SCRIPT/Parse Error | thiếu Godot, `project.godot` hoặc test; chưa xác nhận |

Test Godot là script `extends SceneTree`, tự gọi `quit(0)` khi đạt, `quit(1)` khi sai. Không gọi `quit` sẽ bị timeout và tính FAIL.
Cần **Godot 4.3+**. P5 tìm theo `GDAF_GODOT`, rồi `<root>\tools\`, rồi PATH. `pip install gdtoolkit` để có gdlint/gdformat.

## Chạy mã cần người xác nhận
Unit test và Godot **thực thi mã do AI sinh**. P5 yêu cầu gõ lại Task ID tại terminal; nếu đầu vào/đầu ra bị chuyển hướng thì hai lớp đó là SKIPPED.

## Giới hạn
- **Không phải sandbox bảo mật**: mã chạy với quyền của bạn, có thể đọc/ghi file và dùng mạng. Môi trường được lọc bớt biến và baseline được so hash, nhưng đó chỉ là phát hiện một phần. Đọc `p4_diff\` trước.
- Test do chính gói AI gửi có thể quá dễ; người review phải đọc test.
- Dự án chỉ có GDScript sẽ BLOCKED ở lớp Python (hợp đồng cấm PASS khi có lớp SKIPPED).
- `.gitignore` bỏ qua `*.log`: log trong `06_Test_Evidence` không vào Git.
- Baseline tối đa 20000 file / 500 MB.
- Chỉ lấy `project.godot` nông nhất làm dự án Godot.

## Kiểm thử
`.\scripts\Test-P5-Verification.ps1 -GdafRoot C:\GDAF`

Chạy với công cụ thật (gdlint, gdformat, Godot) trên mã mẫu cố định:
`python .\02_AI_Framework\Verification\tests\smoke_real.py --root C:\GDAF`
