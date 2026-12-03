# Nhóm BDT thực hiện Lab 19

## Thông tin nhóm

- **Tên nhóm** BDT
- **Lớp** L3A · Track 3
- **Nơi nộp** [Repo GitHub của nhóm](https://github.com/NguyenDacThe/K5-L3A-Track3-DAY19-NhomDT-SyntheticDatasetLab), thư mục [lab19](lab19/)
- **Task** Tìm tuyến giao hàng có chi phí thấp nhất trên bản đồ có đường một chiều và đường đóng.

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
| 1 | Nguyễn Đắc Thể | `2A202603529` | Environment, lời giải tham chiếu, verifier và ghép bài |
| 2 | Phan Gia Bảo | `2A202603562` | Prompt, runner, sinh và lọc dataset, thống kê, tổng hợp README |

## NguyenDacThe-2A202603529

### Phần việc phụ trách

Bộ sinh task theo seed, lời giải tham chiếu bằng DFS, verifier và các kiểm thử của environment. [environment.py](lab19/environment.py) · [test_verifier.py](lab19/test_verifier.py)

### Đóng góp cụ thể

Verifier đọc nguyên văn một mảng JSON, kiểm điểm đầu, đích, đỉnh lặp, cạnh đúng chiều và trạng thái đường. Sau đó verifier cộng chi phí và so với lời giải tham chiếu. Trên bản đồ mẫu, hai tuyến chi phí 5 đều đạt. Tuyến `["A","C","D"]` bị loại dù rẻ hơn vì `C→D` đang đóng. Cả 16 ca khớp nhãn mong đợi. Ca lồng 2.000 cấp bị loại và chương trình tiếp tục chạy. [Kết quả từng ca](lab19/KIEM_THU_VERIFIER.md)

### Bằng chứng

Commit `d5d83e7`. Từ thư mục gốc, chạy `python -m unittest discover -s lab19 -p "test_verifier.py"`. Kiểm thử chấm 16 ca mẫu và đối chiếu chi phí tối ưu cho cả 20 seed bằng phép nới lỏng cạnh độc lập với DFS.

## PhanGiaBao-2A202603562

### Phần việc phụ trách

Prompt, runner gọi model, lưu phản hồi gốc, lọc PASS/FAIL, tổng hợp số liệu và mở rộng ca thử verifier. [run_lab.py](lab19/run_lab.py) · [test_runner.py](lab19/test_runner.py) · [verifier_cases.json](lab19/data/verifier_cases.json)

### Đóng góp cụ thể

Thử các phiên bản prompt trên seed `15–19`, mỗi seed 3 lượt. Ở v1, 14/15 phản hồi bị bọc trong khối Markdown. Khi bóc khối để chẩn đoán, 4 phản hồi có tuyến tối ưu. Nhóm điều chỉnh prompt và giữ nguyên tiêu chí chấm.

| Prompt | Thay đổi | PASS / FAIL | Lỗi định dạng | Log |
| --- | --- | --- | --- | --- |
| v1 | Chỉ dùng user message | 0 / 15 | 14 | [pilot v1](lab19/data/pilot_v1/runs.jsonl) |
| v2 | Nhắc trả JSON thô trong user message | 0 / 15 | 13 | [pilot v2](lab19/data/pilot_v2/runs.jsonl) · [lần chạy lại](lab19/data/pilot_v2_chay_lai/runs.jsonl) |
| v3 | Thêm system message yêu cầu chỉ trả JSON | 4 / 11 | 1 | [pilot v3](lab19/data/pilot/runs.jsonl) |

Lần chạy lại v2 cho 15/15 phản hồi giống nguyên văn trên cùng máy. Lượt chính thức dùng v3, seed `0–14`, 4 lượt mỗi task. Nhóm giữ **12/60** mẫu đạt, loại **48** mẫu và ghi lý do từng lượt. Trong 25 ca thử verifier do Bảo bổ sung, ca `["S","M","T"]` bị loại vì đường `M→T` không tồn tại dù có đường `T→M`. Cả 25 ca khớp nhãn mong đợi. [Kết quả từng ca](lab19/KIEM_THU_VERIFIER.md)

### Bằng chứng

Commit `35ff2a5`. Chạy `python -m lab19.run_lab rescore --dry-run` để tính lại số liệu chính thức từ [runs.jsonl](lab19/data/runs.jsonl). Đối chiếu với [accepted.jsonl](lab19/data/accepted.jsonl), [rejected.jsonl](lab19/data/rejected.jsonl) và [stats.json](lab19/data/stats.json).

## Bài nộp và tái tạo thí nghiệm

[README bài làm](lab19/README.md) tóm tắt điều kiện chấm, kết quả và giới hạn. [Rubric](RUBRIC.md)

Lượt chính thức dùng Qwen2.5 Instruct 1.5B Q4_K_M, tên model trong log là `qwen2.5:1.5b`. Nhóm chạy `llama-server` trên CPU trong máy ảo Linux sau khi bản dựng sẵn gặp lỗi khi khởi động. Log ghi lượt chính thức từ 13:59:07 đến 14:00:37 ngày 03/12/2026 (UTC+7), sau khung nộp 12:45–13:00 ghi trong đề. Các pilot và bản chạy lại v2 có log riêng. Phản hồi SmolLM2 thử ban đầu chưa được lưu trong repo.

Để sinh thêm dữ liệu, chuẩn bị Python 3.10 trở lên, Hugging Face CLI và `llama-server`. Tải model và mở máy chủ trong một terminal. [Tệp model](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) · [Tài liệu llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

```sh
hf download Qwen/Qwen2.5-1.5B-Instruct-GGUF qwen2.5-1.5b-instruct-q4_k_m.gguf --local-dir models
llama-server -m models/qwen2.5-1.5b-instruct-q4_k_m.gguf --alias qwen2.5:1.5b -c 2048 -t 2 --port 8080
```

Mở terminal thứ hai từ thư mục gốc. Hai lệnh dưới đây ghi vào thư mục mới. Nếu bị gián đoạn, chạy lại cùng cấu hình và thêm `--resume`. Khi muốn đổi model, prompt hoặc cấu hình sinh, dùng thư mục đầu ra khác.

```sh
python -m lab19.run_lab run --seeds 15-19 --runs 3 --base-url http://127.0.0.1:8080/v1 --out models/lab19-rerun/pilot
python -m lab19.run_lab run --seeds 0-14 --runs 4 --base-url http://127.0.0.1:8080/v1 --out models/lab19-rerun/official
```

## Dùng trợ lý AI

Thể dùng trợ lý AI để phân tích đề, lập kế hoạch và kiểm tra bài sau merge. Bảo dùng trợ lý AI hỗ trợ viết và kiểm thử code, README, dựng `llama-server` và chạy thí nghiệm. Phản hồi gốc trong dataset do model được ghi trong log sinh ra.
