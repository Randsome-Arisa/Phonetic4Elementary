# 📋 手动生成配图指南

> 如果你不想用脚本，这里是一个完整的手动操作指南。

---

## 🏆 方案一：Qwen Image 2.0（推荐 — 免费无限量）

**网址**：https://chat.qwen.ai

### 操作步骤

1. 打开 https://chat.qwen.ai
2. 注册/登录（支付宝/淘宝账号即可）
3. 在对话框输入 prompt（支持中文+英文混合）
4. 生成的图片右键保存
5. **重要**：输入 `/image` 进入图片生成模式

### 优点
- 🆓 完全免费、无数量限制
- 🇨🇳 中文理解力好（prompt 中英文混合效果最佳）
- 🎨 图片质量 2026 年排名第一
- ✍️ 中文/英文文字渲染能力强

### 缺点
- 需要一张一张手动操作
- 无批量生成功能

### 适合生成
全部 48 张图片，按每天 5-10 张分批搞定。

---

## 🏆 方案二：Nano Banana 2（Google Gemini）

**网址**：https://gemini.google.com 或 Google AI Studio

### 操作步骤

1. 打开 Gemini 应用或网页
2. 确保使用 **Imagen 3** 或 **Nano Banana 2** 模型
3. 粘贴 prompt 并生成
4. 每句话可以生成一张图片

### 优点
- 🆓 免费（每天 ~15 张快速额度）
- 🧒 儿童风格表现好
- 👥 角色一致性支持好（最多 5 个角色）

### 缺点
- 需要科学上网 / Google 账号
- 每天免费额度有限

### 适合生成
重点图片：4 张海报 + 每课封面图（共约 20 张）

---

## 🏆 方案三：Replicate 网页端（API 的图形界面）

**网址**：https://replicate.com/black-forest-labs/flux-schnell

### 操作步骤

1. 打开 https://replicate.com/black-forest-labs/flux-schnell
2. 登录（可用 GitHub 账号）
3. 在网页界面粘贴 prompt
4. 点击 "Run" 生成
5. 下载图片

### 优点
- 💰 $0.003/张（$25 免费额度 → 8300+ 张）
- 🖥️ 不需要命令行，网页直接操作
- ⚡ FLUX Schnell 速度极快（1-2 秒/张）

### 缺点
- 同样是一张一张手动操作
- 英文界面

---

## 📅 推荐操作节奏

```
每天 15 分钟，7 天搞定：

Day 1: 打开 Qwen Image → 做第 1-2 课的 5 张图
Day 2: 做第 3-4 课的 5 张图
Day 3: 做第 5-7 课的 6 张图
Day 4: 做第 8-10 课的 7 张图
Day 5: 做第 11-13 课的 7 张图
Day 6: 做第 14-15 课的 6 张图
Day 7: 做第 16 课 + 4 张海报（共 12 张）
```

---

## 🎯 关键提示

1. **统一风格**：所有 prompt 末尾加上 `cartoon style, bright colors, warm pastel palette, educational illustration for children aged 10, clean simple lines`
2. **尺寸建议**：横版 4:3（1024×768）适合教程内插图，竖版 3:4（768×1024）适合海报
3. **批量操作**：Qwen Image 支持一次生成 4 张变体，可以挑最好的保存
4. **命名规范**：保存为 `lesson01_走进音标世界.png` 格式，方便后续对应
