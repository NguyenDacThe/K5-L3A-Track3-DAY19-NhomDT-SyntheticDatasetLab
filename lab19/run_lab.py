"""Lab 19 - runner cho bài tìm tuyến giao hàng rẻ nhất.

Phần của Bảo: dựng prompt, gọi model, ghi log từng lượt, lọc dataset, tính số liệu.
Environment, lời giải tham chiếu và verifier nằm ở environment.py (phần của Thể).

Chạy từ thư mục gốc repo, kiểu nào cũng được:
    python -m lab19.run_lab ...
    python lab19/run_lab.py ...

Các lệnh:
    prompt   in task và prompt của một seed
    run      gọi model, ghi runs.jsonl, lọc accepted/rejected, tính số liệu
    rescore  chấm lại runs.jsonl đã có, không gọi model (bí danh: replay)
    import   nhập phản hồi lấy tay từ model khác
    cases    chạy ca thử verifier trong data/verifier_cases.json
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:  # python -m lab19.run_lab
    from .environment import make_task, solve, verify
except ImportError:  # python lab19/run_lab.py
    from environment import make_task, solve, verify

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
README = HERE / "README.md"
CASES_FILE = DATA_DIR / "verifier_cases.json"

PROMPT_VERSION = "v3"
# v3: thêm system message. Pilot v1 và v2 cho thấy chỉ dặn trong user prompt thì model
# vẫn bọc mảng trong ```json gần như mọi lượt (14/15 và 13/15 lượt sai định dạng).
SYSTEM_PROMPT = "You reply with raw JSON only. Never use markdown or code fences."
DEFAULT_MODEL = "qwen2.5:1.5b"
# API kiểu OpenAI: Ollama và llama.cpp server đều có, chỉ khác cổng
DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
# seed đã thống nhất với Thể: 0-14 chính thức, 15-19 pilot (test_verifier.py kiểm cả 20 seed)
OFFICIAL_SEEDS = "0-14"
PILOT_SEEDS = "15-19"

# cmd Windows mặc định không phải utf-8, in tiếng Việt sẽ lỗi
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


# ---------------- prompt ----------------

def build_prompt(task):
    # v2 (sau pilot v1): thêm câu cấm markdown, vì 14/15 lượt pilot v1 bọc mảng trong ```json.
    # Để prompt tiếng Anh: model 1.5B được train chủ yếu trên tiếng Anh, nên nhóm chọn
    # tiếng Anh cho chắc phần định dạng. Chưa so sánh với bản tiếng Việt.
    lines = []
    for e in task["edges"]:
        s = f"- {e['from']} -> {e['to']}, cost {e['cost']}"
        if e.get("closed"):
            s += ", CLOSED"
        lines.append(s)
    roads = "\n".join(lines)
    start, goal = task["start"], task["goal"]
    return (
        "You are planning a delivery route on a small map.\n"
        "Every road is one-way: \"X -> Y\" means you can drive from X to Y, but not from Y to X.\n"
        "Roads marked CLOSED cannot be used.\n\n"
        f"Roads:\n{roads}\n\n"
        f"Start: {start}\n"
        f"Destination: {goal}\n\n"
        f"Find the route from {start} to {goal} with the lowest total cost. "
        "Do not visit the same location twice.\n"
        "Reply with exactly one JSON array of location names in order, from the start to the "
        "destination. The format looks like [\"A\", \"B\", \"D\"] (this is only a format example).\n"
        "Do not use markdown or code blocks. Your whole reply must start with [ and end with ], "
        "with nothing before or after it."
    )


# ---------------- gọi model ----------------

def auth_headers(api_key):
    # chỉ cần khi gọi API online; key không bao giờ được ghi vào log
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


def check_server(base_url, model, api_key=None):
    """Trả về None nếu gọi được máy chủ. Thiếu model chỉ cảnh báo, vì llama.cpp đặt tên khác."""
    req = urllib.request.Request(base_url.rstrip("/") + "/models", headers=auth_headers(api_key))
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.load(r)
    except Exception as e:
        return f"Không kết nối được máy chủ model tại {base_url}: {e}"
    ids = [m.get("id") for m in data.get("data", [])]
    if ids and model not in ids:
        print(f"Cảnh báo: máy chủ không liệt kê model {model}, đang có: {', '.join(map(str, ids))}. "
              f"Với Ollama thì chạy: ollama pull {model}")
    return None


def build_messages(prompt):
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]


def call_model(base_url, model, prompt, gen, timeout, api_key=None):
    body = {
        "model": model,
        "messages": build_messages(prompt),
        "stream": False,
        **gen,
    }
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **auth_headers(api_key)},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)
    try:
        choice = out["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ValueError(f"Phản hồi API không có nội dung: {str(out)[:200]}")
    if not isinstance(content, str):
        raise ValueError("Nội dung phản hồi không phải chuỗi.")
    meta = {"finish_reason": choice.get("finish_reason"), "usage": out.get("usage")}
    return content, meta


# ---------------- log, lọc, số liệu ----------------

def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                sys.exit(f"{path} dòng {i} không phải JSON hợp lệ: {e}")
            # log cũ từ runner bản đầu của Thể dùng "attempt" và "generation_config"
            if "run" not in r and "attempt" in r:
                r["run"] = r.pop("attempt")
            if "generation" not in r and "generation_config" in r:
                r["generation"] = r.pop("generation_config")
            for key in ("task", "run", "raw_output", "status", "reason"):
                if key not in r:
                    sys.exit(f"{path} dòng {i} thiếu trường {key}")
            rows.append(r)
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# gom lý do FAIL của verifier (environment.py) thành nhóm, theo phần đầu câu lý do
FAIL_GROUPS = [
    ("Response could not be parsed", "sai định dạng (không đọc được một mảng JSON)"),
    ("Response must be text", "sai định dạng (không đọc được một mảng JSON)"),
    ("Expected a non-empty JSON array", "sai kiểu JSON"),
    ("Route must start", "sai điểm đầu hoặc đích"),
    ("Route must end", "sai điểm đầu hoặc đích"),
    ("Route repeats", "lặp địa điểm"),
    ("No directed road", "đi đường không tồn tại hoặc ngược chiều"),
    ("Road from", "đi qua đường đóng"),
    ("Route costs", "hợp lệ nhưng đắt hơn tối ưu"),
]


def fail_group(reason):
    for prefix, name in FAIL_GROUPS:
        if reason.startswith(prefix):
            return name
    return "khác"


def compute_stats(rows):
    counts = Counter(r["status"] for r in rows)
    p, f, err = counts.get("PASS", 0), counts.get("FAIL", 0), counts.get("ERROR", 0)
    per_task = defaultdict(Counter)
    for r in rows:
        per_task[r["task"]["task_id"]][r["status"]] += 1
    both = sorted(t for t, c in per_task.items() if c["PASS"] and c["FAIL"])
    only_pass = sum(c["PASS"] == c.total() for c in per_task.values())
    only_fail = sum(c["FAIL"] == c.total() for c in per_task.values())
    scored = p + f
    fail_reasons = Counter(r["reason"] for r in rows if r["status"] == "FAIL")
    fail_groups = Counter(fail_group(r["reason"]) for r in rows if r["status"] == "FAIL")
    error_reasons = Counter(r["reason"] for r in rows if r["status"] == "ERROR")
    return {
        "total_runs": len(rows),
        "PASS": p,
        "FAIL": f,
        "ERROR": err,
        "total_check": p + f + err == len(rows),
        "pass_rate": round(p / scored, 4) if scored else None,
        "kept_samples": p,
        "rejected_samples": f,
        "num_tasks": len(per_task),
        "tasks_with_pass_and_fail": len(both),
        "tasks_only_pass": only_pass,
        "tasks_only_fail": only_fail,
        "tasks_with_pass_and_fail_ids": both,
        "per_task": {t: dict(c) for t, c in sorted(per_task.items())},
        "fail_groups": fail_groups.most_common(),
        "fail_reasons": fail_reasons.most_common(),
        "error_reasons": error_reasons.most_common(),
        "models": sorted({r.get("model", "?") for r in rows}),
    }


def stats_markdown(st, label):
    if st["pass_rate"] is None:
        rate = "chưa tính được"
    else:
        rate = f"{st['PASS']}/{st['PASS'] + st['FAIL']} = {st['pass_rate'] * 100:.1f}%"
    out = [
        f"Tính từ `{label}`, model {', '.join(st['models']) or '-'}. Tính lại bằng lệnh `rescore`.",
        "",
        "| Task | Lượt | PASS | FAIL | ERROR | Tỷ lệ đậu | Mẫu giữ lại | Task có cả PASS lẫn FAIL | Task toàn FAIL |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        f"| {st['num_tasks']} | {st['total_runs']} | {st['PASS']} | {st['FAIL']} | {st['ERROR']} | {rate} "
        f"| {st['kept_samples']} | {st['tasks_with_pass_and_fail']} | {st['tasks_only_fail']} |",
    ]
    if not st["total_check"]:
        out += ["", "**Tổng lượt khác PASS + FAIL + ERROR. Kiểm tra lại log.**"]
    if st["fail_groups"]:
        groups = ", ".join(f"{name} ({n})" for name, n in st["fail_groups"])
        out += ["", f"Các nhóm lỗi của lượt FAIL gồm {groups}."]
    if st["error_reasons"]:
        reasons = ", ".join(f"{reason} ({n})" for reason, n in st["error_reasons"][:3])
        out += ["", f"Các lỗi gọi model thường gặp gồm {reasons}."]
    return "\n".join(out)


def replace_block(path, name, content):
    start, end = f"<!-- {name}:START -->", f"<!-- {name}:END -->"
    text = path.read_text(encoding="utf-8")
    if start not in text or end not in text:
        print(f"README không có khối {name}, bỏ qua bước cập nhật README.")
        return
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    path.write_text(head + start + "\n" + content + "\n" + end + tail, encoding="utf-8", newline="\n")
    print(f"Đã cập nhật khối {name} trong {path.name}.")


def export(out_dir, rows, update_readme_block=None, doc=README):
    out_dir = Path(out_dir)
    write_jsonl(out_dir / "accepted.jsonl", [r for r in rows if r["status"] == "PASS"])
    write_jsonl(out_dir / "rejected.jsonl", [r for r in rows if r["status"] == "FAIL"])
    st = compute_stats(rows)
    with open(out_dir / "stats.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    try:
        label = out_dir.resolve().relative_to(HERE.parent).as_posix()
    except ValueError:
        label = str(out_dir)
    md = stats_markdown(st, label + "/runs.jsonl")
    print(md)
    if update_readme_block:
        replace_block(Path(doc), update_readme_block, md)
    return st


def make_record(task, run, prompt, model, gen, raw, status, reason, extra=None):
    best = solve(task)
    rec = {
        "task": task,
        "run": run,
        "prompt": prompt,
        "system_prompt": SYSTEM_PROMPT,
        "prompt_version": PROMPT_VERSION,
        "model": model,
        "generation": gen,
        "raw_output": raw,
        "status": status,
        "reason": reason,
        # chi phí tối ưu theo lời giải tham chiếu, để người đọc dataset so nhanh
        "optimal_cost": best[1] if best else None,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if extra:
        rec.update(extra)
    return rec


# ---------------- lệnh ----------------

def parse_seeds(text):
    seeds = []
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            seeds.extend(range(int(a), int(b) + 1))
        elif part:
            seeds.append(int(part))
    if not seeds:
        sys.exit("Cần ít nhất một seed.")
    if len(set(seeds)) != len(seeds):
        sys.exit("Mỗi seed chỉ được ghi một lần.")
    return seeds


def cmd_prompt(args):
    task = make_task(args.seed)
    print(json.dumps(task, ensure_ascii=False))
    print("-" * 60)
    print("[system]", SYSTEM_PROMPT)
    print("[user]")
    print(build_prompt(task))


def pending_runs(rows, jobs, model, runs_path):
    """Validate the saved part of this experiment before appending any results."""
    pending = jobs.copy()
    for row in rows:
        key = (row["task"]["task_id"], row["run"])
        if key not in pending:
            sys.exit(f"{runs_path}: lượt {key} trùng hoặc nằm ngoài cấu hình chạy. Dùng --out khác.")
        task, prompt, generation = pending.pop(key)
        saved = (row["task"], row.get("prompt"), row.get("generation"), row.get("model"),
                 row.get("system_prompt"), row.get("prompt_version"))
        expected = (task, prompt, generation, model, SYSTEM_PROMPT, PROMPT_VERSION)
        if saved != expected:
            sys.exit(f"{runs_path}: lượt {key} dùng task, prompt hoặc cấu hình khác. Dùng --out khác.")
    return pending


def cmd_run(args):
    if args.runs < 1 or args.max_tokens < 1 or args.timeout <= 0:
        sys.exit("--runs, --max-tokens và --timeout phải dương.")
    if not 0 <= args.temperature <= 2 or not 0 <= args.top_p <= 1:
        sys.exit("--temperature phải nằm trong [0, 2] và --top-p trong [0, 1].")
    out_dir = Path(args.out)
    runs_path = out_dir / "runs.jsonl"

    jobs = {}
    for seed in parse_seeds(args.seeds):
        task = make_task(seed)
        prompt = build_prompt(task)
        for run in range(1, args.runs + 1):
            generation = {
                "temperature": args.temperature,
                "top_p": args.top_p,
                "max_tokens": args.max_tokens,
                "seed": seed * 1000 + run,
            }
            jobs[(task["task_id"], run)] = (task, prompt, generation)

    pending = jobs
    if runs_path.exists():
        if not args.resume:
            sys.exit(f"{runs_path} đã tồn tại. Thêm --resume để chạy tiếp, "
                     "hoặc đổi --out để không ghi đè log cũ.")
        rows = read_jsonl(runs_path)
        pending = pending_runs(rows, jobs, args.model, runs_path)
        print(f"Chạy tiếp: đã có {len(rows)} lượt trong {runs_path}")
        if not pending:
            export(out_dir, rows, args.readme_block, args.doc)
            return

    problem = check_server(args.base_url, args.model, args.api_key)
    if problem:
        sys.exit(problem)
    out_dir.mkdir(parents=True, exist_ok=True)

    total = len(jobs)
    completed = total - len(pending)
    with open(runs_path, "a", encoding="utf-8", newline="\n") as log:
        for n, (key, job) in enumerate(pending.items(), completed + 1):
            task_id, run = key
            task, prompt, gen = job
            t0 = time.monotonic()
            try:
                raw, meta = call_model(args.base_url, args.model, prompt, gen, args.timeout, args.api_key)
            except Exception as e:  # lỗi mạng, timeout, máy chủ trả lỗi...
                raw, status, reason = None, "ERROR", f"{type(e).__name__}: {e}"
                extra = {}
            else:
                status, reason = verify(task, raw)
                extra = {"api": meta}
            extra["latency_s"] = round(time.monotonic() - t0, 2)
            rec = make_record(task, run, prompt, args.model, gen, raw, status, reason, extra)
            # ghi ngay từng dòng, máy treo giữa chừng vẫn còn log
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            print(f"[{n}/{total}] {task_id} lượt {run}: {status} - {reason}")

    export(out_dir, read_jsonl(runs_path), args.readme_block, args.doc)


def cmd_rescore(args):
    """Đọc lại runs.jsonl, chấm lại bằng verifier hiện tại, không gọi model."""
    out_dir = Path(args.out)
    runs_path = out_dir / "runs.jsonl"
    if not runs_path.is_file():
        sys.exit(f"Không thấy {runs_path}")
    rows = read_jsonl(runs_path)
    changed = 0
    for r in rows:
        if r["raw_output"] is None:
            # lượt lỗi gọi model, không có gì để chấm
            if r["status"] != "ERROR" or not r["reason"]:
                sys.exit(f"{r['task']['task_id']} lượt {r['run']}: raw_output null "
                         "thì phải là ERROR và có lý do")
            continue
        status, reason = verify(r["task"], r["raw_output"])
        if (status, reason) != (r["status"], r["reason"]):
            changed += 1
            print(f"  đổi nhãn {r['task']['task_id']} lượt {r['run']}: "
                  f"{r['status']} -> {status} ({reason})")
            r["status"], r["reason"] = status, reason
    print(f"Chấm lại {len(rows)} lượt, {changed} lượt đổi nhãn.")
    if args.dry_run:
        print(stats_markdown(compute_stats(rows), str(runs_path)))
        return
    if changed:
        write_jsonl(runs_path, rows)
    export(out_dir, rows, args.readme_block, args.doc)


def cmd_import(args):
    """Nhập phản hồi lấy tay từ model miễn phí khác (mỗi lượt một phiên chat mới).

    Mỗi dòng file vào: {"seed": 0, "run": 1, "model": "...", "raw_output": "...", "source": "..."}
    Có dán system message vào phiên chat thì thêm "system_prompt": "...", không thì để trống.
    raw_output dán nguyên văn, kể cả khi model viết thừa chữ.
    """
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    runs_path = out_dir / "runs.jsonl"
    if runs_path.exists() and not args.append:
        sys.exit(f"{runs_path} đã tồn tại. Thêm --append nếu muốn ghi nối.")
    items = []
    with open(args.responses, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError as e:
                    sys.exit(f"{args.responses} dòng {i}: {e}")
    rows = []
    for item in items:
        task = make_task(item["seed"])
        prompt = build_prompt(task)
        raw = item.get("raw_output")
        gen = {"mode": "manual", "source": item.get("source", "")}
        manual = {"system_prompt": item.get("system_prompt")}
        if raw is None:
            rec = make_record(task, item["run"], prompt, item["model"], gen, None, "ERROR",
                              item.get("error", "không lấy được phản hồi"), manual)
        else:
            status, reason = verify(task, raw)
            rec = make_record(task, item["run"], prompt, item["model"], gen, raw, status, reason, manual)
        rows.append(rec)
    with open(runs_path, "a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Đã nhập {len(rows)} lượt vào {runs_path}")
    export(out_dir, read_jsonl(runs_path), args.readme_block, args.doc)


def run_cases(path=CASES_FILE):
    """Trả về list (ca, status, reason) để cả lệnh cases lẫn unittest dùng chung."""
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    tasks = spec["tasks"]
    return [(c, *verify(tasks[c["task"]], c["raw_output"])) for c in spec["cases"]]


def case_output_markdown(raw):
    shown = raw.replace("\n", "\\n") or "(rỗng)"
    if len(shown) > 50:
        shown = shown[:47] + "..."
    shown = shown.replace("|", "\\|")
    longest = max((len(match) for match in re.findall(r"`+", shown)), default=0)
    fence = "`" * (longest + 1)
    if shown.startswith("`") or shown.endswith("`") or (shown.startswith(" ") and shown.endswith(" ")):
        shown = f" {shown} "
    return f"{fence}{shown}{fence}"


def cmd_cases(args):
    results = run_cases(args.file)
    lines = [
        "| # | Ca thử | Phản hồi | Mong đợi | Thực tế | Lý do verifier trả về |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    wrong = 0
    for i, (c, status, reason) in enumerate(results, 1):
        ok = status == c["expected"]
        wrong += not ok
        name = c["name"].replace("|", "\\|").replace("`", "\\`")
        shown = case_output_markdown(c["raw_output"])
        mark = status if ok else f"**{status} (lệch)**"
        lines.append(f"| {i} | {name} | {shown} | {c['expected']} | {mark} | {reason} |")
    lines.append("")
    lines.append(f"Kết quả: {len(results) - wrong}/{len(results)} ca khớp nhãn mong đợi.")
    md = "\n".join(lines)
    print(md)
    if args.readme_block:
        replace_block(Path(args.doc), args.readme_block, md)
    return 1 if wrong else 0


def main():
    ap = argparse.ArgumentParser(description="Runner Lab 19: tuyến giao hàng rẻ nhất")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prompt", help="in task và prompt của một seed")
    p.add_argument("--seed", type=int, required=True)
    p.set_defaults(func=cmd_prompt)

    p = sub.add_parser("run", help="gọi model, ghi runs.jsonl rồi lọc")
    p.add_argument("--seeds", default=OFFICIAL_SEEDS,
                   help=f"vd {OFFICIAL_SEEDS} (chính thức), {PILOT_SEEDS} (pilot) hoặc 1,2,5")
    p.add_argument("--runs", type=int, default=4, help="số lượt mỗi task")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--base-url", default=DEFAULT_BASE_URL,
                   help="API kiểu OpenAI; llama.cpp server thường là http://127.0.0.1:8080/v1")
    p.add_argument("--api-key", default=os.environ.get("LAB19_API_KEY"),
                   help="chỉ cần cho API online; nên đặt qua biến môi trường LAB19_API_KEY")
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--top-p", type=float, default=0.9)
    p.add_argument("--max-tokens", type=int, default=128)
    p.add_argument("--timeout", type=float, default=120)
    p.add_argument("--out", default=str(DATA_DIR))
    p.add_argument("--resume", action="store_true", help="bỏ qua các lượt đã có trong runs.jsonl")
    p.add_argument("--readme-block", default=None, help="tên khối số liệu trong README cần cập nhật")
    p.add_argument("--doc", default=str(README), help="file markdown chứa khối cần cập nhật")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("rescore", aliases=["replay"], help="chấm lại runs.jsonl có sẵn, không gọi model")
    p.add_argument("--out", default=str(DATA_DIR), help="thư mục chứa runs.jsonl")
    p.add_argument("--dry-run", action="store_true", help="chỉ in, không ghi file")
    p.add_argument("--readme-block", default=None)
    p.add_argument("--doc", default=str(README), help="file markdown chứa khối cần cập nhật")
    p.set_defaults(func=cmd_rescore)

    p = sub.add_parser("import", help="nhập phản hồi lấy tay từ model khác")
    p.add_argument("--responses", required=True)
    p.add_argument("--out", default=str(DATA_DIR))
    p.add_argument("--append", action="store_true")
    p.add_argument("--readme-block", default=None)
    p.add_argument("--doc", default=str(README), help="file markdown chứa khối cần cập nhật")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("cases", help="chạy ca kiểm thử verifier đã chuẩn bị")
    p.add_argument("--file", default=str(CASES_FILE))
    p.add_argument("--readme-block", default=None)
    p.add_argument("--doc", default=str(README), help="file markdown chứa khối cần cập nhật")
    p.set_defaults(func=cmd_cases)

    args = ap.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
