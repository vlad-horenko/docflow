import { useCallback, useEffect, useState } from "react";

import { api } from "./api.js";
import { ACTION_LABELS, STATUS_LABELS, TYPE_LABELS, availableActions } from "./status.js";

const KEY_STORAGE = "docflow.apiKey";
const USER_STORAGE = "docflow.user";

function Login({ onLogin }) {
  const [orgName, setOrgName] = useState("");
  const [existingKey, setExistingKey] = useState("");
  const [error, setError] = useState("");

  async function register(event) {
    event.preventDefault();
    setError("");
    try {
      const org = await api.createOrganization(orgName);
      onLogin(org.api_key, org.name, true);
    } catch (err) {
      setError(err.message);
    }
  }

  async function signIn(event) {
    event.preventDefault();
    setError("");
    try {
      const org = await api.me(existingKey.trim());
      onLogin(existingKey.trim(), org.name, false);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="card narrow">
      <h2>Вхід до DocFlow</h2>
      <form onSubmit={register}>
        <label>
          Нова організація
          <input
            value={orgName}
            onChange={(e) => setOrgName(e.target.value)}
            placeholder="Назва, наприклад «ТОВ Ромашка»"
            minLength={2}
            required
          />
        </label>
        <button type="submit">Зареєструвати організацію</button>
      </form>
      <form onSubmit={signIn}>
        <label>
          Або наявний ключ API
          <input value={existingKey} onChange={(e) => setExistingKey(e.target.value)} placeholder="X-API-Key" required />
        </label>
        <button type="submit" className="secondary">
          Увійти
        </button>
      </form>
      {error && <p className="error">{error}</p>}
    </div>
  );
}

function Stats({ stats }) {
  if (!stats) return null;
  return (
    <div className="stats">
      <div className="stat">
        <span className="stat-value">{stats.total}</span>
        <span className="stat-label">Усього</span>
      </div>
      {Object.entries(STATUS_LABELS).map(([code, label]) => (
        <div className={`stat status-${code}`} key={code}>
          <span className="stat-value">{stats.by_status[code] ?? 0}</span>
          <span className="stat-label">{label}</span>
        </div>
      ))}
    </div>
  );
}

function NewDocumentForm({ user, onCreate }) {
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("contract");
  const [body, setBody] = useState("");

  async function submit(event) {
    event.preventDefault();
    await onCreate({ title, doc_type: docType, body, author: user });
    setTitle("");
    setBody("");
  }

  return (
    <form className="card" onSubmit={submit}>
      <h3>Новий документ</h3>
      <div className="row">
        <label className="grow">
          Назва
          <input value={title} onChange={(e) => setTitle(e.target.value)} minLength={3} required />
        </label>
        <label>
          Тип
          <select value={docType} onChange={(e) => setDocType(e.target.value)}>
            {Object.entries(TYPE_LABELS).map(([code, label]) => (
              <option value={code} key={code}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Зміст
        <textarea rows={3} value={body} onChange={(e) => setBody(e.target.value)} />
      </label>
      <button type="submit">Зареєструвати документ</button>
    </form>
  );
}

function DocumentDetails({ doc }) {
  return (
    <div className="details">
      {doc.body && <p className="body">{doc.body}</p>}
      <h4>Історія погодження</h4>
      <ul>
        {doc.events.map((event, index) => (
          <li key={index}>
            <b>{new Date(event.created_at).toLocaleString("uk-UA")}</b> — {event.action}, {event.actor}
            {event.comment ? `: «${event.comment}»` : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function App() {
  const [apiKey, setApiKey] = useState(() => localStorage.getItem(KEY_STORAGE) || "");
  const [orgName, setOrgName] = useState("");
  const [freshKey, setFreshKey] = useState(false);
  const [user, setUser] = useState(() => localStorage.getItem(USER_STORAGE) || "Олена Коваль");
  const [documents, setDocuments] = useState([]);
  const [stats, setStats] = useState(null);
  const [filter, setFilter] = useState("");
  const [opened, setOpened] = useState(null);
  const [error, setError] = useState("");

  const reload = useCallback(async () => {
    if (!apiKey) return;
    try {
      const [docs, statistics, org] = await Promise.all([
        api.listDocuments(apiKey, filter),
        api.stats(apiKey),
        api.me(apiKey),
      ]);
      setDocuments(docs);
      setStats(statistics);
      setOrgName(org.name);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, [apiKey, filter]);

  useEffect(() => {
    reload();
  }, [reload]);

  useEffect(() => {
    localStorage.setItem(USER_STORAGE, user);
  }, [user]);

  function login(key, name, isNew) {
    localStorage.setItem(KEY_STORAGE, key);
    setApiKey(key);
    setOrgName(name);
    setFreshKey(isNew);
  }

  function logout() {
    localStorage.removeItem(KEY_STORAGE);
    setApiKey("");
    setDocuments([]);
    setStats(null);
    setOpened(null);
  }

  async function createDocument(payload) {
    try {
      await api.createDocument(apiKey, payload);
      await reload();
    } catch (err) {
      setError(err.message);
    }
  }

  async function runAction(doc, action) {
    let comment = "";
    if (action === "reject") {
      comment = window.prompt("Причина відхилення") || "";
      if (!comment.trim()) return;
    }
    try {
      const updated = await api.action(apiKey, doc.id, action, { actor: user, comment });
      if (opened && opened.id === doc.id) setOpened(updated);
      await reload();
    } catch (err) {
      setError(err.message);
    }
  }

  async function toggleDetails(doc) {
    if (opened && opened.id === doc.id) {
      setOpened(null);
      return;
    }
    try {
      setOpened(await api.getDocument(apiKey, doc.id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="page">
      <header>
        <h1>DocFlow</h1>
        <span className="subtitle">електронний документообіг для малих підприємств</span>
        {apiKey && (
          <div className="session">
            <span>{orgName}</span>
            <input value={user} onChange={(e) => setUser(e.target.value)} title="Поточний користувач" />
            <button className="secondary" onClick={logout}>
              Вийти
            </button>
          </div>
        )}
      </header>

      {!apiKey && <Login onLogin={login} />}

      {apiKey && (
        <main>
          {freshKey && (
            <p className="notice">
              Ключ API організації (збережіть його, повторно він не показується): <code>{apiKey}</code>
            </p>
          )}
          {error && <p className="error">{error}</p>}
          <Stats stats={stats} />
          <NewDocumentForm user={user} onCreate={createDocument} />
          <div className="card">
            <div className="row between">
              <h3>Реєстр документів</h3>
              <select value={filter} onChange={(e) => setFilter(e.target.value)}>
                <option value="">Усі статуси</option>
                {Object.entries(STATUS_LABELS).map(([code, label]) => (
                  <option value={code} key={code}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Номер</th>
                  <th>Назва</th>
                  <th>Тип</th>
                  <th>Автор</th>
                  <th>Статус</th>
                  <th>Дії</th>
                </tr>
              </thead>
              <tbody>
                {documents.length === 0 && (
                  <tr>
                    <td colSpan={6} className="empty">
                      Документів ще немає
                    </td>
                  </tr>
                )}
                {documents.map((doc) => (
                  <tr key={doc.id}>
                    <td>
                      <button className="link" onClick={() => toggleDetails(doc)}>
                        {doc.number}
                      </button>
                    </td>
                    <td>
                      {doc.title}
                      {opened && opened.id === doc.id && <DocumentDetails doc={opened} />}
                    </td>
                    <td>{TYPE_LABELS[doc.doc_type]}</td>
                    <td>{doc.author}</td>
                    <td>
                      <span className={`badge status-${doc.status}`}>{STATUS_LABELS[doc.status]}</span>
                    </td>
                    <td className="actions">
                      {availableActions(doc.status).map((action) => (
                        <button key={action} className="small" onClick={() => runAction(doc, action)}>
                          {ACTION_LABELS[action]}
                        </button>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </main>
      )}
      <footer>DocFlow · навчальний наскрізний проєкт з дисципліни «Життєвий цикл ПЗ та DevOps-технології»</footer>
    </div>
  );
}
