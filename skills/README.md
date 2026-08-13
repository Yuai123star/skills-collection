# Skills Collection



## 一览

| Skill | 说明 |
| --- | --- |
| [knowledge-compare-sheet](./knowledge-compare-sheet) | 从学习文本提取 2-4 个相近概念，生成忠实原文的 Markdown 对比表格。 |
| [code-security-review](./code-security-review) | 对 Python / PHP / C 代码片段做轻量静态安全审计，返回结构化漏洞发现与修复建议。 |
| [exam-question-generator](./exam-question-generator) | 从学习笔记生成 4-7 道单选 / 判断练习题，含题干、选项、正确答案和解析。 |

## 目录结构

```
skills/
├── knowledge-compare-sheet/   # 对比表格 Skill
│   ├── SKILL.md
│   ├── agents/openai.yaml
│   ├── compare_engine.py
│   ├── quick_validate.py
│   ├── .gitignore
│   └── README.md
├── code-security-review/      # 代码安全审计 Skill
│   ├── SKILL.md
│   ├── agents/openai.yaml
│   ├── audit_engine.py
│   ├── quick_validate.py
│   ├── .gitignore
│   └── README.md
├── exam-question-generator/   # 练习题生成 Skill
│   ├── SKILL.md
│   ├── agents/openai.yaml
│   ├── quick_validate.py
│   ├── .gitignore
│   └── README.md
└── README.md                  # 本文件（总索引）
```

## 快速验证

每个 Skill 都自包含一个 `quick_validate.py`，在各自目录下执行：

```bash
cd skills/knowledge-compare-sheet
python quick_validate.py          # 中文乱码: python -X utf8 quick_validate.py

cd ../code-security-review
python quick_validate.py          # 退出码 1 = 检出漏洞，属设计行为

cd ../exam-question-generator
python quick_validate.py
```

> 所有 Skill 未硬编码本地绝对路径，跨平台可用；`__pycache__/` 与运行产物 `results.json` 已被 `.gitignore` 排除。
