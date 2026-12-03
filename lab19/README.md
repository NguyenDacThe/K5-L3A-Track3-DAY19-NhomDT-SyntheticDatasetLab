# Lab 19 Tìm tuyến giao hàng có chi phí thấp nhất

**Nhóm BDT · L3A · Track 3** · Nguyễn Đắc Thể (`2A202603529`) và Phan Gia Bảo (`2A202603562`). [Đóng góp từng thành viên](../TEAM.md)

## Environment và verifier

Model tìm tuyến giao hàng rẻ nhất trên bản đồ một chiều có 5–7 địa điểm và một số đường đóng. Cùng seed sinh lại cùng bản đồ, mỗi bản đồ có ít nhất một tuyến mở. Model trả một mảng JSON như `["A","B","D"]`.

Verifier kiểm toàn bộ phản hồi, điểm đầu và đích, đỉnh lặp, chiều và trạng thái từng cạnh. Nó cộng chi phí từ bản đồ rồi đối chiếu với chi phí thấp nhất do DFS tìm được. Mọi tuyến đồng hạng tối ưu đều đạt. [Environment và verifier](environment.py) · [Runner](run_lab.py)

## Dataset và kết quả

Nhóm chạy Qwen2.5 Instruct 1.5B Q4_K_M trên CPU với `llama-server`. Lượt chính thức gồm seed `0–14`, mỗi task 4 lượt, temperature 0.7, top-p 0.9, tối đa 128 token và seed sinh `seed_task * 1000 + lượt`. Pilot v3 chạy trên 5 seed khác và đạt 4/15 lượt. [Thống kê pilot v3](data/pilot/stats.json)

[Log gốc](data/runs.jsonl) lưu bản đồ, prompt, cấu hình, phản hồi nguyên văn, nhãn và lý do. Từ log, runner xuất [mẫu đạt](data/accepted.jsonl), [mẫu bị loại](data/rejected.jsonl) và [thống kê](data/stats.json). Tỷ lệ đậu chỉ tính trên các lượt có phản hồi chấm được, theo công thức `PASS / (PASS + FAIL)`. Lỗi gọi model được ghi là `ERROR`.

<!-- STATS:START -->
Tính từ `lab19/data/runs.jsonl`, model qwen2.5:1.5b. Tính lại bằng lệnh `rescore`.

| Task | Lượt | PASS | FAIL | ERROR | Tỷ lệ đậu | Mẫu giữ lại | Task có cả PASS lẫn FAIL | Task toàn FAIL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15 | 60 | 12 | 48 | 0 | 12/60 = 20.0% | 12 | 8 | 7 |

Các nhóm lỗi của lượt FAIL gồm đi đường không tồn tại hoặc ngược chiều (20), đi qua đường đóng (15), sai định dạng (không đọc được một mảng JSON) (10), sai điểm đầu hoặc đích (2), hợp lệ nhưng đắt hơn tối ưu (1).
<!-- STATS:END -->

## Thử lừa verifier

**41/41 ca** khớp nhãn mong đợi. Hai tuyến chi phí 5 cùng đạt. Tuyến chi phí 2 đi qua đường đóng bị loại, cùng với tuyến ngược chiều, hai đáp án trong một phản hồi và JSON sai định dạng. Chi phí và tính hợp lệ của cả 12 mẫu đạt được đối chiếu độc lập bằng Bellman–Ford và các cạnh mở. [Ca thử và kết quả](KIEM_THU_VERIFIER.md)

## Chạy lại từ thư mục gốc

Kiểm thử và chấm lại chỉ cần Python 3.10 trở lên. Bỏ `--dry-run` để xuất lại các tệp lọc và thống kê từ log. [Lệnh sinh dữ liệu mới](../TEAM.md#bài-nộp-và-tái-tạo-thí-nghiệm)

```sh
python -m unittest discover -s lab19 -p "test_*.py"
python -m lab19.run_lab cases
python -m lab19.run_lab rescore --dry-run
```

## Giới hạn

Dataset gồm tuyến cuối trên bản đồ nhỏ có chi phí cố định, sinh từ một model và một prompt tiếng Anh. Nhóm giữ theo lượt, nên 12 mẫu tương ứng với 8 cặp task và tuyến khác nhau. Quy tắc JSON chặt có thể loại tuyến đúng nếu bọc trong Markdown. Lượt chính thức được ghi khoảng 14:00 ngày 03/12/2026 (UTC+7), sau khung nộp ghi trong đề. [Chi tiết thí nghiệm](../TEAM.md#bài-nộp-và-tái-tạo-thí-nghiệm)

Nhóm dùng trợ lý AI để phân tích đề, hỗ trợ viết và kiểm thử code, viết báo cáo và chạy thí nghiệm. [Chi tiết sử dụng](../TEAM.md#dùng-trợ-lý-ai)
