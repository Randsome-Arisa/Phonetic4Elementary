#!/usr/bin/env python3
"""
音标教程配图批量生成脚本
使用 Replicate API + FLUX Schnell / SDXL 模型
50+ 张图约 $0.15 — 新用户 $25 免费额度够跑 8000+ 张
"""

import os
import re
import time
import json
import sys
import argparse
import urllib.request
from pathlib import Path
from collections import deque

# ============================================================
# 配置
# ============================================================

# 从环境变量读取 API Token（推荐）或直接填写
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN", "")

# 模型选择
MODEL_CHOICES = {
    "flux-schnell": {
        "name": "black-forest-labs/flux-schnell",
        "cost_per_image": 0.003,
        "description": "⚡ FLUX Schnell — 最快最便宜，适合批量 ($0.003/张)",
    },
    "flux-dev": {
        "name": "black-forest-labs/flux-dev",
        "cost_per_image": 0.025,
        "description": "🎨 FLUX Dev — 质量更好 ($0.025/张)",
    },
    "sdxl": {
        "name": "stability-ai/sdxl:39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
        "cost_per_image": 0.003,
        "description": "🖼️ SDXL — 经典模型，社区支持好 ($0.003/张)",
    },
    "seedream-5-lite": {
        "name": "bytedance/seedream-5-lite",
        "cost_per_image": 0.035,
        "description": "🖼️ Seedream 5 Lite ($0.035/张)",
    },
}

# 输出目录
OUTPUT_DIR = Path(__file__).parent.parent / "images"
PROMPTS_FILE = Path(__file__).parent.parent / "reference" / "image-prompts-collection.md"

# 生成参数
DEFAULT_WIDTH = 1024
DEFAULT_HEIGHT = 768  # 4:3 横版
DEFAULT_NUM_INFERENCE_STEPS = 4  # FLUX Schnell 推荐 1-4


# ============================================================
# 速率限制器
# ============================================================

class RateLimiter:
    """Token bucket 速率限制器，防止 API 429 错误。

    参数:
        rpm: 每分钟最大请求数 (requests per minute)
        burst: 初始突发请求数（token bucket 的初始容量）
    """

    def __init__(self, rpm: int, burst: int = 1):
        self.rpm = rpm
        self.interval = 60.0 / rpm  # 每个请求之间的最小间隔
        self.burst = burst
        self.tokens = burst  # 当前可用 token 数
        self.last_refill = time.monotonic()
        self.request_times: deque[float] = deque()

    def _refill(self):
        """根据经过的时间补充 token"""
        now = time.monotonic()
        elapsed = now - self.last_refill
        new_tokens = elapsed / self.interval
        self.tokens = min(float(self.burst), self.tokens + new_tokens)
        self.last_refill = now

    def acquire(self) -> float:
        """获取一个请求许可。返回需要等待的秒数（0 = 可以立即发送）。"""
        self._refill()

        if self.tokens >= 1.0:
            self.tokens -= 1.0
            self.request_times.append(time.monotonic())
            return 0.0
        else:
            wait = self.interval * (1.0 - self.tokens)
            self.tokens = 0.0
            return wait

    def report_rate_limit(self):
        """API 返回了速率限制错误 — 消耗所有 token 并强制等待"""
        self.tokens = 0.0
        self.last_refill = time.monotonic()

    def eta(self, remaining: int) -> float:
        """估算完成剩余请求需要的秒数"""
        return remaining * self.interval


def parse_prompts(md_file: Path) -> list[dict]:
    """从 image-prompts-collection.md 中解析所有 prompt"""
    if not md_file.exists():
        print(f"[ERROR] 找不到 prompt 文件: {md_file}")
        sys.exit(1)

    content = md_file.read_text(encoding="utf-8")
    prompts = []

    current_lesson = ""
    current_title = ""

    lines = content.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()

        if line.startswith("## 第") and "课" in line:
            current_lesson = line.strip("# ")

        if line.startswith("### ") and ("图片" in line or "图" in line):
            current_title = line.strip("# ")

        if line.startswith("```"):
            prompt_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                prompt_lines.append(lines[i].strip())
                i += 1
            prompt_text = " ".join(prompt_lines).strip()
            if prompt_text and len(prompt_text) > 20:
                prompts.append(
                    {
                        "lesson": current_lesson,
                        "title": current_title,
                        "prompt": prompt_text,
                    }
                )
        i += 1

    return prompts


def sanitize_filename(lesson_str: str, title_str: str) -> str:
    """生成安全的文件名，格式: L{lesson_num}_{clean_title}.png

    Args:
        lesson_str: 课程名，如 "第1课：走进音标世界"
        title_str: 图片标题，如 "图片1：音标=英语的拼音"
    """
    # 提取课程编号
    lesson_match = re.search(r"第(\d+)课", lesson_str)
    lesson_num = lesson_match.group(1) if lesson_match else "00"

    # 从图片标题中提取描述（去掉"图片N："前缀）
    t = re.sub(r'^图片\d+[：:]?\s*', '', title_str)
    t = t.replace("/", "-").replace("：", "-").replace(":", "-")
    t = t.replace("？", "").replace(" ", "_")
    t = re.sub(r"[^\w一-鿿\-_]", "", t)
    t = re.sub(r"_+", "_", t).strip("_")
    t = t[:30]

    return f"L{lesson_num}_{t}"


def generate_image(
    prompt: str,
    model_name: str,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    num_inference_steps: int = DEFAULT_NUM_INFERENCE_STEPS,
    negative_prompt: str = "",
) -> str | None:
    """调用 Replicate API 生成一张图片，返回图片 URL"""
    try:
        import replicate
    except ImportError:
        print("[ERROR] 请先安装 replicate: pip install replicate")
        return None

    model_config = MODEL_CHOICES[model_name]
    model_id = model_config["name"]

    if "flux" in model_name:
        input_params = {
            "prompt": prompt,
            "width": width,
            "height": height,
            "num_inference_steps": num_inference_steps,
            "num_outputs": 1,
            "output_format": "png",
        }
        if negative_prompt:
            input_params["negative_prompt"] = negative_prompt
    else:
        input_params = {
            "prompt": prompt,
            "width": width,
            "height": height,
            "num_inference_steps": 30,
            "num_outputs": 1,
            "output_format": "png",
        }
        if negative_prompt:
            input_params["negative_prompt"] = negative_prompt

    try:
        output = replicate.run(model_id, input=input_params)
        if isinstance(output, list) and len(output) > 0:
            return str(output[0])
        elif isinstance(output, str):
            return output
        else:
            return str(output)
    except Exception as e:
        raise e


def download_image(url: str, filepath: Path) -> bool:
    """下载图片到本地"""
    try:
        urllib.request.urlretrieve(url, filepath)
        return True
    except Exception as e:
        print(f"  [ERROR] 下载失败: {e}")
        return False


def is_rate_limit_error(error: Exception) -> bool:
    """判断异常是否是速率限制错误"""
    msg = str(error).lower()
    return any(
        keyword in msg
        for keyword in [
            "rate limit",
            "ratelimit",
            "429",
            "too many requests",
            "requests per minute",
            "reduced to",
        ]
    )


def format_time(seconds: float) -> str:
    """将秒数格式化为可读字符串"""
    if seconds < 60:
        return f"{seconds:.0f}s"
    elif seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{int(m)}m{int(s)}s"
    else:
        h, r = divmod(seconds, 3600)
        m, s = divmod(r, 60)
        return f"{int(h)}h{int(m)}m{int(s)}s"


def main():
    parser = argparse.ArgumentParser(
        description="音标教程配图批量生成",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 预览所有 prompt
  python generate_images.py --dry-run

  # 每分钟 5 次请求（适配 Replicate 低额度账号限制）
  python generate_images.py --rpm 5 --burst 1

  # 每分钟 5 次请求，第 1 到 10 张
  python generate_images.py --rpm 5 --start 1 --end 10

  # 无速率限制（有高额度时使用）
  python generate_images.py --rpm 0
        """,
    )
    parser.add_argument(
        "--model",
        choices=list(MODEL_CHOICES.keys()),
        default="flux-schnell",
        help="选择模型 (默认: flux-schnell)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只解析 prompt 不实际生成",
    )
    parser.add_argument(
        "--start", type=int, default=1, help="从第几张开始 (默认: 1)"
    )
    parser.add_argument(
        "--end", type=int, default=0, help="到第几张结束 (0=全部)"
    )
    parser.add_argument(
        "--rpm",
        type=int,
        default=5,
        help="每分钟最大请求数，设为 0 则不限制 (默认: 5，适配低额度账号的 ~6 RPM 限制)",
    )
    parser.add_argument(
        "--burst",
        type=int,
        default=1,
        help="初始突发请求数，即 token bucket 容量 (默认: 1)",
    )
    parser.add_argument(
        "--token", type=str, default="", help="Replicate API Token"
    )
    parser.add_argument(
        "--style-prefix",
        type=str,
        default="",
        help="给所有 prompt 添加风格前缀，如 'cartoon style, bright colors for children'",
    )
    parser.add_argument(
        "--negative-prompt",
        type=str,
        default="ugly, deformed, scary, realistic, dark, creepy, complex background, text, watermark",
        help="负面提示词",
    )
    args = parser.parse_args()

    # 解析 prompt
    print("📖 正在解析 prompt 文件...")
    prompts = parse_prompts(PROMPTS_FILE)
    print(f"✅ 共解析到 {len(prompts)} 个 prompt\n")

    if not prompts:
        print("[ERROR] 未解析到任何 prompt，请检查文件格式")
        sys.exit(1)

    # 显示费用估算
    model_config = MODEL_CHOICES[args.model]
    selected = prompts[args.start - 1 : args.end if args.end > 0 else len(prompts)]
    total_cost = model_config["cost_per_image"] * len(selected)
    print(f"🎨 模型: {model_config['description']}")
    print(f"📊 本次生成: {len(selected)} 张")
    print(f"💰 预估费用: ${total_cost:.2f}")

    # 速率限制信息
    if args.rpm > 0:
        interval = 60.0 / args.rpm
        eta_seconds = (len(selected) - args.burst) * interval
        rate_limiter = RateLimiter(rpm=args.rpm, burst=args.burst)
        print(f"⏱️  速率限制: {args.rpm} 次/分钟 (间隔 {interval:.0f}s, 突发 {args.burst})")
        print(f"⏱️  预计总耗时: {format_time(eta_seconds)}")
    else:
        rate_limiter = None
        print(f"⏱️  速率限制: 无限制")
    print(f"📁 输出目录: {OUTPUT_DIR}")
    print()

    if args.dry_run:
        print("🔍 Dry Run 模式 — 仅显示 prompt，不生成图片:\n")
        for i, p in enumerate(selected):
            print(f"[{args.start + i}] {p['title']}")
            print(f"    课程: {p['lesson']}")
            print(f"    Prompt: {p['prompt'][:100]}...")
            print()
        return

    # 设置 API Token
    token = args.token or REPLICATE_API_TOKEN
    if not token:
        print("=" * 60)
        print("⚠️  未设置 Replicate API Token!")
        print("=" * 60)
        print()
        print("请通过以下方式之一设置:")
        print()
        print("  方式1 (推荐): 设置环境变量")
        print("    export REPLICATE_API_TOKEN='r8_xxxxxxxxxx'")
        print()
        print("  方式2: 命令行参数")
        print("    python generate_images.py --token r8_xxxxxxxxxx")
        print()
        print("获取 Token: https://replicate.com/account/api-tokens")
        print("新用户有 $25 免费额度！")
        print()
        sys.exit(1)

    os.environ["REPLICATE_API_TOKEN"] = token

    # 确认
    print("-" * 60)
    confirm = input("确认开始生成? [y/N]: ").strip().lower()
    if confirm != "y":
        print("❌ 已取消")
        return
    print()

    # 创建输出目录
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 逐个生成
    success_count = 0
    fail_count = 0
    skip_count = 0
    total_start = time.time()
    total = len(selected)

    for i, item in enumerate(selected):
        idx = args.start + i
        idx_str = f"{idx:03d}"
        filename_base = f"{idx_str}_{sanitize_filename(item['lesson'], item['title'])}
        filepath = OUTPUT_DIR / f"{idx:03d}_{filename_base}.png"

        # 跳过已存在的
        if filepath.exists():
            print(f"[{idx}/{len(prompts)}] ⏭️  跳过 (已存在): {filepath.name}")
            skip_count += 1
            continue

        # ============================================================
        # 速率限制等待
        # ============================================================
        if rate_limiter is not None:
            wait = rate_limiter.acquire()
            if wait > 0:
                remaining_after = total - i - 1 + skip_count
                eta_str = format_time(rate_limiter.eta(remaining_after)) if remaining_after > 0 else "完成"
                print(f"  ⏳ 速率限制: 等待 {wait:.0f}s (剩余 {remaining_after} 张, 预计 {eta_str})")
                time.sleep(wait)

        # ============================================================
        # 生成（带重试）
        # ============================================================
        print(f"[{idx}/{len(prompts)}] 🎨 {item['title']}")
        print(f"  课程: {item['lesson']}")
        print(f"  Prompt: {item['prompt'][:120]}...")

        full_prompt = item["prompt"]
        if args.style_prefix:
            full_prompt = f"{args.style_prefix}, {full_prompt}"

        max_retries = 3
        retry_delay = 15  # 遇到速率限制后的初始等待秒数
        url = None

        for attempt in range(max_retries):
            img_start = time.time()
            try:
                url = generate_image(
                    full_prompt,
                    args.model,
                    negative_prompt=args.negative_prompt,
                )
                break  # 成功，跳出重试循环
            except Exception as e:
                if is_rate_limit_error(e):
                    if rate_limiter is not None:
                        rate_limiter.report_rate_limit()
                    if attempt < max_retries - 1:
                        print(f"  ⚠️ 速率限制，{retry_delay}s 后重试 ({attempt + 1}/{max_retries})...")
                        time.sleep(retry_delay)
                        retry_delay *= 2  # 指数退避
                    else:
                        print(f"  ❌ 速率限制重试耗尽: {e}")
                else:
                    print(f"  ❌ API 错误: {e}")
                    break  # 非速率限制错误，不重试

        # 下载
        if url:
            if download_image(url, filepath):
                elapsed = time.time() - img_start
                remaining = total - i - 1 + skip_count
                if rate_limiter is not None and remaining > 0:
                    eta = format_time(rate_limiter.eta(remaining) + (time.time() - total_start))
                else:
                    eta = "完成"
                print(f"  ✅ 成功 ({elapsed:.1f}s, 剩余 {remaining}, 预计 {eta}) → {filepath.name}")
                success_count += 1
            else:
                print(f"  ⚠️ URL 获取成功但下载失败，URL: {url}")
                fail_count += 1
        else:
            print(f"  ❌ 生成失败")
            fail_count += 1

    # 总结
    total_elapsed = time.time() - total_start
    print()
    print("=" * 60)
    print("📊 生成完成!")
    print(f"  ✅ 成功: {success_count} 张")
    print(f"  ⏭️ 跳过: {skip_count} 张 (已存在)")
    print(f"  ❌ 失败: {fail_count} 张")
    print(f"  ⏱️ 总耗时: {format_time(total_elapsed)}")
    print(f"  📁 图片目录: {OUTPUT_DIR}")
    actual_cost = model_config["cost_per_image"] * success_count
    print(f"  💰 实际费用: ~${actual_cost:.2f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
