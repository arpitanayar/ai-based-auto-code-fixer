import ast
import re


class PythonCodeEngine:
    def detect_bugs(self, code):
        code = code or ""
        bugs = []

        if not code.strip():
            return False, [{"type": "input", "message": "No code provided", "line": None}]

        try:
            ast.parse(code)
        except SyntaxError as e:
            bugs.append(
                {
                    "type": "syntax",
                    "message": e.msg or "Syntax error",
                    "line": e.lineno,
                    "column": e.offset,
                }
            )

        lines = code.splitlines()
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue

            if re.match(r"^print\s+[^\(].*$", s):
                bugs.append(
                    {
                        "type": "syntax",
                        "message": "Use print(...) instead of print without parentheses.",
                        "line": idx,
                    }
                )

            if re.match(r"^(def|class|if|elif|else|for|while|try|except|with|async def)\b", s) and not s.endswith(":"):
                bugs.append(
                    {
                        "type": "syntax",
                        "message": "Missing ':' at end of statement.",
                        "line": idx,
                    }
                )

        unique = []
        seen = set()
        for bug in bugs:
            key = (bug.get("line"), bug.get("message"))
            if key not in seen:
                seen.add(key)
                unique.append(bug)

        return len(unique) > 0, unique

    def fix_code(self, code):
        code = (code or "").replace("\r\n", "\n").replace("\r", "\n")
        lines = code.split("\n")
        fixed_lines = []
        fixes = []
        indent_level = 0
        previous_was_blank = False

        def close_unmatched_parentheses(line):
            open_count = line.count("(")
            close_count = line.count(")")
            if open_count > close_count:
                return line + ")" * (open_count - close_count)
            return line

        for idx, raw_line in enumerate(lines):
            stripped = raw_line.strip()

            if not stripped:
                fixed_lines.append("")
                previous_was_blank = True
                continue

            if re.match(r"^(elif|else|except|finally)\b", stripped):
                indent_level = max(indent_level - 1, 0)

            if previous_was_blank and indent_level > 1:
                indent_level = max(indent_level - 1, 0)

            original_indent = len(raw_line) - len(raw_line.lstrip())

            if re.match(r"^(def|class|if|elif|else|for|while|try|except|with|async def)\b", stripped) and not stripped.endswith(":"):
                stripped += ":"
                fixes.append(f"Added ':' on line {idx + 1}")

            m = re.match(r"^print\s+(.+)$", stripped)
            if m and not stripped.startswith("print("):
                expr = m.group(1).strip()
                stripped = f"print({expr})"
                fixes.append(f"Fixed print on line {idx + 1}")

            stripped = close_unmatched_parentheses(stripped)

            new_indent = indent_level * 4
            if new_indent != original_indent:
                fixes.append(f"Fixed indentation on line {idx + 1}")

            fixed_lines.append((" " * new_indent) + stripped)

            if stripped.endswith(":"):
                indent_level += 1

            previous_was_blank = False

        fixed_code = "\n".join(fixed_lines)

        if not fixes:
            fixes = ["No automatic Python fix applied"]

        return fixed_code, fixes

    def validate_fix(self, code):
        try:
            ast.parse(code or "")
            return True
        except SyntaxError:
            return False

    def get_code_metrics(self, code):
        code = code or ""
        lines = [line for line in code.splitlines() if line.strip()]
        functions = len(re.findall(r"^\s*def\s+\w+\s*\(", code, flags=re.M))
        classes = len(re.findall(r"^\s*class\s+\w+", code, flags=re.M))
        complexity = len(
            re.findall(r"\b(if|elif|else|for|while|try|except|with|and|or|match|case)\b", code, flags=re.I)
        )

        return {
            "functions": functions,
            "classes": classes,
            "lines_of_code": len(lines),
            "complexity": complexity,
        }