---
name: code-security-review
description: 对 Python/PHP/C 代码片段做轻量静态安全审计，返回结构化发现（位置、类型、严重度、置信度、解释、修复代码）。粘贴代码片段并指定语言时调用。
---

# code-security-review

从用户提供的代码片段中识别可验证的安全漏洞，覆盖 Python、PHP、C 三种语言。只报告能在代码中直接定位证据的问题；不确定时标注「可能误报」并说明原因，不臆测、不凑数。

## 输入

- `code`（必填）：源代码片段
- `language`（必填）：`python` / `php` / `c`

## 输出

每个发现为一个结构化对象：

| 字段 | 说明 |
| --- | --- |
| location | 行号或位置描述 |
| type | 漏洞类型 |
| severity | Low / Medium / High |
| confidence | high / low |
| explanation | 为什么是问题 |
| fix_code | 可落地的具体修复代码 |

无问题时返回空列表，并说明「No issues found」。

## 检测能力

- **Python（AST 分析）**：`eval`/`exec`、`subprocess` 的 `shell=True`、`pickle.loads`、硬编码凭据等
- **PHP（模式匹配）**：`eval`、SQL 拼接、可疑注入点
- **C（模式匹配）**：`strcpy`/`gets`/`strcat` 等不安全函数

## 硬性约束

- 只报告可在代码中验证的漏洞，不补充外部推测
- 不确定时 `confidence=low` 并注明「可能误报」
- `fix_code` 必须是可直接使用的具体代码，不是泛泛建议

## 暂不支持

- 完整项目级分析（仅片段）
- 运行时 / 动态分析
- Python / PHP / C 以外的语言

## 本地实现与验证

附赠离线引擎 `audit_engine.py`（Python AST + 正则，无第三方依赖）与校验脚本 `quick_validate.py`：

```bash
cd skills2/code-security-review
python quick_validate.py     # Windows 控制台中文乱码时用: python -X utf8 quick_validate.py
```

脚本对 6 个预设样例（含漏洞与干净代码）跑审计，结果写入 `results.json`。

> 注意：退出码 `1` 表示**检出漏洞**（设计行为），不代表脚本出错；退出码 `0` 表示未检出。

引擎与 `agents/openai.yaml` 遵循同一套约束；LLM 驱动时由 `prompt_template` 保证，离线时由引擎保证。
