// Клієнт REST API. Базовий шлях відносний: у контейнері запити /api
// проксіює Nginx, тому адреса бекенда у збірку фронтенда не «зашивається».

const BASE = "/api/v1";

async function request(path, { method = "GET", apiKey, body } = {}) {
  const headers = { Accept: "application/json" };
  if (apiKey) headers["X-API-Key"] = apiKey;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(BASE + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await response.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!response.ok) {
    const detail = data && data.detail;
    const message = typeof detail === "string" ? detail : `Помилка сервера (HTTP ${response.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  createOrganization: (name) => request("/organizations", { method: "POST", body: { name } }),
  me: (apiKey) => request("/organizations/me", { apiKey }),
  listDocuments: (apiKey, status) =>
    request("/documents" + (status ? `?status=${encodeURIComponent(status)}` : ""), { apiKey }),
  getDocument: (apiKey, id) => request(`/documents/${id}`, { apiKey }),
  createDocument: (apiKey, payload) => request("/documents", { method: "POST", apiKey, body: payload }),
  action: (apiKey, id, action, payload) =>
    request(`/documents/${id}/${action}`, { method: "POST", apiKey, body: payload }),
  stats: (apiKey) => request("/stats", { apiKey }),
};
