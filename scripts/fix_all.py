#!/usr/bin/env python3
"""一键修复：
1. 清理 markdown 中错误插入的图片引用
2. 重新命名图片文件（加入序号前缀确保顺序）
3. 修复 generate_images.py
4. 重新插入正确的图片引用
"""
import re, sys
from pathlib import Path

IMAGES_DIR = Path("/home/arisa/桌面/Phonetic4Elementary/images")
PROMPTS_FILE = Path("/home/arisa/桌面/Phonetic4Elementary/reference/image-prompts-collection.md")
LESSONS_DIR = Path("/home/arisa/桌面/Phonetic4Elementary/lessons")
SCRIPT_FILE = Path("/home/arisa/桌面/Phonetic4Elementary/scripts/generate_images.py")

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

def extract_lesson_num(s: str) -> str:
    m = re.search(r"第(\d+)课", s)
    return m.group(1) if m else "00"

def clean_title(title: str) -> str:
    t = re.sub(r'^图片\d+[：:]?\s*', '', title)
    t = t.replace("/", "-").replace("：", "-").replace(":", "-")
    t = t.replace("？", "").replace(" ", "_")
    t = re.sub(r"[^\w一-鿿\-_]", "", t)
    t = re.sub(r"_+", "_", t).strip("_")
    return t[:30]

# ============================================================
# Step 1: 清理 markdown 中的错误图片引用
# ============================================================
print("=" * 60)
print("Step 1: 清理 markdown 中的图片引用")
print("=" * 60)

img_ref_pattern = re.compile(r'^!\[.*?\]\(\.\./images/.*?\.png\)\s*\n\n', re.MULTILINE)

for md_file in sorted(LESSONS_DIR.glob("*.md")):
    content = md_file.read_text(encoding="utf-8")
    cleaned = img_ref_pattern.sub("", content)
    removed = len(content.split("\n")) - len(cleaned.split("\n"))
    if removed > 0:
        md_file.write_text(cleaned, encoding="utf-8")
        print(f"  {md_file.name}: 清理了 ~{removed} 行")

# ============================================================
# Step 2: 重新命名图片（加入序号前缀）
# ============================================================
print("\n" + "=" * 60)
print("Step 2: 重新命名图片（{序号}_L{课程}_{标题}.png）")
print("=" * 60)

prompts = parse_prompts(PROMPTS_FILE)
print(f"解析到 {len(prompts)} 个 prompt")

existing = sorted(IMAGES_DIR.glob("L*.png"))
print(f"图片目录有 {len(existing)} 个文件")

if len(existing) != len(prompts):
    print(f"⚠️ 数量不匹配: {len(existing)} vs {len(prompts)}")
    if input("继续? [y/N]: ").strip() != "y":
        sys.exit(1)

# 构建重命名映射
renames = []
for idx, (img_path, prompt) in enumerate(zip(existing, prompts)):
    ln = extract_lesson_num(prompt["lesson"])
    title = clean_title(prompt["title"])
    new_name = f"{idx + 1:03d}_L{ln}_{title}.png"
    new_path = IMAGES_DIR / new_name
    if img_path != new_path:
        renames.append((img_path, new_path))

print(f"\n预览 (前5张):")
for old, new in renames[:5]:
    print(f"  {old.name}")
    print(f"  → {new.name}")
    print()
print(f"  ... 共 {len(renames)} 个文件")

if input("确认重命名? [y/N]: ").strip() == "y":
    for old, new in renames:
        old.rename(new)
    print(f"✅ 重命名完成")
else:
    print("跳过重命名")

# ============================================================
# Step 3: 修复 generate_images.py
# ============================================================
print("\n" + "=" * 60)
print("Step 3: 修复 generate_images.py 命名函数")
print("=" * 60)

script = SCRIPT_FILE.read_text(encoding="utf-8")

# 定位 sanitize_filename 函数并确保它正确
# 函数应该已经修复过了（不再包含"第第"问题），但文件命名需要加回序号
# 让我们检查一下当前的 sanitize_filename 调用方式

# 找 generate 循环中对 sanitize_filename 的调用
old_call = r"""        filename_base = sanitize_filename(item["lesson"], item["title"])"""
new_call = r"""        idx_str = f"{idx:03d}"
        filename_base = f"{idx_str}_{sanitize_filename(item['lesson'], item['title'])}"""

if old_call in script:
    script = script.replace(old_call, new_call)
    SCRIPT_FILE.write_text(script, encoding="utf-8")
    print("✅ generate_images.py 已修复（文件名现在包含序号前缀）")
else:
    print("⚠️ 未找到待替换的代码行，可能已修复")

# ============================================================
# Step 4: 重新插入正确的图片引用
# ============================================================
print("\n" + "=" * 60)
print("Step 4: 重新插入图片引用到 markdown")
print("=" * 60)

# 获取最新图片列表（按序号排序）
images = sorted(IMAGES_DIR.glob("*.png"))
print(f"图片目录有 {len(images)} 个文件")

# 按课程分组
lesson_img_map: dict[str, list[Path]] = {}
for img in images:
    # 文件名格式: {idx:03d}_L{lesson_num}_{title}.png
    stem = img.stem
    # 提取课程号 (L后面的数字)
    m = re.match(r'\d{3}_L(\d+)_', stem)
    if m:
        ln = str(int(m.group(1)))
        lesson_img_map.setdefault(ln, []).append(img)

total_inserted = 0
for ln_str in sorted(lesson_img_map.keys(), key=int):
    lesson_file = LESSONS_DIR / f"lesson-{ln_str.zfill(2)}.md"
    if not lesson_file.exists():
        print(f"  ⚠️ 未找到: {lesson_file}")
        continue

    content = lesson_file.read_text(encoding="utf-8")
    imgs = lesson_img_map[ln_str]

    # 找到所有 🎨 配图提示
    pattern = r'(> 🎨 \*\*配图提示（Image Prompt）\*\*：)'
    matches = list(re.finditer(pattern, content))

    if len(imgs) != len(matches):
        print(f"  第{ln_str}课: {len(imgs)} 张图 ← {len(matches)} 个位置")

    # 从后往前替换
    result = content
    n = min(len(imgs), len(matches))
    for i in range(n - 1, -1, -1):
        m = matches[i]
        img_path = imgs[i]
        rel_path = f"../images/{img_path.name}"
        alt = img_path.stem.split("_", 2)[-1] if "_" in img_path.stem else "配图"
        insert = f"![{alt}]({rel_path})\n\n{m.group(0)}"
        result = result[:m.start()] + insert + result[m.end():]

    if result != content:
        lesson_file.write_text(result, encoding="utf-8")
        total_inserted += n
        print(f"  ✅ 第{ln_str}课: 插入 {n} 张")

print(f"\n{'=' * 60}")
print(f"✅ 全部完成！")
print(f"   - 清理了错误插入的图片引用")
print(f"   - 重命名了 {len(renames)} 个图片文件")
print(f"   - 修复了 generate_images.py")
print(f"   - 重新插入了 {total_inserted} 张图片引用")
print(f"{'=' * 60}")
