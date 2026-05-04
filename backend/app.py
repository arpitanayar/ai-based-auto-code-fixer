import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

from cpp_engine import CppCodeEngine
from python_engine import PythonCodeEngine

try:
    from ai_fixer import fix_code_with_ai
except Exception:
    fix_code_with_ai = None


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "code_fixes.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)
CORS(app)

SUPPORTED_LANGUAGES = ["python", "javascript", "cpp"]

python_engine = PythonCodeEngine()
cpp_engine = CppCodeEngine()
ENABLE_AI_FALLBACK = os.getenv("ENABLE_AI_FALLBACK", "false").lower() in {"1", "true", "yes", "on"}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS code_fixes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                language TEXT NOT NULL,
                original_code TEXT NOT NULL,
                fixed_code TEXT NOT NULL,
                bugs_detected TEXT NOT NULL,
                fixes_applied TEXT NOT NULL,
                is_successful INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                rating INTEGER,
                feedback TEXT
            )
            """
        )
        conn.commit()


def normalize_language(language):
    if not language:
        return "unknown"
    language = language.strip().lower()
    if language == "auto":
        return "unknown"
    return language


def language_hint_score(code, language):
    code = code or ""
    score = 0

    if language == "python":
        if re.search(r"^\s*def\s+\w+\s*\(", code, re.M):
            score += 80
        if re.search(r"^\s*class\s+\w+", code, re.M):
            score += 60
        if re.search(r"^\s*from\s+\S+\s+import\s+", code, re.M):
            score += 40
        if re.search(r"^\s*import\s+\S+", code, re.M):
            score += 30
        if re.search(r"\bprint\s*\(", code) or re.search(r"\bprint\s+[^\(].*$", code, re.M):
            score += 50
        if "self." in code:
            score += 20
        if "range(" in code:
            score += 20
        if re.search(r"if __name__\s*==\s*['\"]__main__['\"]\s*:", code):
            score += 10

    elif language == "cpp":
        if "#include" in code:
            score += 80
        if "using namespace std" in code:
            score += 60
        if "std::" in code:
            score += 60
        if "cout <<" in code or "cin >>" in code:
            score += 50
        if re.search(r"\bint\s+main\s*\(", code):
            score += 40
        if re.search(r"\btemplate\s*<", code):
            score += 30
        if re.search(r"\bvector<", code):
            score += 20

    elif language == "javascript":
        if "console.log" in code:
            score += 70
        if re.search(r"^\s*(function|const|let|var)\b", code, re.M):
            score += 50
        if "=>" in code:
            score += 40
        if "document." in code or "window." in code:
            score += 20
        if re.search(r"\brequire\s*\(", code):
            score += 20
        if re.search(r"\bmodule\.exports\b", code):
            score += 10

    return score


def detect_language_from_code(code):
    code = code or ""
    scores = {
        "python": language_hint_score(code, "python"),
        "javascript": language_hint_score(code, "javascript"),
        "cpp": language_hint_score(code, "cpp"),
    }

    best_language = max(scores, key=scores.get)
    best_score = scores[best_language]

    if best_score == 0:
        return "unknown", 0.45

    confidence = min(0.99, 0.50 + (best_score / 500.0))
    return best_language, round(confidence, 2)


def resolve_language(code, requested_language=None):
    requested_language = normalize_language(requested_language)
    if requested_language in SUPPORTED_LANGUAGES:
        return requested_language
    detected, _ = detect_language_from_code(code)
    return detected


def get_metrics(code, language):
    lines = [line for line in (code or "").splitlines() if line.strip()]
    complexity_keywords = r"\b(if|elif|else|for|while|switch|case|try|except|catch|finally|return)\b"
    functions = len(re.findall(r"^\s*(def|function|async function)\b", code or "", flags=re.M))
    classes = len(re.findall(r"^\s*class\b", code or "", flags=re.M))
    complexity = len(re.findall(complexity_keywords, code or "", flags=re.I))
    return {
        "functions": functions,
        "classes": classes,
        "lines_of_code": len(lines),
        "complexity": complexity,
        "language": language,
    }


def analyze_python(code):
    import ast

    bugs = []
    code = code or ""

    if not code.strip():
        return bugs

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

    for idx, line in enumerate(code.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if re.match(r"^print\s+[^\(].*$", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Use print(...) instead of print without parentheses.",
                    "line": idx,
                }
            )

        if re.match(r"^(def|class|if|elif|else|for|while|try|except|with|async def)\b", stripped) and not stripped.endswith(":"):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing ':' at the end of the statement.",
                    "line": idx,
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

    if code.count("[") != code.count("]"):
        bugs.append(
            {
                "type": "syntax",
                "message": "Unmatched square brackets detected.",
                "line": None,
            }
        )

    unique = []
    seen = set()
    for bug in bugs:
        key = (bug.get("line"), bug.get("message"))
        if key not in seen:
            seen.add(key)
            unique.append(bug)

    return unique


def analyze_javascript(code):
    bugs = []
    code = code or ""

    for idx, line in enumerate(code.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*") or stripped.startswith("*/"):
            continue

        if stripped.endswith((";", "{", "}", ":", ",")):
            continue

        if re.match(r"^(const|let|var)\b", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon at the end of variable declaration.",
                    "line": idx,
                }
            )
        elif re.match(r"^return\b", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon after return statement.",
                    "line": idx,
                }
            )
        elif re.match(r"^console\.log\(", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon after console.log statement.",
                    "line": idx,
                }
            )
        elif re.match(r"^[\w$.]+\s*\(.*\)$", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon after function call.",
                    "line": idx,
                }
            )
        elif re.match(r"^[\w$]+\s*=\s*.+$", stripped):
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

    return bugs


def analyze_cpp(code):
    bugs = []
    code = code or ""

    for idx, line in enumerate(code.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("#"):
            continue

        if stripped.endswith((";", "{", "}", ":")):
            continue

        if re.match(r"^(int|double|float|char|string|bool|long|short|auto)\b", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon after declaration.",
                    "line": idx,
                }
            )
        elif re.match(r"^return\b", stripped):
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon after return statement.",
                    "line": idx,
                }
            )
        elif "cout <<" in stripped or "cin >>" in stripped or "std::cout <<" in stripped or "std::cin >>" in stripped:
            bugs.append(
                {
                    "type": "syntax",
                    "message": "Missing semicolon after I/O statement.",
                    "line": idx,
                }
            )
        elif re.match(r"^[\w:<>]+\s+\w+\s*=\s*.+$", stripped):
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

    return bugs


def detect_bugs_for_language(language, code):
    if language == "python":
        _, bugs = python_engine.detect_bugs(code)
        return bugs
    if language == "cpp":
        _, bugs = cpp_engine.detect_bugs(code)
        return bugs
    if language == "javascript":
        return analyze_javascript(code)
    return []


def analyze_code_internal(code, language=None):
    language = normalize_language(language)
    if language == "unknown":
        language, _ = detect_language_from_code(code)

    if language == "python":
        bugs = analyze_python(code)
    elif language == "javascript":
        bugs = analyze_javascript(code)
    elif language == "cpp":
        bugs = analyze_cpp(code)
    else:
        bugs = []

    return {
        "language": language,
        "has_errors": len(bugs) > 0,
        "bugs": bugs,
        "metrics": get_metrics(code, language),
    }


def run_fix_for_language(language, code):
    if language == "python":
        return fix_python(code)
    if language == "javascript":
        return fix_javascript(code)
    if language == "cpp":
        return fix_cpp(code)
    return code, ["No automatic fix applied"]


def choose_best_fix(code, candidate_languages, detected_language=None):
    original_code = code or ""
    candidates = []

    for lang in candidate_languages:
        fixed_code, fixes_applied = run_fix_for_language(lang, original_code)
        bugs = detect_bugs_for_language(lang, fixed_code)
        bug_count = len(bugs)
        is_valid = bug_count == 0

        score = language_hint_score(original_code, lang)
        if is_valid:
            score += 1000
        score -= bug_count * 100

        if fixed_code.strip() != original_code.strip():
            score += 25

        if detected_language and lang == detected_language:
            score += 20

        candidates.append(
            {
                "language": lang,
                "fixed_code": fixed_code,
                "fixes_applied": fixes_applied,
                "bug_count": bug_count,
                "is_valid": is_valid,
                "score": score,
            }
        )

    candidates.sort(key=lambda x: (not x["is_valid"], x["bug_count"], -x["score"]))
    return candidates[0], candidates


def fix_python(code):
    return python_engine.fix_code(code)


def fix_javascript(code):
    code = (code or "").replace("\r\n", "\n").replace("\r", "\n")
    fixes = []
    fixed_lines = []

    for idx, raw_line in enumerate(code.splitlines(), start=1):
        line = raw_line.rstrip()
        stripped = line.strip()
        indent = raw_line[: len(raw_line) - len(raw_line.lstrip())]

        if not stripped:
            fixed_lines.append("")
            continue

        if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*") or stripped.startswith("*/"):
            fixed_lines.append(line)
            continue

        if stripped.endswith((";", "{", "}", ":", ",")):
            fixed_lines.append(line)
            continue

        should_add_semicolon = (
            re.match(r"^(const|let|var)\b", stripped)
            or re.match(r"^return\b", stripped)
            or re.match(r"^console\.log\(", stripped)
            or re.match(r"^[A-Za-z_$][\w$]*\s*\(.*\)$", stripped)
            or re.match(r"^[A-Za-z_$][\w$]*\s*=\s*.+$", stripped)
        )

        if should_add_semicolon:
            line = line + ";"
            fixes.append(f"Added semicolon on line {idx}")

        fixed_lines.append(indent + line.strip())

    return "\n".join(fixed_lines), fixes or ["No automatic JavaScript fix applied"]


def fix_cpp(code):
    return cpp_engine.fix_code(code)


def store_fix(session_id, language, original_code, fixed_code, bugs_detected, fixes_applied, is_successful):
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO code_fixes
            (session_id, language, original_code, fixed_code, bugs_detected, fixes_applied, is_successful, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                language,
                original_code,
                fixed_code,
                json.dumps(bugs_detected),
                json.dumps(fixes_applied),
                1 if is_successful else 0,
                utc_now(),
            ),
        )
        conn.commit()
        return cursor.lastrowid


def serialize_fix(row):
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "language": row["language"],
        "original_code": row["original_code"],
        "fixed_code": row["fixed_code"],
        "bugs_detected": json.loads(row["bugs_detected"] or "[]"),
        "fixes_applied": json.loads(row["fixes_applied"] or "[]"),
        "is_successful": bool(row["is_successful"]),
        "created_at": row["created_at"],
        "rating": row["rating"],
        "feedback": row["feedback"],
    }


@app.route("/", methods=["GET"])
def root():
    return jsonify(
        {
            "service": "AI Code Auto-Fixer API",
            "status": "running",
            "version": "1.0.0",
            "hint": "Use /api/v1/health or /api/health",
        }
    )


@app.route("/health", methods=["GET"])
@app.route("/api/health", methods=["GET"])
@app.route("/api/v1/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "timestamp": utc_now()}), 200


@app.route("/detect-language", methods=["POST"])
@app.route("/api/detect-language", methods=["POST"])
@app.route("/api/v1/detect-language", methods=["POST"])
def detect_language():
    payload = request.get_json(silent=True) or {}
    code = payload.get("code", "")

    if not code.strip():
        return jsonify({"error": "Missing code field"}), 400

    language, confidence = detect_language_from_code(code)
    return jsonify(
        {
            "language": language,
            "confidence": confidence,
            "supported_languages": SUPPORTED_LANGUAGES,
        }
    ), 200


@app.route("/analyze", methods=["POST"])
@app.route("/api/analyze", methods=["POST"])
@app.route("/api/v1/analyze", methods=["POST"])
def analyze():
    payload = request.get_json(silent=True) or {}
    code = payload.get("code", "")
    language = payload.get("language")

    if not code.strip():
        return jsonify({"error": "Missing code field"}), 400

    result = analyze_code_internal(code, language)
    if result["language"] == "unknown":
        return jsonify(
            {
                "error": "Unknown programming language",
                "supported": SUPPORTED_LANGUAGES,
            }
        ), 400

    return jsonify(result), 200


@app.route("/fix", methods=["POST"])
@app.route("/api/fix", methods=["POST"])
@app.route("/api/v1/fix", methods=["POST"])
def fix():
    payload = request.get_json(silent=True) or {}
    code = payload.get("code", "")
    requested_language = payload.get("language")
    session_id = payload.get("session_id") or str(uuid.uuid4())

    if not code.strip():
        return jsonify({"error": "Missing code field"}), 400

    requested_language = normalize_language(requested_language)
    detected_language, confidence = detect_language_from_code(code)

    manual_mode = requested_language in SUPPORTED_LANGUAGES

    if manual_mode:
        language = requested_language
        fixed_code, fixes_applied = run_fix_for_language(language, code)
        candidates = [
            {
                "language": language,
                "fixed_code": fixed_code,
                "fixes_applied": fixes_applied,
                "bug_count": len(detect_bugs_for_language(language, fixed_code)),
                "is_valid": len(detect_bugs_for_language(language, fixed_code)) == 0,
                "score": language_hint_score(code, language),
            }
        ]
    else:
        candidate_languages = []
        if detected_language in SUPPORTED_LANGUAGES:
            candidate_languages.append(detected_language)
        for lang in SUPPORTED_LANGUAGES:
            if lang not in candidate_languages:
                candidate_languages.append(lang)

        best, candidates = choose_best_fix(
            code,
            candidate_languages,
            detected_language if detected_language in SUPPORTED_LANGUAGES else None,
        )
        language = best["language"]
        fixed_code = best["fixed_code"]
        fixes_applied = best["fixes_applied"]

    original_bugs = detect_bugs_for_language(language, code)
    final_bugs = detect_bugs_for_language(language, fixed_code)
    is_valid = len(final_bugs) == 0

    if ENABLE_AI_FALLBACK and fix_code_with_ai is not None:
        try:
            if not is_valid:
                ai_input = fixed_code if fixed_code and fixed_code.strip() else code
                ai_fixed = fix_code_with_ai(ai_input, language)

                if ai_fixed and ai_fixed.strip():
                    if ai_fixed.strip() != fixed_code.strip():
                        fixed_code = ai_fixed
                        fixes_applied.append("Fixed using AI")

                        final_bugs = detect_bugs_for_language(language, fixed_code)
                        is_valid = len(final_bugs) == 0
                    else:
                        fixes_applied.append("AI fallback applied but did not change code")
                else:
                    fixes_applied.append("AI fallback returned empty code")

        except Exception as e:
            fixes_applied.append(f"AI skipped: {str(e)}")

    fix_id = store_fix(
        session_id=session_id,
        language=language,
        original_code=code,
        fixed_code=fixed_code,
        bugs_detected=original_bugs,
        fixes_applied=fixes_applied,
        is_successful=is_valid,
    )

    return jsonify(
        {
            "language": language,
            "detected_language": detected_language,
            "confidence": confidence,
            "original_code": code,
            "fixed_code": fixed_code,
            "bugs_detected": original_bugs,
            "fixes_applied": fixes_applied,
            "is_valid": is_valid,
            "fix_id": fix_id,
            "session_id": session_id,
            "candidates_tested": candidates if not manual_mode else candidates,
        }
    ), 200


@app.route("/history", methods=["GET"])
@app.route("/api/history", methods=["GET"])
@app.route("/api/v1/history", methods=["GET"])
def history():
    limit = request.args.get("limit", 10, type=int)
    language = request.args.get("language")

    query = "SELECT * FROM code_fixes"
    params = []

    if language:
        query += " WHERE language = ?"
        params.append(language)

    query += " ORDER BY created_at DESC, id DESC LIMIT ?"
    params.append(limit)

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()

    return jsonify(
        {
            "total": len(rows),
            "fixes": [serialize_fix(row) for row in rows],
        }
    ), 200


@app.route("/feedback/<int:fix_id>", methods=["POST"])
@app.route("/api/feedback/<int:fix_id>", methods=["POST"])
@app.route("/api/v1/feedback/<int:fix_id>", methods=["POST"])
def feedback(fix_id):
    payload = request.get_json(silent=True) or {}
    rating = payload.get("rating")
    feedback_text = payload.get("feedback")

    with get_conn() as conn:
        row = conn.execute("SELECT id FROM code_fixes WHERE id = ?", (fix_id,)).fetchone()
        if not row:
            return jsonify({"error": "Fix not found"}), 404

        conn.execute(
            """
            UPDATE code_fixes
            SET rating = ?, feedback = ?
            WHERE id = ?
            """,
            (rating, feedback_text, fix_id),
        )
        conn.commit()

    return jsonify({"message": "Feedback saved"}), 200


@app.route("/stats", methods=["GET"])
@app.route("/api/stats", methods=["GET"])
@app.route("/api/v1/stats", methods=["GET"])
def stats():
    with get_conn() as conn:
        total_fixes = conn.execute("SELECT COUNT(*) AS count FROM code_fixes").fetchone()["count"]
        successful_fixes = conn.execute(
            "SELECT COUNT(*) AS count FROM code_fixes WHERE is_successful = 1"
        ).fetchone()["count"]

        language_stats = {}
        for lang in SUPPORTED_LANGUAGES:
            count = conn.execute(
                "SELECT COUNT(*) AS count FROM code_fixes WHERE language = ?",
                (lang,),
            ).fetchone()["count"]
            language_stats[lang] = count

    success_rate = round((successful_fixes / total_fixes) * 100, 1) if total_fixes else 0.0

    return jsonify(
        {
            "total_fixes": total_fixes,
            "successful_fixes": successful_fixes,
            "success_rate": success_rate,
            "language_stats": language_stats,
        }
    ), 200


@app.route("/supported-languages", methods=["GET"])
@app.route("/api/supported-languages", methods=["GET"])
@app.route("/api/v1/supported-languages", methods=["GET"])
def supported_languages():
    return jsonify(
        {
            "languages": SUPPORTED_LANGUAGES,
            "count": len(SUPPORTED_LANGUAGES),
        }
    ), 200


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)