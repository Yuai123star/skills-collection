# code-security-review

对 Python / PHP / C 代码片段做轻量静态安全审计的 Skill。返回结构化漏洞发现，每条包含位置、类型、严重度、置信度、解释和可落地的修复代码。

## 功能特点

- **三语言支持**：Python（AST 分析）、PHP（模式匹配）、C（模式匹配）
- **结构化输出**：每条发现含 `location` / `type` / `severity` / `confidence` / `explanation` / `fix_code`
- **只报可验证问题**：不臆测，不确定时标注「可能误报」并说明原因
- **零依赖**：纯 Python 标准库实现

## 暂不支持

- 完整项目级分析（仅片段）
- 运行时 / 动态分析
- Python / PHP / C 以外的语言

## 目录结构

```
code-security-review/
├── SKILL.md            # Skill 定义与约束
├── agents/openai.yaml  # OpenAI 调用配置（含 prompt_template）
├── audit_engine.py     # 离线审计引擎
├── quick_validate.py   # 校验脚本
└── README.md
```

## 使用方法

```bash
cd code-security-review
python quick_validate.py          # 中文乱码时: python -X utf8 quick_validate.py
```

退出码 `1` = 检出漏洞（设计行为）；`0` = 未检出。结果同时写入 `results.json`。

## 输入示例

```python
print(eval(user_input))
```

## 输出示例

```json
[
  {
    "location": "line 1",
    "type": "Insecure eval/exec",
    "severity": "High",
    "confidence": "high",
    "explanation": "使用 eval/exec 执行未验证的输入会导致任意代码执行。",
    "fix_code": "不要直接使用 eval/exec；如果需要解析表达式，使用 ast.literal_eval 或其他受限解析器。"
  }
]
```
