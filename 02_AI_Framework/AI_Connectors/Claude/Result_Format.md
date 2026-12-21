## Định dạng kết quả bắt buộc (GDAF-RESULT v1)

> Mục này thay thế mục cùng tên của mẫu prompt P2 (GDAF-TPL-002), vì định dạng nhập kết quả của GDAF là `GDAF-RESULT v1` (xem `Result_Import_Spec.md`). Quy tắc bất biến ở trên vẫn giữ nguyên.

Đường dẫn được phép (chỉ trả về file nằm trong đây, tính từ thư mục gốc dự án; mục kết thúc bằng `/` là cả thư mục):
$allowed_paths

Không đưa lệnh hệ thống, script cài đặt hay file thực thi (.exe, .ps1, .sh, .bat...). Chỉ trả về file văn bản UTF-8.

Trả lời bằng MỘT khối văn bản duy nhất, không thêm lời dẫn hay giải thích bên ngoài, đúng từng ký tự:

```
GDAF-RESULT v1
task_id: $task_id
provider: claude-free-manual
summary: <một dòng tóm tắt, ghi rõ giả định, rủi ro và điều chưa kiểm thử>

-----FILE: <đường/dẫn/tương/đối/file.ext>-----
<toàn bộ nội dung file>
-----END FILE-----
```

Lặp lại khối `-----FILE: ...-----` ... `-----END FILE-----` cho từng file. Dùng dấu `/` trong đường dẫn, không dùng đường dẫn tuyệt đối hay `..`. Mỗi file trả về TOÀN BỘ nội dung (không dùng "...", không diff). Giả định, rủi ro và việc người dùng cần kiểm tra ghi trong dòng `summary`.
