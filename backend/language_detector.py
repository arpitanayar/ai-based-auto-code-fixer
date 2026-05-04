import uuid
from flask import Flask, request, jsonify
from flask_cors import CORS

from python_engine import PythonCodeEngine
from cpp_engine import CppCodeEngine

app = Flask(__name__)
CORS(app)

python_engine = PythonCodeEngine()
cpp_engine = CppCodeEngine()

SUPPORTED_LANGUAGES = ["python", "cpp"]


# ================= FIX HELPERS =================

def run_fix(language, code):
    if language == "python":
        return python_engine.fix_code(code)
    elif language == "cpp":
        return cpp_engine.fix_code(code)
    return code, ["No fix applied"]


def analyze(language, code):
    if language == "python":
        _, bugs = python_engine.detect_bugs(code)
        return bugs
    elif language == "cpp":
        _, bugs = cpp_engine.detect_bugs(code)
        return bugs
    return []


# 🔥 MAIN AUTO ENGINE (THIS IS THE REAL FIX)
def fix_with_all_engines(code):
    candidates = []

    for lang in SUPPORTED_LANGUAGES:
        try:
            fixed, fixes = run_fix(lang, code)
            bugs = analyze(lang, fixed)

            candidates.append({
                "language": lang,
                "fixed_code": fixed,
                "fixes": fixes,
                "bug_count": len(bugs)
            })

        except Exception:
            continue

    # sort by least bugs
    candidates.sort(key=lambda x: x["bug_count"])

    return candidates[0], candidates


# ================= ROUTE =================

@app.route("/fix", methods=["POST"])
def fix():
    data = request.get_json()
    code = data.get("code", "")
    language = data.get("language")  # may be None (AUTO)

    if not code.strip():
        return jsonify({"error": "No code provided"}), 400

    session_id = str(uuid.uuid4())

    # 🔥 MANUAL MODE
    if language in SUPPORTED_LANGUAGES:
        fixed_code, fixes_applied = run_fix(language, code)
        bugs = analyze(language, fixed_code)

        return jsonify({
            "language": language,
            "fixed_code": fixed_code,
            "fixes_applied": fixes_applied,
            "is_valid": len(bugs) == 0,
            "session_id": session_id
        })

    # 🔥 AUTO MODE (NO DETECTION, PURE LOGIC)
    best, all_candidates = fix_with_all_engines(code)

    return jsonify({
        "language": best["language"],
        "fixed_code": best["fixed_code"],
        "fixes_applied": best["fixes"],
        "is_valid": best["bug_count"] == 0,
        "session_id": session_id,
        "debug_candidates": all_candidates  # optional but useful
    })


# ================= RUN =================

if __name__ == "__main__":
    app.run(debug=True)