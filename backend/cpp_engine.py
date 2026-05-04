import os
import re
import shutil
import subprocess
import tempfile


class CppCodeEngine:
    def _compiler(self):
        for cmd in ("g++", "clang++"):
            if shutil.which(cmd):
                return cmd
        return None

    def _run_syntax_check(self, code):
        compiler = self._compiler()
        if not compiler:
            return None, "Compiler not found"

        with tempfile.NamedTemporaryFile(mode="w", suffix=".cpp", delete=False, encoding="utf-8") as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        try:
            proc = subprocess.run(
                [compiler, "-std=c++17", "-fsyntax-only", tmp_path],
                capture_output=True,
                text=True,
            )
            output = (proc.stderr or "") + "\n" + (proc.stdout or "")
            return proc.returncode, output
        finally:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    def _looks_like_python(self, code):
        code = code or ""
        python_signals = 0

        if re.search(r"^\s*def\s+\w+\s*\(", code, re.M):
            python_signals += 2
        if re.search(r"^\s*class\s+\w+", code, re.M):
            python_signals += 1
        if re.search(r"\bprint\s*\(", code):
            python_signals += 1
        if re.search(r"^\s*import\s+\S+", code, re.M):
            python_signals += 1
        if re.search(r"^\s*from\s+\S+\s+import\s+", code, re.M):
            python_signals += 1
        if "self." in code:
            python_signals += 1

        cpp_signals = 0
        if "#include" in code:
            cpp_signals += 2
        if "using namespace std" in code or "std::" in code:
            cpp_signals += 2
        if "cout <<" in code or "cin >>" in code:
            cpp_signals += 2
        if re.search(r"\bint\s+main\s*\(", code):
            cpp_signals += 2

        return python_signals > 0 and cpp_signals == 0

    def _normalize_main_signature(self, code, fixes):
        before = code

        code = re.sub(r"\bint\s+main\s*\(\s*\{", "int main() {", code)
        code = re.sub(r"\bint\s+main\s*\(\s*\)\s*\{", "int main() {", code)
        code = re.sub(r"\bint\s+main\s*\(\s*\)", "int main()", code)
        code = re.sub(r"\bint\s+main\s*\(\s*$", "int main()", code, flags=re.M)

        if code != before:
            fixes.append("Fixed main function syntax")
            if "int main(" in before:
                fixes.append("Fixed unmatched parentheses in main function")

        return code

    def detect_bugs(self, code):
        code = code or ""
        bugs = []

        if not code.strip():
            return False, [{"type": "input", "message": "No code provided", "line": None}]

        retcode, output = self._run_syntax_check(code)

        if retcode is not None:
            diag_re = re.compile(r"^(.*?):(\d+):(?:(\d+):)?\s*(error|warning):\s*(.*)$", re.M)
            for m in diag_re.finditer(output):
                bugs.append(
                    {
                        "type": m.group(4),
                        "message": m.group(5).strip(),
                        "line": int(m.group(2)),
                        "column": int(m.group(3)) if m.group(3) else None,
                    }
                )

            if retcode != 0 and not bugs:
                bugs.append(
                    {
                        "type": "compile_error",
                        "message": "C++ compilation failed, but diagnostics could not be parsed.",
                        "line": None,
                    }
                )

            return len(bugs) > 0, bugs

        lines = code.splitlines()
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            if not s or s.startswith("//") or s.startswith("#"):
                continue

            if re.match(r"^(int|double|float|char|bool|string|long|short|auto)\b", s) and not s.endswith((";", "{", "}", ":")):
                bugs.append(
                    {
                        "type": "syntax",
                        "message": "Missing semicolon after declaration.",
                        "line": idx,
                    }
                )
            elif re.match(r"^return\b", s) and not s.endswith(";"):
                bugs.append(
                    {
                        "type": "syntax",
                        "message": "Missing semicolon after return statement.",
                        "line": idx,
                    }
                )
            elif ("cout <<" in s or "cin >>" in s or "std::cout <<" in s or "std::cin >>" in s) and not s.endswith(";"):
                bugs.append(
                    {
                        "type": "syntax",
                        "message": "Missing semicolon after I/O statement.",
                        "line": idx,
                    }
                )
            elif re.match(r"^[A-Za-z_]\w*\s*=\s*.+$", s) and not s.endswith(";"):
                bugs.append(
                    {
                        "type": "syntax",
                        "message": "Missing semicolon after assignment.",
                        "line": idx,
                    }
                )

        if code.count("{") != code.count("}"):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Unmatched curly braces detected.",
                    "line": None,
                }
            )

        if code.count("(") != code.count(")"):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Unmatched parentheses detected.",
                    "line": None,
                }
            )

        return len(bugs) > 0, bugs

    def fix_code(self, code):
        code = (code or "").replace("\r\n", "\n").replace("\r", "\n")
        fixes = []

        # Safety guard: if Python-like code reaches here, do not mutate it as C++.
        if self._looks_like_python(code):
            return code, ["Skipped C++ fix (code looks like Python)"]

        # 1) Fix common broken main signatures first
        code = self._normalize_main_signature(code, fixes)

        needs_iostream = ("cout" in code or "cin" in code or "std::cout" in code or "std::cin" in code)
        has_iostream = "#include <iostream>" in code
        has_using = "using namespace std;" in code

        lines = code.split("\n")
        fixed_lines = []

        for idx, raw_line in enumerate(lines):
            line = raw_line.rstrip()
            s = line.strip()

            if not s:
                fixed_lines.append("")
                continue

            # Preserve comments and preprocessor lines
            if s.startswith("//") or s.startswith("#"):
                fixed_lines.append(line)
                continue

            # Keep block starters as-is
            if s.startswith(("if ", "for ", "while ", "switch ", "else", "do", "case ", "default:", "try", "catch")):
                fixed_lines.append(line)
                continue

            # Add semicolon for common statements
            needs_semicolon = False

            if re.match(r"^(const\s+)?(unsigned\s+)?(long\s+)?(short\s+)?(int|double|float|char|bool|string|auto)\b", s):
                needs_semicolon = True
            elif re.match(r"^return\b", s):
                needs_semicolon = True
            elif re.match(r"^(cout|cin|std::cout|std::cin)\b", s):
                needs_semicolon = True
            elif re.match(r"^[A-Za-z_]\w*\s*=\s*.+$", s):
                needs_semicolon = True
            elif re.match(r"^[A-Za-z_]\w*\s*\(.*\)$", s):
                needs_semicolon = True

            if needs_semicolon and not s.endswith((";", "{", "}", ":")):
                line = line + ";"
                fixes.append(f"Added semicolon on line {idx + 1}")

            fixed_lines.append(line)

        fixed_code = "\n".join(fixed_lines)

        # Add iostream if needed
        if needs_iostream and not has_iostream:
            fixed_code = "#include <iostream>\n" + fixed_code
            fixes.append("Added #include <iostream>")

        # Add using namespace std if needed and safe
        if needs_iostream and not has_using and "std::cout" not in fixed_code and "std::cin" not in fixed_code:
            if "#include <iostream>" in fixed_code:
                fixed_code = fixed_code.replace("#include <iostream>", "#include <iostream>\nusing namespace std;")
            else:
                fixed_code = "using namespace std;\n" + fixed_code
            fixes.append("Added using namespace std;")

        # Add return 0; before the last closing brace of main if missing
        if "int main" in fixed_code and "return 0;" not in fixed_code:
            last_brace = fixed_code.rfind("}")
            if last_brace != -1:
                fixed_code = fixed_code[:last_brace] + "    return 0;\n" + fixed_code[last_brace:]
                fixes.append("Added return 0; before main closing brace")
            else:
                fixed_code += "\n    return 0;\n}"
                fixes.append("Added return 0; and closing brace")

        # Balance curly braces conservatively
        open_braces = fixed_code.count("{")
        close_braces = fixed_code.count("}")
        if open_braces > close_braces:
            fixed_code += "\n" + ("}" * (open_braces - close_braces))
            fixes.append("Balanced curly braces")

        if not fixes:
            fixes = ["No automatic C++ fix applied"]

        return fixed_code, fixes

    def validate_fix(self, code):
        code = code or ""
        compiler = self._compiler()

        if compiler:
            retcode, _ = self._run_syntax_check(code)
            return retcode == 0

        return code.count("{") == code.count("}") and code.count("(") == code.count(")")

    def get_code_metrics(self, code):
        code = code or ""
        lines = [line for line in code.splitlines() if line.strip()]
        functions = len(re.findall(r"\b[A-Za-z_]\w*\s+[A-Za-z_]\w*\s*\([^)]*\)\s*\{", code))
        classes = len(re.findall(r"^\s*class\s+\w+", code, flags=re.M))
        complexity = len(re.findall(r"\b(if|else|for|while|switch|case|try|catch|return)\b", code))
        return {
            "functions": functions,
            "classes": classes,
            "lines_of_code": len(lines),
            "complexity": complexity,
        }