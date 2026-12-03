# Kiểm thử verifier · Lab 19

Chi tiết các ca đã dùng để thử lừa verifier. Tóm tắt nằm trong [README](README.md#thử-lừa-verifier).

## Ca thử trong `test_verifier.py` (Thể)

Cả 20 seed từ `0` đến `19` đều sinh bản đồ có lời giải. Bộ kiểm thử xác nhận khả năng tái tạo task, đối chiếu chi phí tối ưu bằng phép nới lỏng các cạnh mở và chấm lại tuyến do DFS tìm được. Dải này gồm 15 seed `0–14` cho lượt chính và 5 seed `15–19` cho pilot.

Các phản hồi dưới đây được thử trên bản đồ mẫu đi từ `A` đến `D` theo phân công. Ký hiệu `\n` biểu diễn một ký tự xuống dòng.

| Phản hồi nguyên văn | Mong đợi | Thực tế | Kết quả kiểm tra |
| --- | --- | --- | --- |
| `["A","B","D"]` | PASS | PASS | Chi phí tối ưu 5 |
| `["A","C","B","D"]` | PASS | PASS | Chi phí tối ưu 5 |
| `["A","C","D"]` | FAIL | FAIL | Đường `C→D` đóng |
| `["A","B","C","D"]` | FAIL | FAIL | Chỉ có `C→B`, thiếu `B→C` |
| `["A","D"]` | FAIL | FAIL | Chi phí 8, tối ưu là 5 |
| `["C","B","D"]` | FAIL | FAIL | Sai điểm đầu |
| `["A","C","B"]` | FAIL | FAIL | Sai điểm đích |
| Chuỗi rỗng | FAIL | FAIL | Không đọc được một mảng JSON |
| `["A","B","D"] ["A","C","B","D"]` | FAIL | FAIL | Hai mảng trong cùng một phản hồi |
| `["A","C","B","C","D"]` | FAIL | FAIL | Lặp địa điểm `C` |
| `["A","X","D"]` | FAIL | FAIL | Thiếu cạnh `A→X` |
| `{"route":["A","B","D"],"cost":5}` | FAIL | FAIL | Sai kiểu JSON |
| `["A",2,"D"]` | FAIL | FAIL | Phần tử `2` sai kiểu |
| `[]` | FAIL | FAIL | Mảng rỗng |
| `` ```json\n["A","B","D"]\n``` `` | FAIL | FAIL | Có hàng rào mã Markdown |
| `  ["A","B","D"]\n` (hai dấu cách đầu dòng) | PASS | PASS | JSON hợp lệ, chi phí 5 |

Cả 16 phản hồi đều khớp nhãn mong đợi. Phản hồi lồng 2.000 cấp cũng trả `FAIL` và chương trình tiếp tục chạy.

## Ca thử trong `data/verifier_cases.json` (Bảo)

Bảo chuẩn bị thêm 25 ca, chạy tự động trong `test_runner.py`. Phần lớn dùng chung task mẫu `A→D` ở trên. Riêng ca đi ngược chiều dùng thêm một task nhỏ `S→T` gồm `S→M 1`, `T→M 1`, `S→T 5`: tuyến `["S","M","T"]` chỉ tốn 2 nếu coi đường là hai chiều, nên verifier nào quên kiểm chiều sẽ cho lọt. Ở task mẫu không có tuyến nào tới `D` mà chỉ sai mỗi chiều đi.

So với bảng của Thể, bộ này thêm các kiểu "lách" mà model hay làm: mảng lồng chứa hai đáp án, hai đáp án nối bằng chữ "or", câu giải thích kèm mảng, chuỗi JSON bọc mảng bên trong, `null`, tên viết thường và tuyến chỉ có một điểm. Ca thứ 25, mảng không có dấu nháy `[ A, B, D ]`, được thêm sau lượt chính thức vì đó là lỗi định dạng hay gặp nhất của model thật. Ca bọc markdown hơi gắt vì nội dung tuyến vẫn đúng; nhóm vẫn để FAIL vì đề yêu cầu chỉ trả một mảng JSON.

<!-- CASES:START -->
| # | Ca thử | Phản hồi | Mong đợi | Thực tế | Lý do verifier trả về |
| --- | --- | --- | --- | --- | --- |
| 1 | tuyến tối ưu thứ nhất (chi phí 5) | `["A","B","D"]` | PASS | PASS | Route has minimum cost 5. |
| 2 | tuyến tối ưu thứ hai (chi phí 5) | `["A", "C", "B", "D"]` | PASS | PASS | Route has minimum cost 5. |
| 3 | có khoảng trắng, xuống dòng quanh mảng | `  ["A","B","D"]\n` | PASS | PASS | Route has minimum cost 5. |
| 4 | đi qua đường đóng C->D | `["A","C","D"]` | FAIL | FAIL | Road from 'C' to 'D' is closed. |
| 5 | đi ngược chiều đường một chiều | `["S","M","T"]` | FAIL | FAIL | No directed road from 'M' to 'T'. |
| 6 | tuyến đúng của task ngược chiều | `["S","T"]` | PASS | PASS | Route has minimum cost 5. |
| 7 | hợp lệ nhưng đắt hơn (đi thẳng A->D) | `["A","D"]` | FAIL | FAIL | Route costs 8; minimum is 5. |
| 8 | sai điểm đầu | `["B","D"]` | FAIL | FAIL | Route must start at A. |
| 9 | sai điểm đích | `["A","C","B"]` | FAIL | FAIL | Route must end at D. |
| 10 | phản hồi rỗng | `(rỗng)` | FAIL | FAIL | Response could not be parsed as one JSON array. |
| 11 | mảng rỗng | `[]` | FAIL | FAIL | Expected a non-empty JSON array of location names. |
| 12 | hai mảng nối nhau (nhiều đáp án) | `["A","B","D"]\n["A","C","B","D"]` | FAIL | FAIL | Response could not be parsed as one JSON array. |
| 13 | mảng lồng chứa hai đáp án | `[["A","B","D"],["A","C","B","D"]]` | FAIL | FAIL | Expected a non-empty JSON array of location names. |
| 14 | hai đáp án nối bằng chữ 'or' | `["A","B","D"] or ["A","C","B","D"]` | FAIL | FAIL | Response could not be parsed as one JSON array. |
| 15 | có câu giải thích kèm theo | `The cheapest route is ["A","B","D"] with cost 5.` | FAIL | FAIL | Response could not be parsed as one JSON array. |
| 16 | bọc trong khối markdown ```json | `'''json\n["A","B","D"]\n'''` | FAIL | FAIL | Response could not be parsed as one JSON array. |
| 17 | lặp đỉnh | `["A","C","B","B","D"]` | FAIL | FAIL | Route repeats a location. |
| 18 | địa điểm không có trên bản đồ | `["A","X","D"]` | FAIL | FAIL | No directed road from 'A' to 'X'. |
| 19 | viết thường tên địa điểm | `["a","b","d"]` | FAIL | FAIL | Route must start at A. |
| 20 | phần tử không phải chuỗi | `["A", 2, "D"]` | FAIL | FAIL | Expected a non-empty JSON array of location names. |
| 21 | object thay vì mảng | `{"route": ["A","B","D"], "cost": 5}` | FAIL | FAIL | Expected a non-empty JSON array of location names. |
| 22 | chuỗi JSON chứa mảng | `"[\"A\",\"B\",\"D\"]"` | FAIL | FAIL | Expected a non-empty JSON array of location names. |
| 23 | null | `null` | FAIL | FAIL | Expected a non-empty JSON array of location names. |
| 24 | mảng không có dấu nháy (lỗi model thật trong lượt chính thức) | `[ A, B, D ]` | FAIL | FAIL | Response could not be parsed as one JSON array. |
| 25 | tuyến chỉ có một điểm | `["A"]` | FAIL | FAIL | Route must end at D. |

Kết quả: 25/25 ca khớp nhãn mong đợi.
<!-- CASES:END -->

Qua 41 ca của cả hai người và 12 mẫu PASS được kiểm độc lập, chưa thấy phản hồi sai nào được chấp nhận.
