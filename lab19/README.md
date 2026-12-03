# Lab 19 · Tìm tuyến giao hàng có chi phí thấp nhất

Nhóm BDT, Track 3, ngày 19.

| Họ tên | MSSV | Làm phần |
| --- | --- | --- |
| Nguyễn Đắc Thể | `2A202603529` | environment, lời giải tham chiếu, verifier, ghép bài |
| Phan Gia Bảo | `2A202603562` | prompt, runner gọi model, lọc dữ liệu, số liệu, tổng hợp README |

## Bài toán

Mỗi task là một bản đồ nhỏ, đường một chiều, có chi phí và có vài đường đang đóng. Model phải trả về tuyến rẻ nhất từ điểm đầu tới đích dưới dạng một mảng JSON, ví dụ `["A","B","D"]`. Đúng sai kiểm được hoàn toàn bằng code, và đề có sẵn mấy cái bẫy mà model nhỏ hay vấp (đi ngược chiều, đi qua đường đóng, chọn tuyến ít bước nhưng đắt hơn), nên model lúc đúng lúc sai.

## Environment và verifier

Mỗi bản đồ có 5–7 địa điểm, chi phí nguyên dương từ 1 đến 9, ít nhất một đường đóng và một đường mở một chiều. Bộ sinh tạo sẵn một tuyến mở từ điểm đầu đến đích. Cùng seed sinh lại cùng bản đồ. Bản đồ chỉ mô phỏng chi phí cố định và trạng thái đóng hoặc mở của từng chiều đường, chưa xét giao thông theo thời gian hay nhiều điểm giao.

Runner gọi `make_task(seed)` và gửi `start`, `goal`, `edges` cho model. `verify(task, raw_output)` chấm nguyên văn phản hồi và trả `(status, reason)`. Phản hồi phải là một mảng JSON chứa tên các địa điểm theo thứ tự, bắt đầu và kết thúc đúng, đi theo các cạnh mở đúng chiều và không lặp địa điểm. Verifier cộng chi phí từ bản đồ và so với chi phí nhỏ nhất do lời giải tham chiếu tìm bằng DFS. Mọi tuyến đồng hạng tối ưu đều đạt `PASS`. Runner ghi riêng `ERROR` khi lượt gọi model lỗi hoặc quá thời gian, lúc đó `raw_output` là `null`.

## Cách chạy

Python 3.10 trở lên, chỉ cần thư viện chuẩn. Model là `qwen2.5:1.5b`, file `qwen2.5-1.5b-instruct-q4_k_m.gguf` của repo `Qwen/Qwen2.5-1.5B-Instruct-GGUF`, chạy bằng `llama-server` của llama.cpp trên CPU. Runner gọi API kiểu OpenAI nên cũng dùng được Ollama (bỏ `--base-url`).

```bash
python -m unittest discover -s lab19 -p "test_*.py"     # kiểm thử, không cần model

hf download Qwen/Qwen2.5-1.5B-Instruct-GGUF qwen2.5-1.5b-instruct-q4_k_m.gguf --local-dir models
llama-server -m models/qwen2.5-1.5b-instruct-q4_k_m.gguf --alias qwen2.5:1.5b -c 2048 -t 2 --port 8080

python -m lab19.run_lab prompt --seed 0                  # xem prompt
python -m lab19.run_lab run --seeds 15-19 --runs 3 --out lab19/data/pilot --base-url http://127.0.0.1:8080/v1 --readme-block PILOT
python -m lab19.run_lab run --seeds 0-14 --runs 4 --base-url http://127.0.0.1:8080/v1 --readme-block STATS
python -m lab19.run_lab rescore --readme-block STATS     # chấm lại từ log, không gọi model
python -m lab19.run_lab cases --doc lab19/KIEM_THU_VERIFIER.md --readme-block CASES
```

Prompt có một system message `You reply with raw JSON only. Never use markdown or code fences.` và một user message liệt kê từng đường `X -> Y, cost c` (thêm `CLOSED` nếu đóng), điểm đầu, đích và yêu cầu trả đúng một mảng JSON. Cấu hình sinh: `temperature 0.7`, `top_p 0.9`, tối đa 128 token, seed mỗi lượt là `seed_task * 1000 + lượt`. Chạy dở thì thêm `--resume`; runner không ghi đè log đã có.

## Dữ liệu

Trong `lab19/data/`: `runs.jsonl` là mọi lượt chính thức (task đầy đủ, số lượt, prompt, model, cấu hình sinh, phản hồi nguyên văn, nhãn, lý do, chi phí tối ưu); `accepted.jsonl` là các lượt PASS, tức dataset giữ lại; `rejected.jsonl` là các lượt FAIL kèm lý do; `stats.json` là số liệu. Ba file sau luôn sinh lại từ `runs.jsonl`. Các thư mục `pilot*/` có cùng cấu trúc và không tính vào số chính thức.

## Số liệu

Tổng lượt = PASS + FAIL + ERROR. Tỷ lệ đậu = PASS / (PASS + FAIL), ghi "chưa tính được" nếu mẫu số bằng 0. Bảng do `run_lab.py` tự điền từ log.

<!-- STATS:START -->
Tính từ `lab19/data/runs.jsonl`, model qwen2.5:1.5b. Tính lại bằng lệnh `rescore`.

| Task | Lượt | PASS | FAIL | ERROR | Tỷ lệ đậu | Mẫu giữ lại | Task có cả PASS lẫn FAIL | Task toàn FAIL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15 | 60 | 12 | 48 | 0 | 12/60 = 20.0% | 12 | 8 | 7 |

FAIL theo nhóm lý do: đi đường không tồn tại hoặc ngược chiều 20; đi qua đường đóng 15; sai định dạng (không đọc được một mảng JSON) 10; sai điểm đầu hoặc đích 2; hợp lệ nhưng đắt hơn tối ưu 1.
<!-- STATS:END -->

Model giải đúng khoảng 1/5 số lần, và 8/15 task có cả lượt đúng lẫn sai trên cùng một đề. 7 task toàn FAIL dù task nào cũng có lời giải, nên đây là do model. Phần lớn lỗi là phạm luật bản đồ, chỉ 1 lượt đi đúng luật mà chưa rẻ nhất: model nhỏ này hỏng ở chỗ giữ ràng buộc trước khi tới chỗ tối ưu chi phí. 8/10 lượt sai định dạng là mảng không có dấu nháy kiểu `[ C, A, D ]`. Cả 12 mẫu PASS được kiểm lại bằng Bellman-Ford trên các cạnh mở và đều đúng.

### Pilot (seed 15–19, mỗi seed 3 lượt, không tính vào số chính thức)

| Lần | Model, prompt | PASS / FAIL | Sai định dạng | Log |
| --- | --- | --- | --- | --- |
| Thể | SmolLM2-135M, runner bản đầu | 0 / 15 | 15 | chưa đưa vào repo |
| v1 | qwen2.5:1.5b, chỉ user message | 0 / 15 | 14 | `data/pilot_v1/` |
| v2 | thêm câu cấm markdown vào user message | 0 / 15 | 13 | `data/pilot_v2/`, chạy lại y hệt ở `data/pilot_v2_chay_lai/` |
| v3 | chuyển chỉ dẫn "chỉ trả JSON" vào system message | 4 / 11 | 1 | `data/pilot/` |

Ở v1 model gần như luôn bọc mảng trong khối ```` ```json ````; bóc khối đó ra chấm thử (chỉ để chẩn đoán, không đổi nhãn) thì 4/14 lượt có tuyến tối ưu, nên nhóm sửa prompt chứ không nới verifier. Lần chạy lại v2 cho 15/15 phản hồi giống hệt từng ký tự, tức kết quả tái lập được trên cùng máy. Verifier giữ nguyên qua mọi lần; log v1 chưa có trường `prompt_version`, log v1 và v2 chưa có `system_prompt`, nhưng prompt của từng lượt đều được lưu nguyên văn.

<!-- PILOT:START -->
Tính từ `lab19/data/pilot/runs.jsonl`, model qwen2.5:1.5b. Tính lại bằng lệnh `rescore`.

| Task | Lượt | PASS | FAIL | ERROR | Tỷ lệ đậu | Mẫu giữ lại | Task có cả PASS lẫn FAIL | Task toàn FAIL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | 15 | 4 | 11 | 0 | 4/15 = 26.7% | 4 | 3 | 2 |

FAIL theo nhóm lý do: đi đường không tồn tại hoặc ngược chiều 7; đi qua đường đóng 2; lặp địa điểm 1; sai định dạng (không đọc được một mảng JSON) 1.
<!-- PILOT:END -->

## Thử lừa verifier

Thể thử 16 phản hồi trên task mẫu `A→D` trong `test_verifier.py`, Bảo thêm 25 ca trong `data/verifier_cases.json`, gồm một task `S→T` riêng cho lỗi đi ngược chiều (nếu coi đường là hai chiều thì tuyến sai rẻ hơn tuyến đúng). Các ca phủ: hai tuyến tối ưu khác nhau, đường đóng, ngược chiều, tuyến đắt hơn, sai điểm đầu hoặc đích, phản hồi rỗng, nhiều đáp án, câu giải thích kèm mảng, khối markdown, sai kiểu JSON, lặp điểm, tên viết thường và mảng không có dấu nháy (lỗi model thật gặp nhiều nhất). Kết quả: 16/16 và 25/25 khớp nhãn mong đợi, phản hồi lồng 2.000 cấp cũng bị FAIL mà chương trình không sập. Chưa tìm được phản hồi sai nào lọt qua. Bảng chi tiết: [KIEM_THU_VERIFIER.md](KIEM_THU_VERIFIER.md).

## Giới hạn

- Một model 1.5B, một prompt tiếng Anh; bản đồ 5–7 điểm tên chữ cái. Mẫu chỉ có tuyến cuối, không có lời giải từng bước.
- Chỉ 12 mẫu giữ lại từ 8 task, 4 lượt mỗi task: đủ minh họa quy trình, chưa đủ để huấn luyện.
- Verifier chấm định dạng chặt, nên một số mẫu bị loại có thể đúng tuyến nhưng sai cách viết. Xem lý do trong `rejected.jsonl` trước khi dùng lại.
- Prompt được chỉnh sau pilot. Pilot và lượt chính thức dùng seed khác nhau, nhưng tỷ lệ đậu vẫn có thể hơi lạc quan.
- Đổi phiên bản llama.cpp hay phần cứng thì phản hồi có thể khác; kiểm số bằng `rescore` trên log đã lưu.
- Lượt chính thức chạy ngày 3/12/2026, sau khung nộp 12:45–13:00, vì mất thời gian xử lý lỗi cài đặt: bản `llama-cpp-python` dựng sẵn bị lỗi `0xc000001d` trên AMD Ryzen 7 6800H (CPU không có AVX-512), nên nhóm build `llama-server` từ mã nguồn với `-DGGML_NATIVE=ON` trong máy ảo Linux trên cùng máy.

## Dùng trợ lý AI

Nhóm dùng trợ lý AI để phân tích đề, lập kế hoạch, hỗ trợ viết và kiểm thử code và README. Trợ lý AI cũng trực tiếp chạy các lệnh build llama.cpp, pilot và lượt chính thức trên máy của Bảo theo yêu cầu của Bảo. Phần AI viết, nhóm đã đọc lại, chạy thử và chịu trách nhiệm. Phản hồi trong dataset là của model ghi trong trường `model` của từng dòng log.
