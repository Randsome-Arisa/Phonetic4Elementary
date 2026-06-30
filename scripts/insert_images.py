#!/usr/bin/env python3
"""将生成的配图自动插入到每个课程的 markdown 文件中"""
import re
from pathlib import Path

IMAGES_DIR = Path("/home/arisa/桌面/Phonetic4Elementary/images")
PROMPTS_FILE = Path("/home/arisa/桌面/Phonetic4Elementary/reference/image-prompts-collection.md")
LESSONS_DIR = Path("/home/arisa/桌面/Phonetic4Elementary/lessons")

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
                prompts.append({"lesson": current_lesson, "title": current_title})
        i += 1
    return prompts

def extract_lesson_num(lesson_str: str) -> str:
    m = re.search(r"第(\d+)课", lesson_str)
    return m.group(1) if m else "00"

def main():
    prompts = parse_prompts(PROMPTS_FILE)
    print(f"解析到 {len(prompts)} 个 prompt")

    # 获取图片文件列表
    images = sorted(IMAGES_DIR.glob("L*.png"))
    print(f"图片目录有 {len(images)} 个文件")

    if len(images) != len(prompts):
        print(f"⚠️ 数量不匹配: {len(images)} vs {len(prompts)}")
        return

    # 构建图片路径映射: lesson_num -> [image_paths]
    lesson_img_map: dict[str, list[Path]] = {}
    for img in images:
        # 文件名格式: L{lesson_num}_{title}.png
        ln = img.stem.split("_")[0][1:]  # "L01" → "01" → "1"
        ln = str(int(ln))  # "01" → "1"
        lesson_img_map.setdefault(ln, []).append(img)

    print(f"映像: {dict((k, len(v)) for k, v in sorted(lesson_img_map.items(), key=lambda x: int(x[0])))}")

    # 对每个课程文件处理
    total_inserted = 0
    for ln_str in sorted(lesson_img_map.keys(), key=int):
        lesson_file = LESSONS_DIR / f"lesson-{ln_str.zfill(2)}.md"
        if not lesson_file.exists():
            print(f"⚠️ 未找到课程文件: {lesson_file}")
            continue

        content = lesson_file.read_text(encoding="utf-8")
        imgs = lesson_img_map[ln_str]

        # 找到所有 🎨 配图提示 位置
        pattern = r'(> 🎨 \*\*配图提示（Image Prompt）\*\*：)'
        matches = list(re.finditer(pattern, content))
        print(f"  第{ln_str}课: {len(imgs)} 张图, {len(matches)} 个配图提示位")

        if len(imgs) > len(matches):
            print(f"  ⚠️ 图片数量 ({len(imgs)}) > 配图提示位 ({len(matches)})，仅插入前 {len(matches)} 张")

        # 从后往前替换（避免偏移量变化）
        result = content
        for idx in range(min(len(imgs), len(matches)) - 1, -1, -1):
            m = matches[idx]
            img_path = imgs[idx]
            rel_path = f"../images/{img_path.name}"

            # 简单描述作为 alt text
            alt = img_path.stem.split("_", 1)[1] if "_" in img_path.stem else "配图"

            # 在配图提示前面插入图片
            insert = f'![{alt}]({rel_path})\n\n{m.group(0)}'
            result = result[:m.start()] + insert + result[m.end():]

        if result != content:
            lesson_file.write_text(result, encoding="utf-8")
            inserted = min(len(imgs), len(matches))
            total_inserted += inserted
            print(f"  ✅ 已插入 {inserted} 张图")
        else:
            print(f"  ⏭️ 无需修改")

    print(f"\n✅ 总计插入 {total_inserted} 张配图到课程文件")

if __name__ == "__main__":
    main()
