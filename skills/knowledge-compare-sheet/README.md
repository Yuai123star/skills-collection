# knowledge-compare-sheet

从学习笔记或技术文本中识别多个相近概念，生成忠实原文的 Markdown 对比表格（核心定义、相同点、不同点、适用场景）。信息全部来自输入文本，不虚构特性。

## 功能特点

- **忠于原文**：所有单元格内容可在原文中溯源，标注 `(S<n>)`
- **自动选概念**：识别 2-4 个相近、可对比的概念作为表格列
- **信息不足不硬凑**：缺维度删行；概念不足 2 个时不输出表格并说明
- **双路实现**：离线规则引擎 + LLM `prompt_template`

## 暂不支持

- PDF 解析 / 网页抓取 / 图片识别
- 跨文本联想对比（仅处理本次输入）

## 目录结构

```
knowledge-compare-sheet/
├── SKILL.md            # Skill 定义与约束
├── agents/openai.yaml  # OpenAI 调用配置（含 prompt_template）
├── compare_engine.py   # 离线规则引擎
├── quick_validate.py   # 校验脚本
└── README.md
```

## 使用方法

```bash
cd knowledge-compare-sheet
python quick_validate.py          # 中文乱码时: python -X utf8 quick_validate.py
```

内置编程语言、网络协议、API 设计、数据库四类样例，结果写入 `results.json`，输出 `SUMMARY: ALL PASS` 表示通过。

## 输入示例

```
装饰器通过 @ 语法包装函数；上下文管理器通过 with 管理资源。两者都能复用代码逻辑；装饰器适合加日志，上下文管理器适合自动释放文件。
```

## 输出示例

| 对比维度 | 装饰器 | 上下文管理器 |
| --- | --- | --- |
| 核心定义 | 通过 @ 语法包装函数 | 通过 with 管理资源 |
| 相同点 | 两者都能复用代码逻辑 | 两者都能复用代码逻辑 |
| 不同点 | 适合加日志 | 适合自动释放文件 |
| 适用场景 | 加日志 | 自动释放文件 |
