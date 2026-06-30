#!/usr/bin/env python3
"""批量重命名图片 + 输出 markdown 图片插入映射"""
import os, re, sys
from pathlib import Path

IMAGES_DIR = Path("/home/arisa/桌面/Phonetic4Elementary/images")
PROMPTS_FILE = Path("/home/arisa/桌面/Phonetic4Elementary/reference/image-prompts-collection.md")

def parse_prompts(md_file: Path) -> list[dict]:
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
                prompts.append({"lesson": current_lesson, "title": current_title, "prompt": prompt_text})
        i += 1
    return prompts

def clean_title(title: str) -> str:
    """从图片标题提取简短描述"""
    # "图片1：音标=英语的"拼音""  → "音标等于英语的拼音"
    # "图片2：48个音标全家福"     → "48个音标全家福"
    t = re.sub(r'^图片\d+[：:]?\s*', '', title)
    t = t.replace("/", "-").replace("：", "-").replace(":", "-")
    t = t.replace("？", "").replace(" ", "_")
    t = re.sub(r"[^\w一-鿿\-_]", "", t)
    t = re.sub(r"_+", "_", t).strip("_")
    return t[:30]

def extract_lesson_num(lesson_str: str) -> str:
    m = re.search(r"第(\d+)课", lesson_str)
    return m.group(1) if m else "00"

def main():
    prompts = parse_prompts(PROMPTS_FILE)
    print(f"解析到 {len(prompts)} 个 prompt")

    # 获取现有文件列表（按编号排序）
    existing = sorted(IMAGES_DIR.glob("*.png"))
    print(f"图片目录中有 {len(existing)} 个文件")

    if len(existing) != len(prompts):
        print(f"⚠️ 数量不匹配: {len(existing)} vs {len(prompts)}")
        if input("继续? [y/N]: ").strip() != "y":
            return

    # 构建新名称
    renames = []
    for i, (img_path, prompt) in enumerate(zip(existing, prompts)):
        lesson_num = extract_lesson_num(prompt["lesson"])
        title = clean_title(prompt["title"])
        new_name = f"L{lesson_num}_{title}.png"
        renames.append((img_path, IMAGES_DIR / new_name, prompt))

    # 预览
    print("\n🔍 预览重命名:")
    for old, new, _ in renames[:5]:
        print(f"  {old.name}")
        print(f"  → {new.name}\n")
    print(f"  ... 共 {len(renames)} 个文件\n")

    # 确认
    if input("确认重命名? [y/N]: ").strip() != "y":
        print("跳过重命名")
    else:
        for old, new, _ in renames:
            if new.exists():
                print(f"⏭️ 跳过(已存在): {new.name}")
                continue
            old.rename(new)
        print(f"✅ 重命名完成 {len(renames)} 个文件")

    # 输出 markdown 图片插入映射
    print("\n" + "=" * 60)
    print("📝 Markdown 图片插入映射 (复制到对应课程文件):")
    print("=" * 60)

    # 按课程分组
    lesson_images = {}
    for old, new, prompt in renames:
        ln = extract_lesson_num(prompt["lesson"])
        if ln not in lesson_images:
            lesson_images[ln] = []
        rel_path = f"../images/{new.name}"
        lesson_images[ln].append((prompt, rel_path))

    for ln in sorted(lesson_images.keys(), key=int):
        print(f"\n## 第{ln}课 ({len(lesson_images[ln])} 张图):")
        for prompt, rel_path in lesson_images[ln]:
            short = prompt["title"].replace("：", "-")[:40]
            print(f'![{short}]({rel_path})')

if __name__ == "__main__":
    main()
