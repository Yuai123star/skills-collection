"""Lightweight audit engine for Python, PHP, and C snippets.

Returns a list of findings where each finding contains:
- location (e.g., "line 3")
- type
- severity (Low/Medium/High)
- explanation
- fix_code (string with suggested fix)
- confidence (high/low)

Design: prefer AST-based checks for Python, regex/patterns for PHP and C.
"""
from __future__ import annotations
import ast
import re
from typing import List, Dict, Any


def analyze_code(code: str, language: str) -> List[Dict[str, Any]]:
    lang = language.lower()
    if lang == "python":
        return analyze_python(code)
    if lang == "php":
        return analyze_php(code)
    if lang == "c":
        return analyze_c(code)
    return []


# ---------------- Python analyzer ----------------
class _PyVisitor(ast.NodeVisitor):
    def __init__(self):
        self.findings = []

    def visit_Call(self, node: ast.Call):
        # detect eval/exec
        if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
            self.findings.append((node.lineno, "Insecure eval/exec", "High",
                                  "使用 eval/exec 执行未验证的输入会导致任意代码执行。",
                                  "不要直接使用 eval/exec；如果需要解析表达式，使用 ast.literal_eval 或其他受限解析器。示例：\nimport ast\ntry:\n    data = ast.literal_eval(user_input)\nexcept (ValueError, SyntaxError):\n    # 处理非法输入\n    pass",
                                  "high"))

        # detect subprocess.* with shell=True
        if isinstance(node.func, ast.Attribute):
            func_name = node.func.attr
            if func_name in ("Popen", "call", "run"):
                for kw in node.keywords:
                    if kw.arg == "shell":
                        if isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            self.findings.append((node.lineno, "Subprocess with shell=True", "High",
                                                  "使用 subprocess.* 时启用 shell=True 会导致命令注入风险。",
                                                  "尽量使用列表参数并将 shell=False；示例： subprocess.run([\"/bin/ls\", \"-la\"])",
                                                  "high"))

        # detect pickle.loads usage
        if isinstance(node.func, ast.Attribute) and node.func.attr == "loads":
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "pickle":
                self.findings.append((node.lineno, "Unsafe pickle.loads", "High",
                                      "pickle.loads 在处理不受信任数据时会导致任意代码执行。",
                                      "避免使用 pickle.loads 解析不可信输入。改用 json 或自定义安全反序列化方法。",
                                      "high"))

        # detect DB execute with string concatenation
        if isinstance(node.func, ast.Attribute) and node.func.attr in ("execute", "executemany"):
            if node.args:
                first = node.args[0]
                if isinstance(first, (ast.BinOp, ast.JoinedStr)):
                    self.findings.append((node.lineno, "Possible SQL concatenation in execute", "High",
                                          "在数据库 execute 中使用字符串拼接或 f-string 可能导致 SQL 注入。",
                                          "使用参数化查询： cursor.execute(\"SELECT * FROM users WHERE id=?\", (user_id,))",
                                          "high"))

        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign):
        # hardcoded password detection
        for target in node.targets:
            if isinstance(target, ast.Name) and re.search(r'pass(word|wd)|secret|token', target.id, re.I):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    self.findings.append((node.lineno, "Hardcoded credential", "Medium",
                                          f"变量 '{target.id}' 包含硬编码字符串，可能泄露凭据。",
                                          "将凭据移到环境变量或受保护的配置中；示例： import os\npassword = os.getenv('MY_APP_PASSWORD')",
                                          "high"))
        self.generic_visit(node)


def analyze_python(code: str) -> List[Dict[str, Any]]:
    try:
        tree = ast.parse(code)
    except Exception:
        # 如果无法解析为 AST，不做错误推断
        return []
    v = _PyVisitor()
    v.visit(tree)
    results = []
    for lineno, t, sev, expl, fix, conf in v.findings:
        results.append({
            "location": f"line {lineno}",
            "type": t,
            "severity": sev,
            "explanation": expl,
            "fix_code": fix,
            "confidence": conf,
        })
    return results


# ---------------- PHP analyzer (regex heuristics) ----------------
PHP_EVAL_RE = re.compile(r"\beval\s*\(", re.I)
PHP_SHELL_RE = re.compile(r"\b(system|exec|passthru|shell_exec)\s*\(", re.I)
PHP_SQL_CONCAT_RE = re.compile(r"\b(mysql_query|mysqli_query|pg_query)\s*\((.*?)\)", re.I | re.S)
PHP_USERVAR_RE = re.compile(r"\$_(GET|POST|REQUEST)\b")


def analyze_php(code: str) -> List[Dict[str, Any]]:
    results = []
    lines = code.splitlines()

    # first-pass: line-by-line checks
    for i, line in enumerate(lines, start=1):
        if PHP_EVAL_RE.search(line):
            results.append({
                "location": f"line {i}",
                "type": "Insecure eval",
                "severity": "High",
                "explanation": "使用 eval 处理用户输入可能导致任意代码执行。",
                "fix_code": "避免使用 eval；如果需要解析表达式，考虑受限解析或白名单方法。",
                "confidence": "high",
            })
        if PHP_SHELL_RE.search(line):
            results.append({
                "location": f"line {i}",
                "type": "System command execution",
                "severity": "High",
                "explanation": "直接执行系统命令会导致命令注入风险，尤其当命令包含用户输入时。",
                "fix_code": "使用严格参数化的函数，验证并白名单允许的命令或避免直接将用户输入传入系统命令。",
                "confidence": "high",
            })

    # detect variables that are assigned from user-controlled sources (simple heuristic)
    user_vars = set()
    assign_user_var_re = re.compile(r"\$([A-Za-z_]\w*)\s*=\s*([^;]+);")
    for m in assign_user_var_re.finditer(code):
        varname = m.group(1)
        rhs = m.group(2)
        if PHP_USERVAR_RE.search(rhs):
            user_vars.add(varname)

    # SQL concatenation heuristics: look for query functions
    for m in PHP_SQL_CONCAT_RE.finditer(code):
        arg = m.group(2)
        lineno = code[:m.start()].count('\n') + 1
        # case 1: inline user var in the call (e.g., mysql_query("...".$_GET['id']))
        if PHP_USERVAR_RE.search(arg) or re.search(r"\.\s*\$", arg):
            results.append({
                "location": f"line {lineno}",
                "type": "Possible SQL concatenation",
                "severity": "High",
                "explanation": "在数据库查询中直接使用 $_GET/$_POST 或字符串拼接用户输入可能导致 SQL 注入。",
                "fix_code": "使用参数绑定/预处理语句（例如 PDO 的 prepare + bindParam），不要直接拼接用户输入。",
                "confidence": "high",
            })
        else:
            # case 2: argument is a variable; if that variable was previously assigned from user input, flag it
            var_match = re.match(r"\s*\$([A-Za-z_]\w*)\s*$", arg)
            if var_match:
                varname = var_match.group(1)
                if varname in user_vars:
                    results.append({
                        "location": f"line {lineno}",
                        "type": "Possible SQL concatenation (via variable)",
                        "severity": "High",
                        "explanation": f"变量 ${varname} 在此前由用户输入组成，后用于数据库查询，可能导致 SQL 注入。",
                        "fix_code": "使用参数绑定/预处理语句（例如 PDO 的 prepare + bindParam），不要直接拼接用户输入。",
                        "confidence": "high",
                    })

    return results


# ---------------- C analyzer (simple patterns) ----------------
C_UNSAFE_FUNCS = [r"\bstrcpy\s*\(", r"\bgets\s*\(", r"\bscanf\s*\(\s*\"%s\"", r"\bstrcat\s*\("]
C_PRINTF_USER_RE = re.compile(r"\bprintf\s*\(\s*[^\"]")


def analyze_c(code: str) -> List[Dict[str, Any]]:
    results = []
    lines = code.splitlines()
    for i, line in enumerate(lines, start=1):
        for pat in C_UNSAFE_FUNCS:
            if re.search(pat, line):
                results.append({
                    "location": f"line {i}",
                    "type": "Unsafe C function usage",
                    "severity": "High",
                    "explanation": "检测到可能不安全的函数调用（例如 strcpy/gets/strcat），可能导致缓冲区溢出。",
                    "fix_code": "使用更安全的函数（如 strncpy/ fgets）并检查边界；例如 strncpy(dest, src, sizeof(dest)-1); dest[sizeof(dest)-1]=0;",
                    "confidence": "high",
                })
        # printf with user variable is hard to statically detect; look for printf(name) where name is not a string literal
        m = C_PRINTF_USER_RE.search(line)
        if m:
            results.append({
                "location": f"line {i}",
                "type": "Potential format string vulnerability",
                "severity": "Medium",
                "explanation": "直接将未受控字符串传入 printf-family 函数可能导致格式化字符串漏洞。",
                "fix_code": "确保使用 format string 常量并将用户输入作为参数： printf(\"%s\", user_input);",
                "confidence": "low",
            })
    return results


if __name__ == '__main__':
    # minimal smoke test when run directly
    sample = 'print(eval(user_input))\n'
    print(analyze_code(sample, 'python'))
