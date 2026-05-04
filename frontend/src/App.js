import React, { useEffect, useState } from "react";
import api from "./api";
import "./App.css";

const starterCode = `def add_numbers(a, b)
    return a + b

print(add_numbers(5, 10))
`;

function App() {
  const [code, setCode] = useState(starterCode);
  const [language, setLanguage] = useState("auto");
  const [detectedLanguage, setDetectedLanguage] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [fixResult, setFixResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [stats, setStats] = useState(null);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const activeLanguage = language === "auto" ? detectedLanguage : language;

  useEffect(() => {
    loadDashboard();
  }, []);

  async function loadDashboard() {
    try {
      const [historyRes, statsRes] = await Promise.all([
        api.getHistory(8),
        api.getStats(),
      ]);

      setHistory(historyRes.fixes || []);
      setStats(statsRes);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function handleDetectLanguage() {
    try {
      setLoading(true);
      setMessage("");
      const res = await api.detectLanguage(code);
      setDetectedLanguage(res.language);
      setMessage(`Detected language: ${res.language} (${Math.round(res.confidence * 100)}%)`);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleAnalyze() {
    try {
      setLoading(true);
      setMessage("");
      const lang = language === "auto" ? detectedLanguage || null : language;
      const res = await api.analyzeCode(code, lang);
      setAnalysis(res);
      setFixResult(null);
      await loadDashboard();
    } catch (error) {
      setMessage(error.message);
      setAnalysis(null);
    } finally {
      setLoading(false);
    }
  }

  async function handleFix() {
    try {
      setLoading(true);
      setMessage("");
      const lang = language === "auto" ? detectedLanguage || null : language;
      const sessionId =
        window.crypto && window.crypto.randomUUID
          ? window.crypto.randomUUID()
          : String(Date.now());

      const res = await api.fixCode(code, lang, sessionId);
      setFixResult(res);
      setAnalysis(null);
      setDetectedLanguage(res.language);
      await loadDashboard();
      setMessage(res.is_valid ? "Code fixed successfully." : "Fixed partially. Check remaining issues.");
    } catch (error) {
      setMessage(error.message);
      setFixResult(null);
    } finally {
      setLoading(false);
    }
  }

  async function handleCopyFixedCode() {
    if (!fixResult?.fixed_code) return;
    try {
      await navigator.clipboard.writeText(fixResult.fixed_code);
      setMessage("Fixed code copied to clipboard.");
    } catch {
      setMessage("Copy failed.");
    }
  }

  function loadFromHistory(item) {
    setCode(item.original_code || "");
    setLanguage(item.language || "auto");
    setDetectedLanguage(item.language || "");
    setFixResult({
      fixed_code: item.fixed_code || "",
      bugs_detected: item.bugs_detected || [],
      fixes_applied: item.fixes_applied || [],
      is_valid: item.is_successful,
      fix_id: item.id,
    });
    setAnalysis(null);
    setMessage(`Loaded history item #${item.id}`);
  }

  return (
    <div className="app-shell">
      <header className="hero">
        <div>
          <p className="eyebrow">AI Code Auto-Fixer</p>
          <h1>Fix buggy code with one click</h1>
          <p className="subtitle">
            Paste code, detect the language, analyze issues, and generate a fixed version.
          </p>
        </div>

        <div className="hero-stats">
          <div className="stat-card">
            <span>Total fixes</span>
            <strong>{stats?.total_fixes ?? 0}</strong>
          </div>
          <div className="stat-card">
            <span>Success rate</span>
            <strong>{stats?.success_rate ?? 0}%</strong>
          </div>
          <div className="stat-card">
            <span>Detected</span>
            <strong>{activeLanguage || "unknown"}</strong>
          </div>
        </div>
      </header>

      {message && <div className="message-bar">{message}</div>}

      <main className="layout">
        <section className="panel editor-panel">
          <div className="panel-header">
            <h2>Code Input</h2>
            <div className="controls">
              <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                <option value="auto">Auto detect</option>
                <option value="python">Python</option>
                <option value="javascript">JavaScript</option>
                <option value="cpp">C++</option>
              </select>
              <button className="btn secondary" onClick={handleDetectLanguage} disabled={loading}>
                Detect Language
              </button>
              <button className="btn secondary" onClick={handleAnalyze} disabled={loading}>
                Analyze
              </button>
              <button className="btn primary" onClick={handleFix} disabled={loading}>
                Fix Code
              </button>
            </div>
          </div>

          <textarea
            className="code-box"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="Paste your code here..."
            spellCheck="false"
          />

          <div className="chips">
            <span className="chip">Selected: {language}</span>
            <span className="chip">Detected: {detectedLanguage || "none"}</span>
          </div>

          {analysis && (
            <div className="result-block">
              <div className="result-title">
                <h3>Analysis Result</h3>
                <span>{analysis.has_errors ? "Issues found" : "No issues found"}</span>
              </div>

              <div className="metrics-grid">
                <div className="metric">
                  <span>Functions</span>
                  <strong>{analysis.metrics?.functions ?? 0}</strong>
                </div>
                <div className="metric">
                  <span>Classes</span>
                  <strong>{analysis.metrics?.classes ?? 0}</strong>
                </div>
                <div className="metric">
                  <span>Lines</span>
                  <strong>{analysis.metrics?.lines_of_code ?? 0}</strong>
                </div>
                <div className="metric">
                  <span>Complexity</span>
                  <strong>{analysis.metrics?.complexity ?? 0}</strong>
                </div>
              </div>

              <div className="bugs-list">
                {(analysis.bugs || []).length === 0 ? (
                  <div className="empty-note">No bugs detected.</div>
                ) : (
                  analysis.bugs.map((bug, index) => (
                    <div key={index} className="bug-item">
                      <div className="bug-dot">•</div>
                      <div>
                        <strong>{bug.type}</strong>
                        <p>{bug.message}</p>
                        {bug.line ? <small>Line {bug.line}</small> : null}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {fixResult && (
            <div className="result-block">
              <div className="result-title">
                <h3>Fixed Code</h3>
                <span>{fixResult.is_valid ? "Valid" : "Needs review"}</span>
              </div>

              <textarea className="code-box fixed" readOnly value={fixResult.fixed_code || ""} />
              <div className="button-row">
                <button className="btn secondary" onClick={handleCopyFixedCode}>
                  Copy Fixed Code
                </button>
              </div>

              <div className="subgrid">
                <div>
                  <h4>Bugs Detected</h4>
                  <ul>
                    {(fixResult.bugs_detected || []).map((bug, index) => (
                      <li key={index}>
                        {bug.message}
                        {bug.line ? ` (line ${bug.line})` : ""}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h4>Fixes Applied</h4>
                  <ul>
                    {(fixResult.fixes_applied || []).map((fix, index) => (
                      <li key={index}>{fix}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="stats-row">
            {Object.entries(stats?.language_stats || {}).map(([lang, count]) => (
              <div key={lang} className="stat-chip">
                {lang}: {count}
              </div>
            ))}
          </div>
        </section>

        <aside className="panel history-panel">
          <div className="panel-header">
            <h2>History</h2>
          </div>

          <div className="history-list">
            {history.length === 0 ? (
              <div className="empty-note">No saved fixes yet.</div>
            ) : (
              history.map((item) => (
                <div key={item.id} className="history-item">
                  <div className="history-top">
                    <strong>{item.language}</strong>
                    <span>{item.is_successful ? "Success" : "Review"}</span>
                  </div>

                  <p className="history-snippet">
                    {(item.original_code || "").slice(0, 120).replace(/\n/g, " ")}
                  </p>

                  <small>{new Date(item.created_at).toLocaleString()}</small>

                  <button className="btn tiny" onClick={() => loadFromHistory(item)}>
                    Load
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>
      </main>
    </div>
  );
}

export default App;