const API_BASE_URL = process.env.REACT_APP_API_URL || "http://127.0.0.1:5000";

class ApiService {
  constructor() {
    this.baseUrl = `${API_BASE_URL}/api/v1`;
    this.timeout = 30000;
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;

    const config = {
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
      ...options,
    };

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        ...config,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || error.message || `HTTP ${response.status}`);
      }

      return await response.json();
    } catch (error) {
      clearTimeout(timeoutId);
      if (error.name === "AbortError") {
        throw new Error("Request timeout");
      }
      throw error;
    }
  }

  get(endpoint, options = {}) {
    return this.request(endpoint, { method: "GET", ...options });
  }

  post(endpoint, data, options = {}) {
    return this.request(endpoint, {
      method: "POST",
      body: JSON.stringify(data),
      ...options,
    });
  }

  healthCheck() {
    return this.get("/health");
  }

  detectLanguage(code) {
    return this.post("/detect-language", { code });
  }

  analyzeCode(code, language = null) {
    return this.post("/analyze", { code, language });
  }

  fixCode(code, language = null, sessionId = null) {
    return this.post("/fix", { code, language, session_id: sessionId });
  }

  getHistory(limit = 8, language = null) {
    let endpoint = `/history?limit=${limit}`;
    if (language) endpoint += `&language=${language}`;
    return this.get(endpoint);
  }

  submitFeedback(fixId, rating = null, feedback = null) {
    return this.post(`/feedback/${fixId}`, { rating, feedback });
  }

  getStats() {
    return this.get("/stats");
  }

  getSupportedLanguages() {
    return this.get("/supported-languages");
  }
}

export default new ApiService();