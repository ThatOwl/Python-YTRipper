export async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options
  });
  if (!response.ok) {
    const text = await response.text();
    let detail = text;
    try {
      detail = JSON.parse(text)?.detail || text;
    } catch {
      // A proxy or older server may return plain text.
    }
    const message = Array.isArray(detail)
      ? detail.map(issue => `${issue.loc.slice(1).join(".")} — ${issue.msg}`).join(" ")
      : detail;
    const error = new Error(message || `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

export function setBanner(element, message, tone = "") {
  element.className = tone ? `action-banner ${tone}` : "action-banner";
  element.textContent = message;
}

export function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
