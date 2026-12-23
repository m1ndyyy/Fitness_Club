const API = window.location.port === "8766"
  ? "http://127.0.0.1:8765/api/v1"
  : "/api/v1";
import { cardsPage, sessionPage, trainersList } from "./schedule.js";

import { accountPage, bookingForm, addListTools } from "./account.js";

const state = {
  token: null,
  profile: null,
  page: "dashboard",
  clientId: null,
  modalSubmit: null,
  renderId: 0,
  searchTimer: null,
  healthTimer: null,
  serverAvailable: false,
  rememberedAccounts: [],
  dashboardPeriod: 14,
  clientSearch: "",
  notificationCount: 0,
  notificationTimer: null,
  notificationErrorShown: false,
};

const REMEMBERED_ACCOUNTS_KEY = "forma.rememberedAccounts.v1";
const MAX_REMEMBERED_ACCOUNTS = 20;

const pageTitles = {
  session: "Занятие",
  dashboard: "Главная",
  clients: "Клиенты",
  "client-detail": "Карточка клиента",
  trainers: "Тренеры",
  memberships: "Абонементы",
  visits: "Посещения",
  schedule: "Расписание",
  finance: "Финансы",
  settings: "Настройки",
  requests: "Заявки клиентов",
  notifications: "Уведомления",
};

const roleTitles = {
  admin: "Администратор",
  manager: "Менеджер",
  trainer: "Тренер",
  client: "Клиент",
};

const referenceResources = {
  schedules: { title: "Шаблоны расписания", endpoint: "/admin/schedules", key: "schedule_id", label: "шаблон расписания" },
  halls: { title: "Залы", endpoint: "/admin/halls", key: "hall_id", label: "зал" },
  "class-types": { title: "Типы занятий", endpoint: "/admin/class-types", key: "type_id", label: "тип занятия" },
};

const icons = {
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
  clients: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  trainers: '<circle cx="12" cy="8" r="4"/><path d="M5 21a7 7 0 0 1 14 0M19 8h3m-1.5-1.5v3"/>',
  memberships: '<path d="M3 7.5 12 3l9 4.5-9 4.5-9-4.5Z"/><path d="M3 12l9 4.5 9-4.5M3 16.5l9 4.5 9-4.5"/>',
  visits: '<path d="M8 3v4m8-4v4M4 9h16M5 5h14a1 1 0 0 1 1 1v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a1 1 0 0 1 1-1Z"/><path d="m9 15 2 2 4-4"/>',
  schedule: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18M8 14h2m4 0h2m-8 4h2"/>',
  finance: '<path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-4 5"/><path d="M17 9h2v2"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.6.9l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.6-.9l-1.7.7-1.4-2.4 1.4-1.1a7 7 0 0 1 0-1.9l-1.4-1.1 1.4-2.4 1.7.7a8 8 0 0 1 1.6-.9l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.6.9l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1-.1 1.8Z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  logout: '<path d="M10 17l5-5-5-5M15 12H3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/>',
  back: '<path d="m15 18-6-6 6-6M20 12H9"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/>',
  trash: '<path d="M3 6h18m-2 0-.9 14H5.9L5 6m4 0V4h6v2m-5 4v6m4-6v6"/>',
  close: '<path d="m18 6-12 12M6 6l12 12"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  money: '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/><circle cx="12" cy="14" r="2"/>',
  notification: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/>',
};

function icon(name) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name] || icons.dashboard}</svg>`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

function initials(name) {
  return String(name || "?").split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase();
}

function money(value) {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 }).format(Number(value || 0)) + " ₽";
}

function dateTime(value, options = {}) {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return escapeHtml(value);
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit", month: "short", ...options,
  }).format(parsed);
}

function dateLong(value) {
  if (!value) return "—";
  const parsed = new Date(`${String(value).slice(0, 10)}T12:00:00`);
  return Number.isNaN(parsed.getTime())
    ? escapeHtml(value)
    : new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric" }).format(parsed);
}

function statusBadge(value) {
  const labels = {
    active: "Активен", pending: "Ожидает подтверждения", expired: "Истёк", exhausted: "Израсходован",
    confirmed: "Записан", cancelled: "Отменён", attended: "Посетил",
    no_show: "Неявка", not_applicable: "Не отмечено", paid: "Оплачен", refunded: "Возврат",
    rejected: "Отклонена", reschedule_offered: "Ожидает ответа о переносе",
    completed: "Завершено", approved: "Оформлен", awaiting_payment: "Ожидает оплаты",
    payment_pending: "Оплата проверяется",
  };
  const className = String(value || "").replace(/[^a-z_]/g, "");
  return `<span class="badge badge-${className}">${escapeHtml(labels[value] || value || "—")}</span>`;
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (state.token && options.auth !== false) headers.Authorization = `Bearer ${state.token}`;
  let response;
  try {
    response = await fetch(API + path, {
      method: options.method || "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      cache: "no-store",
    });
  } catch {
    setApiStatus(false);
    setLoginServerStatus(false, "Сервер недоступен. Вход заблокирован до запуска БД и API.");
    throw new Error("Сервер недоступен. Проверьте подключение и повторите попытку.");
  }
  setApiStatus(true);
  if (response.status >= 500) {
    setLoginServerStatus(false, "База данных недоступна. Вход временно заблокирован.");
  }
  if (response.status === 401 && options.auth !== false) {
    state.token = null;
    state.profile = null;
    renderLogin("Сессия завершена. Войдите снова.");
  }
  if (response.status === 204) return null;
  let data;
  try { data = await response.json(); } catch { data = {}; }
  if (!response.ok) {
    const error = new Error(data.detail || `Ошибка запроса (${response.status})`);
    error.status = response.status;
    error.fields = data.errors || [];
    throw error;
  }
  return data;
}

function toast(message, type = "success") {
  const region = document.getElementById("toast-region");
  if (!region) return;
  const item = document.createElement("div");
  item.className = `toast ${type}`;
  item.innerHTML = `<span class="toast-mark">${type === "success" ? "✓" : "!"}</span><span>${escapeHtml(message)}</span>`;
  region.append(item);
  window.setTimeout(() => item.remove(), 3900);
}

function loading() {
  return '<div class="loading"><div><div class="spinner"></div>Загружаем данные из базы клуба…</div></div>';
}

function errorPanel(error, retry = "Повторить") {
  return `<div class="error-panel"><span>!</span><div><strong>Не удалось загрузить данные</strong><p>${escapeHtml(error.message || error)}</p><button class="button button-secondary button-small" data-action="reload-page" style="margin-top:11px">${escapeHtml(retry)}</button></div></div>`;
}

function emptyState(title, text, action = "") {
  return `<div class="empty-state"><div><div class="empty-state-icon">◌</div><strong>${escapeHtml(title)}</strong><span>${escapeHtml(text)}</span>${action}</div></div>`;
}

function modal(title, subtitle, fields, submitText, handler, wide = false) {
  state.modalSubmit = handler;
  document.getElementById("modal-root").innerHTML = `
    <div class="modal-backdrop" data-action="close-modal">
      <section class="modal${wide ? " wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div class="modal-head"><div><h3 id="modal-title">${escapeHtml(title)}</h3><p>${escapeHtml(subtitle || "")}</p></div>
          <button class="icon-button" type="button" data-action="close-modal" aria-label="Закрыть">${icon("close")}</button>
        </div>
        <form id="modal-form" class="modal-body" novalidate>
          <div class="form-grid">${fields}</div>
          <div id="modal-error" class="modal-error"></div>
          <div class="form-actions"><button class="button button-secondary" type="button" data-action="close-modal">Отмена</button>
            <button class="button button-primary" type="submit">${escapeHtml(submitText)}</button></div>
        </form>
      </section>
    </div>`;
  document.querySelector("#modal-form input, #modal-form select")?.focus();
}

function closeModal() {
  document.getElementById("modal-root").innerHTML = "";
  state.modalSubmit = null;
}

function field(label, name, value = "", type = "text", options = {}) {
  const wide = options.wide ? " field-wide" : "";
  const required = options.required === false ? "" : " required";
  const max = options.max ? ` maxlength="${options.max}"` : "";
  const placeholder = options.placeholder ? ` placeholder="${escapeHtml(options.placeholder)}"` : "";
  if (options.choices) {
    const choices = options.choices.map(([key, text]) => (
      `<option value="${escapeHtml(key)}"${String(key) === String(value) ? " selected" : ""}>${escapeHtml(text)}</option>`
    )).join("");
    return `<label class="field${wide}"><span class="field-label">${escapeHtml(label)}</span><select class="select" name="${escapeHtml(name)}"${required}>${choices}</select></label>`;
  }
  return `<label class="field${wide}"><span class="field-label">${escapeHtml(label)}</span><input class="input" type="${type}" name="${escapeHtml(name)}" value="${escapeHtml(value)}"${max}${placeholder}${required}></label>`;
}

function navItems() {
  const role = state.profile.role;
  if (role === "guest") return [["schedule", "Расписание"], ["trainers", "Тренеры"]];
  if (role === "admin" || role === "manager") {
    return [
      ["dashboard", "Главная"], ["clients", "Клиенты"], ["trainers", "Тренеры"],
      ["memberships", "Абонементы"], ["visits", "Посещения"],
      ["schedule", "Расписание"], ["finance", "Финансы"], ["settings", "Настройки"],
      
    ];
  }
  if (role === "trainer") {
    return [["dashboard", "Главная"], ["schedule", "Моё расписание"], ["clients", "Клиенты"], ["settings", "Настройки"]];
  }
  return [["dashboard", "Личный кабинет"], ["schedule", "Расписание"], ["trainers", "Тренеры"], ["memberships", "Абонементы"], ["settings", "Настройки"]];
}

function renderShell() {
  const menu = navItems();
  const initialsValue = initials(state.profile.name);
  const activePage = state.page === "client-detail" ? "clients" : state.page;
  document.getElementById("app").innerHTML = `
    <div class="app-shell">
      <aside class="sidebar" id="sidebar">
        <div class="brand"><div class="brand-mark">F</div><div><div class="brand-name">FORMA</div><div class="brand-sub">Fitness club</div></div></div>
        <div class="nav-caption">Меню клуба</div>
        <nav class="nav-list" aria-label="Основная навигация">
          ${menu.map(([page, label]) => `<button class="nav-button${activePage === page ? " active" : ""}" data-page="${page}"><span class="nav-icon">${icon(page)}</span><span>${label}</span></button>`).join("")}
        </nav>
        <div class="side-spacer"></div>
        <div class="club-status" id="api-status" role="status" aria-live="polite">
          <span class="status-dot" id="api-status-dot"></span>
          <span id="api-status-text">Проверяем API…</span>
        </div>
        <div class="user-box"><div class="avatar">${escapeHtml(initialsValue)}</div><div class="user-info"><div class="user-name">${escapeHtml(state.profile.name)}</div><div class="user-role">${escapeHtml(roleTitles[state.profile.role] || state.profile.role)}</div></div>
          <button class="icon-button" data-action="logout" title="Выйти">${icon("logout")}</button>
        </div>
      </aside>
      <div class="main-area">
        <header class="topbar">
          <div style="display:flex;align-items:center;gap:12px">
            <button class="icon-button mobile-menu" data-action="toggle-menu" aria-label="Открыть меню">${icon("dashboard")}</button>
            <div><h1 class="topbar-title">${escapeHtml(pageTitles[state.page] || "FORMA")}</h1>
              <div class="topbar-date">${new Intl.DateTimeFormat("ru-RU", { weekday: "long", day: "numeric", month: "long" }).format(new Date())}</div>
            </div>
          </div>
          <div class="topbar-right">
            ${["admin", "manager"].includes(state.profile.role) ? `<form class="global-search" id="global-search-form" role="search"><input id="global-client-search" name="q" class="search-field" type="search" value="${escapeHtml(state.clientSearch)}" placeholder="Найти клиента" aria-label="Найти клиента" /><button class="button button-secondary button-small" type="submit">Найти</button></form>
            <button class="button button-secondary button-small header-shortcut" data-page="visits">Журнал посещений</button>` : ""}
            
            <div class="header-profile"><span class="avatar">${escapeHtml(initialsValue)}</span><span class="header-profile-copy"><strong>${escapeHtml(state.profile.name)}</strong><small>${escapeHtml(roleTitles[state.profile.role] || state.profile.role)}</small></span></div>
          </div>
        </header>
        <main class="main-content" id="main-content">${loading()}</main>
      </div>
    </div>`;
  renderPage();
  monitorApiStatus();
  void refreshNotificationBadge();
  window.clearInterval(state.notificationTimer);
  state.notificationTimer = window.setInterval(() => void refreshNotificationBadge(), 15000);
}

function renderLogin(message = "", mode = "login") {
  state.page = mode;
  window.clearInterval(state.healthTimer);
  state.healthTimer = null;
  window.clearInterval(state.notificationTimer);
  state.notificationTimer = null;
  const registering = mode === "register";
  const formId = registering ? "register-form" : "login-form";
  const title = registering ? "Создайте аккаунт" : "С возвращением";
  const description = registering
    ? "Зарегистрируйтесь как клиент клуба — пароль задаёте только вы."
    : "Войдите в систему, чтобы продолжить работу с клубом.";
  const submitText = registering ? "Создать аккаунт →" : "Войти в систему →";
  document.getElementById("app").innerHTML = `
    <main class="login-wrap">
      <section class="login-visual">
        <div class="brand"><div class="brand-mark">F</div><div><div class="brand-name">FORMA</div><div class="brand-sub">Fitness club management</div></div></div>
        <div class="visual-copy"><div class="eyebrow">Сильнее вместе</div><h1>Твоя форма.<br/><span>Твой ритм.</span></h1><p>Управление клубом, расписанием и командой в едином пространстве.</p></div>
        <div class="visual-footer">FORMA FITNESS CLUB · MANAGEMENT SYSTEM</div>
      </section>
      <section class="login-panel">
        <form id="${formId}" class="login-card">
          <div class="eyebrow" style="margin-bottom:10px">Личный доступ</div>
          <h2>${title}</h2>
          <p>${description}</p>
          <div id="server-status" class="login-status pending" role="status" aria-live="polite">
            Проверяем доступность сервера…
          </div>
          <div id="login-error" class="login-error"${message ? ' style="display:block"' : ""}>${escapeHtml(message)}</div>
          ${registering ? `
            <label class="field"><span class="field-label">Имя и фамилия</span><input class="input" name="full_name" type="text" autocomplete="name" placeholder="Например, Анна Иванова" required minlength="2" maxlength="100" /></label>
            <label class="field"><span class="field-label">Телефон</span><input class="input" name="phone" type="tel" autocomplete="tel" placeholder="+7 900 000-00-00" required minlength="3" maxlength="30" /></label>
          ` : ""}
          <label class="field"><span class="field-label">Электронная почта</span><input class="input" name="email" type="email" autocomplete="username" placeholder="name@club.ru" required maxlength="150" /></label>
          <div id="remembered-accounts" class="remembered-accounts" aria-label="Недавно использованные аккаунты"></div>
          <label class="field"><span class="field-label">Пароль</span><input class="input" name="password" type="password" autocomplete="${registering ? "new-password" : "current-password"}" placeholder="${registering ? "Не менее 10 символов" : "Введите пароль"}" required minlength="${registering ? "10" : "1"}" maxlength="128" /></label>
          <label id="remember-password-option" class="remember-password"${getAccountStore() ? "" : " hidden"}><input name="remember_password" type="checkbox" checked /> Запомнить пароль в защищённом хранилище Windows</label>
          ${registering ? '<label class="field"><span class="field-label">Повторите пароль</span><input class="input" name="password_confirm" type="password" autocomplete="new-password" placeholder="Введите пароль ещё раз" required minlength="10" maxlength="128" /></label>' : ""}
          <button class="button button-primary" type="submit" disabled>${submitText}</button>
          <button class="auth-switch" type="button" data-action="guest">Войти как гость</button>
          <button class="auth-switch" type="button" data-auth-mode="${registering ? "login" : "register"}">${registering ? "Уже есть аккаунт? Войти" : "Новый клиент? Создать аккаунт"}</button>
        </form>
      </section>
    </main>`;
  void refreshRememberedAccounts();
  monitorApiStatus();
}

function getAccountStore() {
  return window.pywebview?.api || null;
}

function readBrowserAccounts() {
  const contents = window.localStorage.getItem(REMEMBERED_ACCOUNTS_KEY);
  if (!contents) return [];
  const accounts = JSON.parse(contents);
  if (!Array.isArray(accounts)) {
    throw new Error("Локальный список аккаунтов имеет неверный формат.");
  }
  return accounts.filter((email) => typeof email === "string").slice(0, MAX_REMEMBERED_ACCOUNTS);
}

async function loadRememberedAccounts() {
  const store = getAccountStore();
  return store ? store.get_accounts() : readBrowserAccounts();
}

async function saveRememberedAccount(email) {
  const store = getAccountStore();
  if (store) return store.remember_account(email);
  const normalizedEmail = email.trim();
  const accounts = readBrowserAccounts().filter(
    (account) => account.toLowerCase() !== normalizedEmail.toLowerCase(),
  );
  accounts.unshift(normalizedEmail);
  const limitedAccounts = accounts.slice(0, MAX_REMEMBERED_ACCOUNTS);
  window.localStorage.setItem(REMEMBERED_ACCOUNTS_KEY, JSON.stringify(limitedAccounts));
  return limitedAccounts;
}

async function saveRememberedCredentials(email, password, rememberPassword) {
  const store = getAccountStore();
  if (store && rememberPassword) {
    return store.remember_credentials(email, password);
  }
  const accounts = await saveRememberedAccount(email);
  if (store) {
    await store.forget_password(email);
    return accounts;
  }
  if (rememberPassword) {
    toast("Пароли можно сохранять только в desktop-приложении Windows.", "error");
  }
  return accounts;
}

async function deleteRememberedAccount(email) {
  const store = getAccountStore();
  if (store) return store.remove_account(email);
  const accounts = readBrowserAccounts().filter(
    (account) => account.toLowerCase() !== email.toLowerCase(),
  );
  window.localStorage.setItem(REMEMBERED_ACCOUNTS_KEY, JSON.stringify(accounts));
  return accounts;
}

function renderRememberedAccounts() {
  const container = document.getElementById("remembered-accounts");
  if (!container) return;
  if (!state.rememberedAccounts.length) {
    container.innerHTML = "";
    return;
  }
  container.innerHTML = `
    <span class="remembered-accounts-label">Недавние аккаунты</span>
    <div class="remembered-account-list">
      ${state.rememberedAccounts.map((email) => `
        <div class="remembered-account">
          <button class="remembered-account-email" type="button" data-account-email="${escapeHtml(email)}">${escapeHtml(email)}</button>
          <button class="remembered-account-remove" type="button" data-remove-account="${escapeHtml(email)}" aria-label="Убрать ${escapeHtml(email)} из списка">×</button>
        </div>
      `).join("")}
    </div>`;
}

async function refreshRememberedAccounts() {
  try {
    state.rememberedAccounts = await loadRememberedAccounts();
    renderRememberedAccounts();
  } catch (error) {
    toast(error.message || "Не удалось загрузить список аккаунтов.", "error");
  }
}

window.addEventListener("pywebviewready", () => {
  const option = document.getElementById("remember-password-option");
  if (option) option.hidden = !getAccountStore();
  void refreshRememberedAccounts();
});

function setApiStatus(connected) {
  const container = document.getElementById("api-status");
  const dot = document.getElementById("api-status-dot");
  const text = document.getElementById("api-status-text");
  if (!container || !dot || !text) return;
  container.classList.toggle("offline", !connected);
  dot.classList.toggle("offline", !connected);
  text.textContent = connected ? "API работает" : "Сервер остановлен";
}

function setLoginServerStatus(connected, message = "") {
  state.serverAvailable = connected;
  const status = document.getElementById("server-status");
  if (status) {
    status.classList.toggle("offline", !connected);
    status.classList.toggle("online", connected);
    status.classList.remove("pending");
    status.textContent = message || (connected
      ? "База данных доступна. Можно войти в аккаунт."
      : "База данных недоступна. Вход будет доступен после запуска сервисов.");
  }
  const submitButton = document.querySelector(
    "#login-form button[type=submit], #register-form button[type=submit]",
  );
  if (submitButton) submitButton.disabled = !connected;
}

async function checkApiStatus() {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 2500);
  try {
    const response = await fetch(`${API}/health`, {
      cache: "no-store",
      signal: controller.signal,
    });
    setApiStatus(response.ok);
    if (!response.ok) {
      setLoginServerStatus(false, "API недоступно. Запустите БД и API.");
      return;
    }
    const readiness = await fetch(`${API}/ready`, {
      cache: "no-store",
      signal: controller.signal,
    });
    setLoginServerStatus(
      readiness.ok,
      readiness.ok
        ? "База данных доступна. Можно войти в аккаунт."
        : "База данных недоступна. Вход будет доступен после её запуска.",
    );
  } catch {
    setApiStatus(false);
    setLoginServerStatus(false, "БД или API недоступны. Вход будет доступен после запуска сервисов.");
  } finally {
    window.clearTimeout(timeout);
  }
}

function monitorApiStatus() {
  window.clearInterval(state.healthTimer);
  checkApiStatus();
  state.healthTimer = window.setInterval(checkApiStatus, 5000);
}

async function initialize() {
  if (!state.token) {
    renderLogin();
    return;
  }
  try {
    state.profile = await api("/me");
    renderShell();
  } catch (error) {
    state.token = null;
    state.profile = null;
    renderLogin(error.message);
  }
}

function navigate(page, clientId = null) {
  if (state.profile?.role === "guest" && !["schedule", "trainers", "session"].includes(page)) return;
  if (!pageTitles[page]) return;
  state.page = page;
  state.clientId = clientId;
  document.getElementById("sidebar")?.classList.remove("open");
  renderShell();
}

function setContent(html) {
  const content = document.getElementById("main-content");
  if (content) content.innerHTML = html;
}

async function renderPage() {
  const id = ++state.renderId;
  setContent(loading());
  try {
    let html;
    if (state.page === "dashboard") html = await dashboardPage();
    else if (state.page === "clients") html = await clientsPage();
    else if (state.page === "client-detail") html = await clientDetailPage(state.clientId);
    else if (state.page === "trainers") html = await trainersPage();
    else if (state.page === "memberships") html = await membershipsPage();
    else if (state.page === "visits") html = await visitsPage();
    else if (state.page === "schedule") html = await schedulePage();
    else if (state.page === "session") html = await sessionPage(ui());
    else if (state.page === "finance") html = await financePage();
    else if (state.page === "settings") html = await settingsPage();
    else if (state.page === "requests") html = await requestsPage();
    else if (state.page === "notifications") html = await notificationsPage();
    else html = emptyState("Раздел не найден", "Выберите страницу в меню.");
    if (id === state.renderId && state.profile) {
      setContent(html);
      if (["admin", "manager"].includes(state.profile.role) && ["trainers", "memberships", "settings", "visits", "clients"].includes(state.page)) addListTools();
      if (state.profile.role === "admin" && state.page === "visits") {
        const formHtml = await bookingForm(ui());
        if (id === state.renderId) document.getElementById("main-content").insertAdjacentHTML("afterbegin", formHtml);
      }
    }
  } catch (error) {
    if (id === state.renderId) setContent(errorPanel(error));
  }
}

function heading(kicker, title, description, tools = "") {
  return `<div class="page-heading"><div><div class="eyebrow">${escapeHtml(kicker)}</div><h2>${escapeHtml(title)}</h2><p>${escapeHtml(description)}</p></div><div class="page-tools">${tools}</div></div>`;
}

function metric(title, value, note, iconName) {
  return `<article class="metric-card"><div class="metric-top"><span>${escapeHtml(title)}</span><span class="metric-icon">${icon(iconName)}</span></div><div class="metric-value">${escapeHtml(value)}</div><div class="metric-foot">${note}</div></article>`;
}

function lineChart(points) {
  if (!points.length) return emptyState("Нет данных", "Посещения появятся после регистрации в системе.");
  const values = points.map((point) => Number(point.value) || 0);
  const max = Math.max(1, ...values);
  const width = 560;
  const height = 190;
  const padX = 12;
  const padY = 16;
  const coords = values.map((value, index) => {
    const x = padX + index * (width - padX * 2) / Math.max(1, values.length - 1);
    const y = height - padY - (value / max) * (height - padY * 2);
    return [x, y];
  });
  const path = coords.map(([x, y], index) => `${index ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const fill = `${path} L${coords.at(-1)[0]},${height - padY} L${coords[0][0]},${height - padY} Z`;
  const grids = [0, 1, 2, 3].map((index) => `<line class="chart-grid" x1="0" x2="${width}" y1="${padY + index * 49}" y2="${padY + index * 49}"/>`).join("");
  const labels = points.map((point, index) => {
    if (index % 3 !== 0 && index !== points.length - 1) return "";
    const x = coords[index][0];
    return `<text class="chart-label" x="${x}" y="${height - 1}" text-anchor="middle">${escapeHtml(String(point.label).slice(5))}</text>`;
  }).join("");
  const dots = coords.map(([x, y]) => `<circle class="chart-dot" cx="${x}" cy="${y}" r="3"/>`).join("");
  return `<div class="chart-wrap"><svg viewBox="0 0 ${width} ${height}" role="img" aria-label="График посещаемости"><defs><linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="#607c64" stop-opacity=".14"/><stop offset="100%" stop-color="#607c64" stop-opacity="0"/></linearGradient></defs>${grids}<path class="chart-area" d="${fill}"/><path class="chart-line" d="${path}"/>${dots}${labels}</svg></div>`;
}

function barChart(points, format = (value) => String(value)) {
  const values = points.map((point) => Number(point.value) || 0);
  const max = Math.max(1, ...values);
  return `<div class="bar-chart" role="img" aria-label="Столбчатая диаграмма доходов">${points.map((point, index) => {
    const value = Number(point.value) || 0;
    const height = Math.max(value > 0 ? 5 : 2, value / max * 100);
    return `<div class="bar-item" title="${escapeHtml(format(value))}"><div class="bar-track"><div class="bar-fill" style="height:${height}%"></div></div><span class="bar-label">${escapeHtml(String(point.label).slice(5))}</span></div>`;
  }).join("")}</div>`;
}

async function dashboardPage() {
  const role = state.profile.role;
  if (role === "client") return clientDashboard();
  if (role === "trainer") return trainerDashboard();
  const [data, schedule] = await Promise.all([
    api("/staff/dashboard"),
    api("/sessions?limit=100&offset=0"),
  ]);
  const now = new Date();
  const upcomingSessions = schedule.items
    .filter((session) => new Date(session.starts_at) >= now)
    .sort((left, right) => new Date(left.starts_at) - new Date(right.starts_at))
    .slice(0, 5);
  const attendance = data.attendance.slice(-state.dashboardPeriod);
  const periodOptions = [7, 14].map((period) =>
    `<option value="${period}"${period === state.dashboardPeriod ? " selected" : ""}>${period} дней</option>`
  ).join("");
  const recentClients = data.recent_clients.length
    ? data.recent_clients.map((client) => `<div class="list-row"><div class="avatar">${escapeHtml(initials(client.full_name))}</div><div class="list-main"><div class="list-title">${escapeHtml(client.full_name)}</div><div class="list-sub">${escapeHtml(client.email)}</div></div><span class="list-time">${dateTime(client.created_at)}</span></div>`).join("")
    : emptyState("Пока нет клиентов", "Добавьте первого клиента через соответствующий раздел.");
  const recentVisits = data.recent_visits.length
    ? data.recent_visits.map((visit) => `<div class="list-row"><div class="metric-icon">${icon("visits")}</div><div class="list-main"><div class="list-title">${escapeHtml(visit.client_name)} · ${escapeHtml(visit.title)}</div><div class="list-sub">${dateTime(visit.starts_at, { hour: "2-digit", minute: "2-digit" })}</div></div>${statusBadge(visit.attendance)}</div>`).join("")
    : emptyState("Нет отмеченных посещений", "После занятий отметьте присутствие на странице посещений.");
  const sessionsMarkup = upcomingSessions.length
    ? upcomingSessions.map((session) => `<div class="session-row"><div class="session-time"><strong>${dateTime(session.starts_at, { hour: "2-digit", minute: "2-digit" })}</strong><span>${dateTime(session.starts_at, { day: "numeric", month: "short" })}</span></div><div class="session-copy"><strong>${escapeHtml(session.title)}</strong><span>${escapeHtml(session.class_type)} · ${escapeHtml(session.trainer)}</span></div><span class="session-capacity">${session.free_seats} мест</span></div>`).join("")
    : emptyState("Ближайших тренировок нет", "Новые занятия появятся после заполнения расписания.");
  const todayLabel = new Intl.DateTimeFormat("ru-RU", { weekday: "long", day: "numeric", month: "long" }).format(now);
  return `
    <section class="dashboard-intro"><div><div class="eyebrow">${escapeHtml(todayLabel)}</div><h2>Добрый день, ${escapeHtml(state.profile.name.split(" ")[0])}!</h2><p>Вот что происходит в вашем клубе сегодня.</p></div><label class="period-control"><span>Посещаемость</span><select id="dashboard-period" class="select">${periodOptions}</select></label></section>
    <div class="metrics-grid dashboard-metrics">
      ${metric("Активные клиенты", data.active_clients, `Из ${data.clients} профилей клуба`, "clients")}
      ${metric("Посещения сегодня", data.visits_today, "Отмечено администраторами", "visits")}
      ${metric("Активные абонементы", data.active_memberships, "Есть посещения и срок действия", "memberships")}
      ${metric("Выручка за месяц", money(data.revenue_month), "Оплаченные платежи", "finance")}
    </div>
    <div class="dashboard-grid dashboard-primary-grid">
      <section class="panel"><div class="panel-heading"><div><h3>Посещаемость</h3><p>Фактические посещения за выбранный период</p></div></div>${lineChart(attendance)}</section>
      <section class="panel upcoming-panel"><div class="panel-heading"><div><h3>Ближайшие тренировки</h3><p>Следующие занятия в расписании</p></div><button class="button button-link button-small" data-page="schedule">Расписание →</button></div><div class="session-list">${sessionsMarkup}</div></section>
    </div>
    <div class="dashboard-grid">
      <section class="panel"><div class="panel-heading"><div><h3>Последние посещения</h3><p>Отмеченные занятия</p></div><button class="button button-link button-small" data-page="visits">Открыть журнал →</button></div><div class="list-stack">${recentVisits}</div></section>
      <section class="panel"><div class="panel-heading"><div><h3>Новые клиенты</h3><p>Последние регистрации</p></div><button class="button button-link button-small" data-page="clients">Все клиенты →</button></div><div class="list-stack">${recentClients}</div></section>
    </div>
    <div class="dashboard-footer-note">${data.trainers} тренеров в команде · Доход за всё время: ${money(data.revenue)}</div>`;
}

async function clientDashboard() {
  return accountPage(ui(), clientBookingHistory);
}

async function oldClientDashboard() {
  const [memberships, bookings] = await Promise.all([
    api("/me/memberships"), clientBookingHistory(),
  ]);
  const active = memberships.filter((item) => item.status === "active" && item.remaining_visits > 0);
  const upcoming = bookings.filter((item) =>
    ["pending", "confirmed", "reschedule_offered"].includes(item.workflow_status),
  );
  return `<section class="intro-banner"><div class="eyebrow">Личный кабинет</div><h2>Привет, ${escapeHtml(state.profile.name.split(" ")[0])}</h2><p>Ваши абонементы и записи на тренировки.</p></section>
    <div class="metrics-grid">${metric("Активные абонементы", active.length, "Доступны для записи", "memberships")}${metric("Остаток посещений", active.reduce((sum, item) => sum + item.remaining_visits, 0), "По действующим абонементам", "visits")}${metric("Активные записи", upcoming.length, "Ваши тренировки", "schedule")}${metric("Всего записей", bookings.length, "История в системе", "clock")}</div>
    <div class="dashboard-grid"><section class="panel"><div class="panel-heading"><div><h3>Мои абонементы</h3><p>Состояние и срок действия</p></div><button class="button button-link button-small" data-page="memberships">Каталог →</button></div>${membershipRows(memberships.slice(0, 4))}</section>
    <section class="panel"><div class="panel-heading"><div><h3>Мои записи</h3><p>Заявки и ближайшие занятия</p></div><button class="button button-link button-small" data-page="schedule">Расписание →</button></div>${clientBookingRows(bookings.slice(0, 5))}</section></div>`;
}

async function trainerDashboard() {
  const [schedule, clients] = await Promise.all([api("/trainer/schedule"), api("/trainer/clients")]);
  return `<section class="intro-banner"><div class="eyebrow">Кабинет тренера</div><h2>Хорошей тренировки, ${escapeHtml(state.profile.name.split(" ")[0])}</h2><p>Расписание занятий и список клиентов, записанных на ваши тренировки.</p></section>
    <div class="metrics-grid">${metric("Занятия", schedule.length, "В доступном расписании", "schedule")}${metric("Клиенты", clients.length, "Записывались на ваши тренировки", "clients")}</div>
    <div class="dashboard-grid"><section class="panel"><div class="panel-heading"><div><h3>Ближайшие занятия</h3><p>Ваше расписание клуба</p></div><button class="button button-link button-small" data-page="schedule">Все занятия →</button></div>${schedule.length ? schedule.slice(0, 5).map((item) => `<div class="list-row"><div class="metric-icon">${icon("schedule")}</div><div class="list-main"><div class="list-title">${escapeHtml(item.title)}</div><div class="list-sub">${escapeHtml(item.class_type)} · ${escapeHtml(item.hall)}</div></div><span class="list-time">${dateTime(item.starts_at, { hour: "2-digit", minute: "2-digit" })}</span></div>`).join("") : emptyState("Нет занятий", "В расписании пока нет тренировок.")}</section>
    <section class="panel"><div class="panel-heading"><div><h3>Клиенты</h3><p>Последние активные связи</p></div><button class="button button-link button-small" data-page="clients">Открыть →</button></div>${clients.length ? clients.slice(0, 6).map((client) => `<div class="list-row"><div class="avatar">${escapeHtml(initials(client.full_name))}</div><div class="list-main"><div class="list-title">${escapeHtml(client.full_name)}</div><div class="list-sub">${escapeHtml(client.email)}</div></div></div>`).join("") : emptyState("Клиентов пока нет", "Клиенты появятся после первой записи.")}</section></div>`;
}

function membershipRows(rows) {
  if (!rows.length) return emptyState("Абонементов пока нет", "Оформленные абонементы будут отображаться здесь.");
  return `<div class="list-stack">${rows.map((item) => `<div class="list-row"><div class="metric-icon">${icon("memberships")}</div><div class="list-main"><div class="list-title">Абонемент №${item.client_membership_id}</div><div class="list-sub">${item.remaining_visits} посещ. · до ${dateLong(item.end_date)}</div></div>${statusBadge(item.status)}</div>`).join("")}</div>`;
}

function clientBookingRows(rows) {
  if (!rows.length) return emptyState("Записей пока нет", "Выберите тренировку в расписании клуба.");
  return `<div class="list-stack">${rows.map((item) => {
    const status = item.workflow_status || item.status;
    const controls = status === "reschedule_offered"
      ? `<button class="button button-primary button-small" data-action="answer-reschedule" data-id="${item.booking_id}" data-accept="true">Принять</button><button class="button button-secondary button-small" data-action="answer-reschedule" data-id="${item.booking_id}" data-accept="false">Отклонить</button>`
      : ["pending", "confirmed"].includes(status)
        ? `<button class="button button-secondary button-small" data-action="cancel-booking-request" data-id="${item.booking_id}">Отменить</button>`
        : "";
    return `<div class="list-row"><div class="metric-icon">${icon("schedule")}</div><div class="list-main"><div class="list-title">${escapeHtml(item.title || `Тренировка №${item.session_id}`)}</div><div class="list-sub">${dateTime(item.starts_at || item.booking_date, { hour: "2-digit", minute: "2-digit" })}${item.hall ? ` · ${escapeHtml(item.hall)}` : ""}${item.reason ? ` · ${escapeHtml(item.reason)}` : ""}</div></div>${statusBadge(status)}${controls}</div>`;
  }).join("")}</div>`;
}

async function clientBookingHistory() {
  const items = await api("/me/bookings");
  const rows = await Promise.all(items.map(async (item) => {
    const session = await api(`/sessions/${item.session_id}`).catch(() => ({}));
    return { ...item, title: session.title, starts_at: session.starts_at, workflow_status: item.status };
  }));
  return rows.sort((a, b) => new Date(b.starts_at || b.booking_date) - new Date(a.starts_at || a.booking_date));
}

function notificationRows(rows) {
  if (!rows.length) return emptyState("Уведомлений пока нет", "Здесь появятся ответы клуба по вашим заявкам.");
  return `<div class="list-stack">${rows.map((item) => `<div class="list-row notification-row${item.read_at ? "" : " unread"}">
    <div class="metric-icon">${icon(item.category === "membership" ? "memberships" : "notification")}</div>
    <div class="list-main"><div class="list-title">${escapeHtml(item.title)}</div><div class="list-sub">${escapeHtml(item.message)}</div><div class="list-sub">${dateTime(item.created_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}</div></div>
    ${item.read_at ? "" : `<button class="button button-secondary button-small" data-action="read-notification" data-id="${item.notification_id}">Прочитано</button>`}
  </div>`).join("")}</div>`;
}

async function clientsPage() {
  if (state.profile.role === "trainer") return trainerClientsPage();
  if (state.profile.role === "client") return clientDashboard();
  const q = document.getElementById("client-search")?.value ?? state.clientSearch;
  const data = await api(`/staff/clients?limit=50&offset=0${q ? `&q=${encodeURIComponent(q)}` : ""}`);
  const tools = `<input id="client-search" class="search-field" type="search" placeholder="Имя, телефон или email" value="${escapeHtml(q)}" /> <button class="button button-primary" data-action="new-client">${icon("plus")} Добавить клиента</button>`;
  const rows = data.items.map((client) => `<tr>
    <td><div class="person-cell"><div class="avatar">${escapeHtml(initials(client.full_name))}</div><div><button class="client-link" data-action="client-detail" data-id="${client.user_id}"><span class="table-primary">${escapeHtml(client.full_name)}</span></button><div class="table-secondary">#${client.user_id} · ${escapeHtml(client.login)}</div></div></div></td>
    <td>${escapeHtml(client.email)}<div class="table-secondary">${escapeHtml(client.phone)}</div></td>
    <td>${client.active_memberships ? `<span class="badge badge-active">${client.active_memberships} активных</span>` : '<span class="table-secondary">Нет активных</span>'}</td>
    <td>${dateLong(client.created_at)}</td>
    <td><div class="table-actions"><button class="button button-secondary button-small" data-action="client-detail" data-id="${client.user_id}">Карточка</button></div></td>
  </tr>`).join("");
  return `${heading("Работа с клиентами", "Клиенты клуба", "Профили, контакты, история посещений и абонементы.", tools)}
    <section class="table-panel"><div class="table-toolbar"><div class="table-toolbar-title">${data.total} клиентов</div><span class="date-pill">Данные из базы клуба</span></div>
    <div class="table-scroll"><table><thead><tr><th>Клиент</th><th>Контакты</th><th>Абонементы</th><th>Регистрация</th><th></th></tr></thead><tbody>${rows || `<tr><td colspan="5">${emptyState("Клиенты не найдены", "Измените запрос или добавьте нового клиента.")}</td></tr>`}</tbody></table></div></section>`;
}

async function trainerClientsPage() {
  const clients = await api("/trainer/clients");
  return `${heading("Команда клуба", "Мои клиенты", "Клиенты, посещавшие занятия под вашим руководством.")}
    <section class="table-panel"><div class="table-toolbar"><div class="table-toolbar-title">${clients.length} клиентов</div></div>
    <div class="table-scroll"><table><thead><tr><th>Имя</th><th>Email</th><th>Телефон</th><th>Последнее занятие</th></tr></thead><tbody>${clients.map((client) => `<tr><td class="table-primary">${escapeHtml(client.full_name)}</td><td>${escapeHtml(client.email)}</td><td>${escapeHtml(client.phone)}</td><td>${dateTime(client.last_session, { year: "numeric", hour: "2-digit", minute: "2-digit" })}</td></tr>`).join("") || `<tr><td colspan="4">${emptyState("Нет клиентов", "Они появятся, когда запишутся на занятие.")}</td></tr>`}</tbody></table></div></section>`;
}

async function clientDetailPage(userId) {
  const client = await api(`/staff/clients/${userId}`);
  const profile = client.profile;
  return `${heading("Профиль клиента", profile.full_name, `Клиент №${profile.user_id} · ${escapeHtml(profile.login)}`,
    `<button class="button button-secondary" data-action="edit-client" data-id="${profile.user_id}">${icon("edit")} Изменить</button>
    <button class="button button-primary" data-action="assign-membership" data-id="${profile.user_id}">${icon("plus")} Назначить абонемент</button>
    ${state.profile.role === "admin" ? `<button class="button button-danger" data-action="delete-client" data-id="${profile.user_id}">${icon("trash")} Удалить</button>` : ""}
    <button class="button button-link" data-page="clients">${icon("back")} К списку</button>`)}
    <div class="detail-grid">
      <section class="panel" style="padding:0"><div class="profile-card"><div class="avatar avatar-large">${escapeHtml(initials(profile.full_name))}</div><div><h3>${escapeHtml(profile.full_name)}</h3><p>Клиент с ${dateLong(profile.created_at)}</p></div></div><div class="profile-content">
        <div class="info-pair"><span>Email</span><span>${escapeHtml(profile.email)}</span></div><div class="info-pair"><span>Телефон</span><span>${escapeHtml(profile.phone)}</span></div><div class="info-pair"><span>Активных абонементов</span><span>${profile.active_memberships}</span></div>
      </div></section>
      <section class="panel"><div class="panel-heading"><div><h3>Абонементы</h3><p>История тарифов и остаток</p></div></div>${profileMembershipRows(client.memberships)}</section>
      <section class="panel field-wide" style="grid-column:1/-1"><div class="panel-heading"><div><h3>История посещений</h3><p>Тренировки и статусы записей</p></div></div>${visitTable(client.visits)}</section>
    </div>`;
}

function profileMembershipRows(rows) {
  if (!rows.length) return emptyState("Нет абонементов", "Назначьте тариф клиенту.");
  return `<div class="list-stack">${rows.map((item) => `<div class="list-row"><div class="metric-icon">${icon("memberships")}</div><div class="list-main"><div class="list-title">${escapeHtml(item.name)}</div><div class="list-sub">${money(item.price)} · ${item.remaining_visits} посещ. · до ${dateLong(item.end_date)}</div></div>${statusBadge(item.status)}</div>`).join("")}</div>`;
}

function visitTable(visits) {
  if (!visits.length) return emptyState("Посещений ещё нет", "История появится после записи клиента на занятие.");
  return `<div class="table-scroll"><table><thead><tr><th>Занятие</th><th>Дата и время</th><th>Запись</th><th>Посещение</th></tr></thead><tbody>${visits.map((visit) => `<tr><td class="table-primary">${escapeHtml(visit.title)}</td><td>${dateTime(visit.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}</td><td>${statusBadge(visit.status)}</td><td>${statusBadge(visit.attendance)}</td></tr>`).join("")}</tbody></table></div>`;
}

async function trainersPage() {
  if (["guest", "client"].includes(state.profile.role)) return trainersList(ui());
  if (state.profile.role === "client") return emptyState("Тренеры клуба", "Список тренеров доступен сотрудникам клуба.");
  if (state.profile.role === "trainer") return trainerClientsPage();
  const trainers = await api("/staff/trainers");
  const canEdit = state.profile.role === "admin";
  const tools = canEdit ? `<button class="button button-primary" data-action="new-trainer">${icon("plus")} Добавить тренера</button>` : "";
  const rows = trainers.map((trainer) => `<tr>
    <td><div class="person-cell"><div class="avatar trainer-avatar">${escapeHtml(initials(trainer.full_name))}</div><div><div class="table-primary">${escapeHtml(trainer.full_name)}</div><div class="table-secondary">${trainer.experience_years == null ? "Стаж не указан" : `${trainer.experience_years} лет опыта`}</div></div></div></td>
    <td>${escapeHtml(trainer.specialization)}</td><td>${escapeHtml(trainer.email)}<div class="table-secondary">${escapeHtml(trainer.phone)}</div></td>
    <td>${trainer.client_count}</td><td>${canEdit ? `<button class="button button-danger button-small" data-action="remove-trainer" data-id="${trainer.trainer_id}">Удалить</button> <button class="button button-secondary button-small" data-action="edit-trainer" data-id="${trainer.trainer_id}" data-user="${trainer.user_id}" data-specialization="${escapeHtml(trainer.specialization)}" data-experience="${trainer.experience_years ?? ""}">Изменить</button>` : "—"}</td>
  </tr>`).join("");
  return `${heading("Команда клуба", "Тренеры", "Специализация, контакты и количество клиентов.", tools)}
    <section class="table-panel"><div class="table-toolbar"><div class="table-toolbar-title">${trainers.length} тренеров</div></div><div class="table-scroll"><table><thead><tr><th>Имя</th><th>Специализация</th><th>Контакты</th><th>Клиенты</th><th></th></tr></thead><tbody>${rows || `<tr><td colspan="5">${emptyState("Тренеров пока нет", "Добавьте профиль тренера через кнопку выше.")}</td></tr>`}</tbody></table></div></section>`;
}

async function membershipsPage() {
  if (state.profile.role === "client") {
    const [owned, plans] = await Promise.all([
      api("/me/memberships"), api("/memberships?limit=100&offset=0"),
    ]);
    const ownedCards = owned.map((item) => {
        const plan = plans.find((entry) => entry.membership_id === item.membership_id);
        return `<article class="plan-card${item.status === "active" ? " featured" : ""}"><div class="plan-name">${escapeHtml(plan?.name || `Абонемент №${item.client_membership_id}`)}</div><div class="plan-price">${item.remaining_visits}<span> посещений осталось</span></div><div class="plan-divider"></div><div class="plan-feature">Действует с ${dateLong(item.start_date)}</div><div class="plan-feature">До ${dateLong(item.end_date)}</div><div style="margin-top:auto">${statusBadge(item.status)} <span class="field-hint">Оплата учтена в клубе</span></div></article>`;
      }).join("");
    const pendingPlans = new Set();
    const catalog = plans.map((plan) => `<article class="plan-card">
      <div class="plan-name">${escapeHtml(plan.name)}</div><div class="plan-price">${money(plan.price)}<span> за тариф</span></div>
      <div class="plan-divider"></div><div class="plan-feature">${plan.visit_count} посещений</div><div class="plan-feature">${plan.duration_days} дней действия</div>
      <button class="button button-primary button-small" data-action="request-membership" data-id="${plan.membership_id}"${pendingPlans.has(plan.membership_id) ? " disabled" : ""}>${pendingPlans.has(plan.membership_id) ? "Заявка отправлена" : "Оформить в клубе"}</button>
    </article>`).join("");
    const requestsMarkup = "";
    return `${heading("Мой профиль", "Абонементы и оплата", "Проверьте остаток посещений или купите новый абонемент.")}
      <h3 class="section-title">Мои абонементы</h3><div class="cards-grid">${ownedCards || emptyState("У вас пока нет абонемента", "Выберите тариф ниже — администратор подтвердит оплату в клубе.")}</div>
      ${requestsMarkup}<h3 class="section-title">Тарифы клуба</h3><div class="cards-grid">${catalog || emptyState("Тарифы не добавлены", "Обратитесь к администратору клуба.")}</div>`;
  }
  const plans = await api("/memberships?limit=100&offset=0");
  const canEdit = state.profile.role === "admin";
  const tools = canEdit ? `<button class="button button-primary" data-action="new-membership">${icon("plus")} Новый тариф</button>` : "";
  const cards = plans.map((plan, index) => `<article class="plan-card${index === 0 ? " featured" : ""}">
    <div class="plan-name">${escapeHtml(plan.name)}</div><div class="plan-price">${money(plan.price)}<span>/ тариф</span></div>
    <div class="plan-divider"></div><div class="plan-feature">${plan.visit_count} посещений</div><div class="plan-feature">${plan.duration_days} дней действия</div>
    ${canEdit ? `<div class="form-actions" style="justify-content:flex-start"><button class="button button-secondary button-small" data-action="edit-membership" data-id="${plan.membership_id}" data-name="${escapeHtml(plan.name)}" data-price="${plan.price}" data-visits="${plan.visit_count}" data-days="${plan.duration_days}">${icon("edit")} Изменить</button><button class="button button-danger button-small" data-action="delete-membership" data-id="${plan.membership_id}">${icon("trash")}</button></div>` : `<span class="field-hint">Обратитесь к администратору, чтобы оформить тариф.</span>`}
  </article>`).join("");
  return `${heading("Тарифная сетка", "Абонементы", "Тарифы клуба, стоимость, срок действия и лимит посещений.", tools)}
    <div class="cards-grid">${cards || emptyState("Тарифы не добавлены", "Создайте первый тариф в панели администратора.")}</div>`;
}

async function requestsPage() {
  const [bookings, confirmed, memberships] = await Promise.all([
    api("/staff/booking-requests?status=pending"),
    api("/staff/booking-requests?status=confirmed"),
    api("/staff/membership-requests?status=pending"),
  ]);
  const bookingRows = bookings.map((item) => `<tr>
    <td><div class="table-primary">${escapeHtml(item.client_name)}</div><div class="table-secondary">${escapeHtml(item.client_phone || "Телефон не указан")}</div></td>
    <td><div class="table-primary">${escapeHtml(item.title)}</div><div class="table-secondary">${escapeHtml(item.membership_name)} · ${statusBadge(item.workflow_status)}</div></td>
    <td>${dateTime(item.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}<div class="table-secondary">${escapeHtml(item.hall)}</div></td>
    <td><div class="table-actions"><button class="button button-primary button-small" data-action="approve-booking" data-id="${item.booking_id}">Подтвердить</button>
      <button class="button button-secondary button-small" data-action="offer-reschedule" data-id="${item.booking_id}" data-session="${item.session_id}">Перенести</button>
      <button class="button button-danger button-small" data-action="reject-booking" data-id="${item.booking_id}">Отклонить</button>
      <button class="button button-secondary button-small" data-action="booking-history" data-id="${item.booking_id}">История</button></div></td>
  </tr>`).join("");
  const membershipRowsMarkup = memberships.map((item) => `<tr>
    <td><div class="table-primary">${escapeHtml(item.client_name || `Клиент #${item.user_id}`)}</div><div class="table-secondary">${escapeHtml(item.client_phone || "Телефон не указан")}</div></td>
    <td><div class="table-primary">${escapeHtml(item.membership_name)}</div><div class="table-secondary">${item.visit_count} посещений · ${item.duration_days} дней</div></td>
    <td>${money(item.price)}<div class="table-secondary">${dateTime(item.created_at)}</div></td>
    <td><div class="table-actions"><button class="button button-primary button-small" data-action="approve-membership-request" data-id="${item.request_id}" data-name="${escapeHtml(item.client_name || `Клиент #${item.user_id}`)}" data-plan="${escapeHtml(item.membership_name)}" data-price="${escapeHtml(item.price)}">Оплата получена</button>
      <button class="button button-danger button-small" data-action="reject-membership-request" data-id="${item.request_id}">Отклонить</button></div></td>
  </tr>`).join("");
  const upcoming = confirmed.filter((item) => new Date(item.starts_at) > new Date());
  const confirmedRows = upcoming.map((item) => `<tr>
    <td><div class="table-primary">${escapeHtml(item.client_name)}</div><div class="table-secondary">${escapeHtml(item.client_phone || "Телефон не указан")}</div></td>
    <td><div class="table-primary">${escapeHtml(item.title)}</div><div class="table-secondary">${escapeHtml(item.membership_name)}</div></td>
    <td>${dateTime(item.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}<div class="table-secondary">${escapeHtml(item.hall)}</div></td>
    <td><div class="table-actions"><button class="button button-secondary button-small" data-action="offer-reschedule" data-id="${item.booking_id}" data-session="${item.session_id}">Перенести</button>
      <button class="button button-danger button-small" data-action="cancel-staff-booking" data-id="${item.booking_id}">Отменить</button>
      <button class="button button-secondary button-small" data-action="booking-history" data-id="${item.booking_id}">История</button></div></td>
  </tr>`).join("");
  return `${heading("Работа клуба", "Заявки клиентов", "Подтвердите места в расписании, переносы и фактически полученную оплату.")}
    <section class="table-panel request-section"><div class="table-toolbar"><div class="table-toolbar-title">Заявки на тренировку · ${bookings.length}</div></div>
      <div class="table-scroll"><table><thead><tr><th>Клиент</th><th>Занятие и абонемент</th><th>Дата и зал</th><th>Действия</th></tr></thead><tbody>${bookingRows || `<tr><td colspan="4">${emptyState("Новых заявок нет", "Заявки клиентов появятся здесь.")}</td></tr>`}</tbody></table></div></section>
    <section class="table-panel request-section"><div class="table-toolbar"><div class="table-toolbar-title">Подтверждённые записи · ${upcoming.length}</div></div>
      <div class="table-scroll"><table><thead><tr><th>Клиент</th><th>Занятие и абонемент</th><th>Дата и зал</th><th>Действия</th></tr></thead><tbody>${confirmedRows || `<tr><td colspan="4">${emptyState("Ближайших записей нет", "Подтверждённые предстоящие занятия появятся здесь.")}</td></tr>`}</tbody></table></div></section>
    <section class="table-panel request-section"><div class="table-toolbar"><div class="table-toolbar-title">Заявки на абонемент · ${memberships.length}</div></div>
      <div class="table-scroll"><table><thead><tr><th>Клиент</th><th>Тариф</th><th>К оплате</th><th>Действия</th></tr></thead><tbody>${membershipRowsMarkup || `<tr><td colspan="4">${emptyState("Заявок на абонементы нет", "Новые запросы на оформление тарифа появятся здесь.")}</td></tr>`}</tbody></table></div></section>`;
}

async function notificationsPage() {
  const items = await api("/notifications");
  return `${heading("Обмен с клубом", "Уведомления", "Подтверждения, изменения расписания и ответы по вашим заявкам.")}
    <section class="panel">${notificationRows(items)}</section>`;
}

async function refreshNotificationBadge() {}

async function visitsPage() {
  if (state.profile.role === "client") {
    const [bookings, visits] = await Promise.all([clientBookingHistory(), api("/me/visits")]);
    return `${heading("Личный кабинет", "Мои посещения", "История записей, тренировок и посещений.")}
      <section class="panel"><h3 class="section-title">История посещений</h3>${visitTable(visits)}
      <h3 class="section-title">Мои записи и заявки</h3>${clientBookingRows(bookings)}</section>`;
  }
  if (state.profile.role === "trainer") return trainerDashboard();
  const from = document.getElementById("visit-from")?.value || "";
  const to = document.getElementById("visit-to")?.value || "";
  const params = new URLSearchParams({ limit: "100", offset: "0" });
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  const data = await api(`/staff/visits?${params}`);
  const rows = data.items.map((visit) => {
    const canMark = visit.status === "confirmed" && visit.attendance === "pending";
    return `<tr><td><button class="client-link" data-action="client-detail" data-id="${visit.user_id}">${escapeHtml(visit.client_name)}</button><div class="table-secondary">${escapeHtml(visit.client_phone)}</div></td>
      <td class="table-primary">${escapeHtml(visit.title)}<div class="table-secondary">Абонемент: ${escapeHtml(visit.membership_name)}</div></td>
      <td>${dateTime(visit.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}</td><td>${statusBadge(visit.attendance)}</td>
      <td>${state.profile.role === "admin" ? `<button class="button button-danger button-small" data-action="remove-booking" data-id="${visit.booking_id}">Удалить</button>` : ""}${canMark ? `<div class="table-actions"><button class="button button-primary button-small" data-action="mark-visit" data-id="${visit.booking_id}" data-outcome="attended">Посетил</button><button class="button button-secondary button-small" data-action="mark-visit" data-id="${visit.booking_id}" data-outcome="no_show">Неявка</button></div>` : statusBadge(visit.status)}</td></tr>`;
  }).join("");
  return `${heading("Учет клуба", "Посещения", "История записей и подтверждение фактического посещения.")}
    <section class="table-panel"><div class="table-toolbar"><div class="table-toolbar-title">${data.total} записей</div><div class="filter-row">
      <label class="field"><span class="field-label">С</span><input id="visit-from" class="input" type="date" value="${escapeHtml(from)}" /></label>
      <label class="field"><span class="field-label">По</span><input id="visit-to" class="input" type="date" value="${escapeHtml(to)}" /></label>
      <button class="button button-secondary button-small" data-action="apply-visit-filter">Применить</button><button class="button button-secondary button-small" data-action="clear-visit-filter">Сбросить</button>
    </div></div><div class="table-scroll"><table><thead><tr><th>Клиент</th><th>Тренировка</th><th>Дата</th><th>Посещение</th><th>Действие</th></tr></thead><tbody>${rows || `<tr><td colspan="5">${emptyState("Записей не найдено", "Для выбранного периода нет посещений.")}</td></tr>`}</tbody></table></div></section>`;
}

function ui() {
  return { api, state, escapeHtml, dateTime, heading, emptyState };
}

async function schedulePage() {
  if (state.profile.role !== "trainer") return cardsPage(ui());
  if (state.profile.role === "trainer") {
    const sessions = await api("/trainer/schedule");
    return `${heading("План тренировок", "Моё расписание", "Занятия, назначенные вам.")}
      <div class="table-panel"><div class="table-scroll"><table><thead><tr><th>Занятие</th><th>Тип</th><th>Дата и время</th><th>Зал</th><th>Места</th></tr></thead><tbody>${sessions.map(sessionRow).join("") || `<tr><td colspan="5">${emptyState("Занятий пока нет", "Попросите администратора добавить вас в расписание.")}</td></tr>`}</tbody></table></div></div>`;
  }
  const date = document.getElementById("schedule-date")?.value || "";
  const params = new URLSearchParams({ limit: "100", offset: "0" });
  if (date) params.set("date", date);
  const result = await api(`/sessions?${params}`);
  const isAdmin = state.profile.role === "admin";
  const isClient = state.profile.role === "client";
  const tools = `${isAdmin ? `<button class="button button-primary" data-action="new-session">${icon("plus")} Добавить занятие</button>` : ""}`;
  return `${heading("Календарь клуба", "Расписание тренировок", "Занятия, тренеры, залы и доступные места.", tools)}
    <div class="filter-row" style="margin-bottom:14px"><label class="field"><span class="field-label">Дата</span><input id="schedule-date" class="input" type="date" value="${escapeHtml(date)}" /></label><button class="button button-secondary button-small" data-action="apply-schedule-filter">Показать</button><button class="button button-secondary button-small" data-action="clear-schedule-filter">Все даты</button></div>
    <section class="table-panel"><div class="table-toolbar"><div class="table-toolbar-title">${result.total} занятий</div><span class="date-pill">Сортировка по времени</span></div>
    <div class="table-scroll"><table><thead><tr><th>Занятие</th><th>Тренер</th><th>Дата и время</th><th>Зал</th><th>Места</th><th></th></tr></thead><tbody>${result.items.map((item) => sessionRow(item, { isAdmin, isClient })).join("") || `<tr><td colspan="6">${emptyState("Занятий нет", "Измените дату или добавьте занятие.")}</td></tr>`}</tbody></table></div></section>`;
}

function sessionRow(session, options = {}) {
  const controls = options.isClient
    ? `<button class="button button-primary button-small" data-action="book-session" data-id="${session.id}"${session.free_seats < 1 || session.hall_available === false ? " disabled" : ""}>${session.hall_available === false ? "Зал закрыт" : "Записаться"}</button>`
    : options.isAdmin
      ? `<div class="table-actions"><button class="button button-secondary button-small" data-action="edit-session" data-id="${session.id}">Изменить</button><button class="button button-danger button-small" data-action="delete-session" data-id="${session.id}">${icon("trash")}</button></div>`
      : "—";
  return `<tr><td><div class="table-primary">${escapeHtml(session.title)}</div><div class="table-secondary">${escapeHtml(session.class_type)} · ${session.duration_min} мин.</div></td>
    <td>${escapeHtml(session.trainer)}</td><td>${dateTime(session.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}</td><td>${escapeHtml(session.hall)}${session.hall_available === false ? `<div class="table-secondary">${escapeHtml(session.hall_unavailable_reason || "Временно закрыт")}</div>` : ""}</td>
    <td><span class="badge ${session.free_seats > 0 ? "badge-active" : "badge-cancelled"}">${session.free_seats} мест</span></td><td>${controls}</td></tr>`;
}

async function financePage() {
  if (state.profile.role === "client" || state.profile.role === "trainer") {
    return emptyState("Финансы клуба", "Доступ к финансовой информации есть у администратора и менеджера.");
  }
  const dateFrom = document.getElementById("finance-from")?.value || "";
  const dateTo = document.getElementById("finance-to")?.value || "";
  const params = new URLSearchParams({ limit: "100", offset: "0" });
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  const payments = await api(`/staff/payments?${params}`);
  const rows = payments.items.map((payment) => `<tr><td><div class="table-primary">${escapeHtml(payment.client_name)}</div><div class="table-secondary">Абонемент: ${escapeHtml(payment.membership_name)}</div></td><td>${money(payment.amount)}</td><td>${dateTime(payment.payment_date, { year: "numeric", hour: "2-digit", minute: "2-digit" })}</td><td>${({ cash: "Наличные", card: "Карта", transfer: "Перевод" })[payment.method]}</td><td>${statusBadge(payment.status)}</td><td>${escapeHtml(payment.reference || "—")}</td></tr>`).join("");
  return `${heading("Финансовый контроль", "Платежи клуба", "Реестр фактически зафиксированных оплат абонементов.", `<button class="button button-primary" data-action="new-payment">${icon("plus")} Зафиксировать оплату</button>`)}
    <div class="metrics-grid" style="grid-template-columns:repeat(2,minmax(0,1fr));max-width:620px">${metric("Оплачено за период", money(payments.total_paid), `${payments.total} записей в выборке`, "finance")}${metric("Всего платежей", payments.total, "С учётом выбранных дат", "money")}</div>
    <section class="table-panel"><div class="table-toolbar"><div class="table-toolbar-title">История платежей</div><div class="filter-row"><label class="field"><span class="field-label">С</span><input id="finance-from" class="input" type="date" value="${escapeHtml(dateFrom)}" /></label><label class="field"><span class="field-label">По</span><input id="finance-to" class="input" type="date" value="${escapeHtml(dateTo)}" /></label><button class="button button-secondary button-small" data-action="apply-finance-filter">Применить</button><button class="button button-secondary button-small" data-action="clear-finance-filter">Сбросить</button></div></div>
    <div class="table-scroll"><table><thead><tr><th>Клиент / тариф</th><th>Сумма</th><th>Дата</th><th>Способ</th><th>Статус</th><th>Примечание</th></tr></thead><tbody>${rows || `<tr><td colspan="6">${emptyState("Платежей пока нет", "Фиксируйте оплату после продажи абонемента.")}</td></tr>`}</tbody></table></div></section>`;
}

async function settingsPage() {
  const profile = state.profile;
  let adminSections = "";
  if (profile.role === "admin") {
    const [users, ...resources] = await Promise.all([
      api("/admin/users?limit=100&offset=0"),
      ...Object.entries(referenceResources).map(([kind, resource]) =>
        api(`${resource.endpoint}?limit=100&offset=0`).then((items) => ({ kind, items })),
      ),
    ]);
    const userSection = `<section class="panel settings-card field-wide"><div class="panel-heading"><div><h3>Пользователи и роли</h3><p>Создавайте учётные записи и управляйте доступом сотрудников.</p></div><button class="button button-primary" data-action="new-user">${icon("plus")} Новый пользователь</button></div>
      <div class="table-scroll"><table><thead><tr><th>Пользователь</th><th>Email</th><th>Роль</th><th>Профиль</th><th></th></tr></thead><tbody>${users.items.map((user) => `<tr><td><div class="table-primary">${escapeHtml(user.full_name)}</div><div class="table-secondary">${escapeHtml(user.login)}</div></td><td>${escapeHtml(user.email)}</td><td><span class="badge badge-active">${escapeHtml(roleTitles[user.role] || user.role)}</span></td><td>${escapeHtml(user.specialization || user.phone)}</td><td><div class="table-actions"><button class="button button-secondary button-small" data-action="edit-user" data-id="${user.user_id}" data-name="${escapeHtml(user.full_name)}" data-email="${escapeHtml(user.email)}" data-phone="${escapeHtml(user.phone)}">Изменить</button><button class="button button-danger button-small" data-action="delete-user" data-id="${user.user_id}">${icon("trash")}</button></div></td></tr>`).join("") || `<tr><td colspan="5">${emptyState("Пользователей нет", "Добавьте первую учётную запись клуба.")}</td></tr>`}</tbody></table></div></section>`;
    adminSections = userSection + resources.map(({ kind, items }) => referenceSection(kind, items)).join("");
  }
  return `${heading("Управление аккаунтом", "Настройки", "Персональные данные, безопасность и роли пользователей.")}
    <div class="settings-grid"><section class="panel settings-card"><h3>Мой профиль</h3><form id="profile-form"><div class="form-grid">
      ${field("Имя и фамилия", "full_name", profile.name, "text", { wide: true, max: 100 })}
      ${field("Электронная почта", "email", profile.email, "email", { max: 150 })}
      ${field("Телефон", "phone", profile.phone || "", "tel", { max: 30 })}
    </div><div class="form-actions"><button class="button button-primary" type="submit">Сохранить профиль</button></div></form></section>
    <section class="panel settings-card"><h3>Безопасность</h3><form id="password-form"><div class="form-grid">
      ${field("Текущий пароль", "current_password", "", "password", { wide: true, max: 128 })}
      ${field("Новый пароль", "new_password", "", "password", { wide: true, max: 128 })}
    </div><div class="field-hint" style="margin-top:11px">Не менее 8 символов. Текущий пароль потребуется для подтверждения.</div><div class="form-actions"><button class="button button-secondary" type="submit">Изменить пароль</button></div></form></section>
    ${adminSections}
    </div>`;
}

function referenceSection(kind, items) {
  const resource = referenceResources[kind];
  const rows = items.map((item) => {
    const detail = kind === "halls"
      ? `${item.capacity} мест · ${item.is_available ? "доступен" : `закрыт${item.unavailable_reason ? `: ${escapeHtml(item.unavailable_reason)}` : ""}`}${item.description ? ` · ${escapeHtml(item.description)}` : ""}`
      : kind === "class-types" ? escapeHtml(item.description || "Описание не задано") : "Доступно для занятий клуба";
    return `<tr><td class="table-primary">${escapeHtml(item.name)}</td><td>${detail}</td><td><div class="table-actions">
      <button class="button button-secondary button-small" data-action="edit-reference" data-kind="${kind}" data-id="${item[resource.key]}">${icon("edit")} Изменить</button>
      <button class="button button-danger button-small" data-action="delete-reference" data-kind="${kind}" data-id="${item[resource.key]}" aria-label="Удалить ${escapeHtml(resource.label)}">${icon("trash")}</button>
    </div></td></tr>`;
  }).join("");
  return `<section class="panel settings-card field-wide"><div class="panel-heading"><div><h3>${escapeHtml(resource.title)}</h3><p>Справочник для формирования и проверки расписания занятий.</p></div>
      <button class="button button-primary" data-action="new-reference" data-kind="${kind}">${icon("plus")} Добавить</button></div>
    <div class="table-scroll"><table><thead><tr><th>Название</th><th>Параметры</th><th></th></tr></thead><tbody>${rows || `<tr><td colspan="3">${emptyState("Справочник пуст", "Добавьте запись, чтобы использовать её при создании занятия.")}</td></tr>`}</tbody></table></div></section>`;
}

async function openReferenceModal(kind, id = null) {
  const resource = referenceResources[kind];
  if (!resource) return;
  const item = id ? await api(`${resource.endpoint}/${id}`) : null;
  let fields;
  if (kind === "schedules") {
    fields = field("Название расписания", "name", item?.name || "", "text", { wide: true, max: 100 });
  } else if (kind === "halls") {
    fields = `${field("Название зала", "name", item?.name || "", "text", { wide: true, max: 100 })}
      ${field("Вместимость, человек", "capacity", item?.capacity || "", "number")}
      ${field("Доступность", "is_available", String(item?.is_available ?? true), "text", { choices: [["true", "Доступен"], ["false", "Закрыт на обслуживание"]] })}
      ${field("Причина закрытия", "unavailable_reason", item?.unavailable_reason || "", "text", { wide: true, required: false, max: 500 })}
      ${field("Описание и размещение", "description", item?.description || "", "text", { wide: true, required: false })}`;
  } else {
    fields = `${field("Название типа занятия", "name", item?.name || "", "text", { wide: true, max: 100 })}
      ${field("Описание", "description", item?.description || "", "text", { wide: true, required: false })}`;
  }
  modal(
    id ? `Изменить: ${resource.label}` : `Добавить: ${resource.label}`,
    "Изменения сохраняются в базе клуба.",
    fields,
    id ? "Сохранить" : "Добавить",
    async (values) => {
      const body = { ...values };
      if (kind === "halls") body.capacity = Number(values.capacity);
      if (kind === "halls") {
        body.is_available = values.is_available === "true";
        body.unavailable_reason = body.is_available ? null : values.unavailable_reason.trim();
      }
      if (id) await api(`${resource.endpoint}/${id}`, { method: "PATCH", body });
      else await api(resource.endpoint, { method: "POST", body });
      toast(id ? "Справочник обновлён" : "Запись добавлена");
      closeModal();
      await renderPage();
    },
  );
}

function readForm(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function openClientModal(client = null) {
  const fields = client
    ? `${field("Имя и фамилия", "full_name", client.full_name, "text", { wide: true, max: 100 })}
       ${field("Электронная почта", "email", client.email, "email", { max: 150 })}
       ${field("Телефон", "phone", client.phone, "tel", { max: 30 })}`
    : `${field("Имя и фамилия", "full_name", "", "text", { wide: true, max: 100 })}
       ${field("Логин", "login", "", "text", { max: 50, placeholder: "латиница, цифры, точка или _" })}
       ${field("Электронная почта", "email", "", "email", { max: 150 })}
       ${field("Телефон", "phone", "", "tel", { max: 30 })}
       ${field("Временный пароль", "password", "", "password", { wide: true, max: 128 })}`;
  modal(client ? "Редактировать клиента" : "Новый клиент", "Данные сохраняются в базе пользователей клуба.", fields,
    client ? "Сохранить изменения" : "Создать клиента", async (values) => {
      if (client) {
        await api(`/staff/clients/${client.user_id}`, { method: "PATCH", body: values });
      } else {
        await api("/staff/clients", { method: "POST", body: { ...values, role: "client" } });
      }
      toast(client ? "Профиль клиента обновлён" : "Клиент добавлен");
      closeModal();
      await renderPage();
    });
}

async function openAssignModal(userId) {
  const [plans, client] = await Promise.all([api("/memberships?limit=100&offset=0"), api(`/staff/clients/${userId}`)]);
  if (!plans.length) {
    toast("Сначала создайте тариф абонемента", "error");
    return;
  }
  const choices = plans.map((plan) => [plan.membership_id, `${plan.name} · ${money(plan.price)} · ${plan.visit_count} посещ.`]);
  modal("Назначить абонемент", `Клиент: ${client.profile.full_name}. Оплата будет записана в финансовую историю.`,
    `${field("Тариф", "membership_id", plans[0].membership_id, "text", { choices })}${field("Способ оплаты", "method", "card", "text", { choices: [["cash", "Наличные"], ["card", "Банковская карта"], ["transfer", "Перевод"]] })}`,
    "Назначить и оплатить", async (values) => {
      await api(`/staff/clients/${userId}/memberships`, { method: "POST", body: { membership_id: Number(values.membership_id), method: values.method } });
      toast("Абонемент назначен, платёж сохранён");
      closeModal();
      await renderPage();
    });
}

async function openTrainerModal(trainer = null) {
  if (trainer) {
    const fields = `${field("Специализация", "specialization", trainer.specialization, "text", { wide: true, max: 150 })}
      ${field("Стаж, лет", "experience_years", trainer.experience_years, "number", { required: false })}`;
    modal("Профиль тренера", trainer.full_name, fields, "Сохранить", async (values) => {
      await api(`/admin/trainers/${trainer.trainer_id}`, { method: "PATCH", body: { specialization: values.specialization, experience_years: values.experience_years ? Number(values.experience_years) : null } });
      toast("Профиль тренера обновлён");
      closeModal();
      await renderPage();
    });
    return;
  }
  const fields = `${field("Имя и фамилия", "full_name", "", "text", { wide: true, max: 100 })}
    ${field("Логин", "login", "", "text", { max: 50 })}
    ${field("Электронная почта", "email", "", "email", { max: 150 })}
    ${field("Телефон", "phone", "", "tel", { max: 30 })}
    ${field("Пароль", "password", "", "password", { max: 128 })}
    ${field("Специализация", "specialization", "", "text", { max: 150 })}
    ${field("Стаж, лет", "experience_years", "", "number", { required: false })}`;
  modal("Добавить тренера", "Создастся учётная запись с ролью тренера.", fields, "Создать тренера", async (values) => {
    await api("/admin/users", { method: "POST", body: { ...values, role: "trainer", experience_years: values.experience_years ? Number(values.experience_years) : null } });
    toast("Учётная запись тренера создана");
    closeModal();
    await renderPage();
  }, true);
}

function openMembershipModal(plan = null) {
  const fields = `${field("Название тарифа", "name", plan?.name || "", "text", { wide: true, max: 100 })}
    ${field("Стоимость, ₽", "price", plan?.price || "", "number")}
    ${field("Количество посещений", "visit_count", plan?.visit_count || "", "number")}
    ${field("Срок действия, дней", "duration_days", plan?.duration_days || "", "number")}`;
  modal(plan ? "Изменить тариф" : "Новый тариф", "Тариф доступен клиентам и менеджерам после сохранения.", fields, "Сохранить тариф", async (values) => {
    const body = { name: values.name, price: values.price, visit_count: Number(values.visit_count), duration_days: Number(values.duration_days) };
    if (plan) await api(`/admin/memberships/${plan.membership_id}`, { method: "PATCH", body });
    else await api("/admin/memberships", { method: "POST", body });
    toast(plan ? "Тариф обновлён" : "Тариф добавлен");
    closeModal();
    await renderPage();
  });
}

async function openUserModal(user = null) {
  if (user) {
    const fields = `${field("Имя и фамилия", "full_name", user.full_name, "text", { wide: true, max: 100 })}
      ${field("Электронная почта", "email", user.email, "email", { max: 150 })}
      ${field("Телефон", "phone", user.phone, "tel", { max: 30 })}
      ${field("Новый пароль (необязательно)", "password", "", "password", { wide: true, max: 128, required: false })}`;
    modal("Изменить пользователя", "Роль учётной записи остаётся прежней.", fields, "Сохранить", async (values) => {
      Object.keys(values).forEach((key) => { if (!values[key]) delete values[key]; });
      await api(`/admin/users/${user.user_id}`, { method: "PATCH", body: values });
      toast("Учётная запись обновлена");
      closeModal();
      await renderPage();
    }, true);
    return;
  }
  const fields = `${field("Имя и фамилия", "full_name", "", "text", { wide: true, max: 100 })}
    ${field("Логин", "login", "", "text", { max: 50 })}
    ${field("Электронная почта", "email", "", "email", { max: 150 })}
    ${field("Телефон", "phone", "", "tel", { max: 30 })}
    ${field("Пароль", "password", "", "password", { max: 128 })}
    ${field("Роль", "role", "client", "text", { choices: Object.entries(roleTitles) })}
    <div id="user-specialization" class="field-wide">${field("Специализация тренера", "specialization", "", "text", { max: 150, required: false })}</div>`;
  modal("Новый пользователь", "Создайте клиента, тренера или сотрудника клуба.", fields, "Создать", async (values) => {
    const body = { ...values };
    if (body.role !== "trainer") {
      delete body.specialization;
      delete body.experience_years;
    }
    await api("/admin/users", { method: "POST", body });
    toast("Пользователь создан");
    closeModal();
    await renderPage();
  }, true);
}

async function openPaymentModal() {
  const clients = await api("/staff/clients?limit=100&offset=0");
  if (!clients.items.length) {
    toast("Сначала добавьте клиента", "error");
    return;
  }
  const clientChoices = clients.items.map((client) => [client.user_id, client.full_name]);
  const fields = `${field("Клиент", "user_id", clientChoices[0][0], "text", { choices: clientChoices })}
    ${field("Абонемент клиента", "client_membership_id", "", "text", { choices: [[0, "Выберите абонемент"]] })}
    ${field("Сумма, ₽", "amount", "", "number")}
    ${field("Способ оплаты", "method", "card", "text", { choices: [["cash", "Наличные"], ["card", "Банковская карта"], ["transfer", "Перевод"]] })}
    ${field("Примечание / номер чека", "reference", "", "text", { wide: true, max: 200, required: false })}`;
  modal("Зафиксировать оплату", "Платёж будет записан со статусом «оплачен».", fields, "Сохранить платёж", async (values) => {
    await api("/staff/payments", { method: "POST", body: {
      user_id: Number(values.user_id), client_membership_id: Number(values.client_membership_id),
      amount: values.amount, method: values.method, reference: values.reference || null,
    } });
    toast("Оплата записана");
    closeModal();
    await renderPage();
  }, true);
  document.querySelector("#modal-form [name='user_id']")?.addEventListener("change", async (event) => {
    try {
      const client = await api(`/staff/clients/${event.target.value}`);
      const options = client.memberships.map((item) => `<option value="${item.client_membership_id}">${escapeHtml(item.name)} · до ${dateLong(item.end_date)}</option>`).join("");
      const select = document.querySelector("#modal-form [name='client_membership_id']");
      select.innerHTML = options || '<option value="">У клиента нет абонементов</option>';
      if (client.memberships[0]) {
        const plans = await api("/memberships?limit=100&offset=0");
        const plan = plans.find((item) => item.membership_id === client.memberships[0].membership_id);
        document.querySelector("#modal-form [name='amount']").value = plan?.price ?? "";
      }
    } catch (error) { toast(error.message, "error"); }
  });
  document.querySelector("#modal-form [name='user_id']")?.dispatchEvent(new Event("change"));
}

async function openSessionModal(sessionId = null) {
  if (sessionId) {
    const session = await api(`/sessions/${sessionId}`);
    const fields = `${field("Название занятия", "title", session.title, "text", { wide: true, max: 120 })}
      ${field("Дата и время", "start_at", session.starts_at.slice(0, 16), "datetime-local")}
      ${field("Длительность, мин.", "duration_min", session.duration_min, "number")}
      ${field("Описание", "description", session.description || "", "text", { wide: true, required: false })}
      ${field("URL фотографии", "photo_url", session.photo_url || "", "url", { wide: true, max: 300, required: false })}`;
    modal("Изменить занятие", "Время указывается по часовому поясу клуба.", fields, "Сохранить", async (values) => {
      await api(`/admin/sessions/${sessionId}`, { method: "PATCH", body: {
        title: values.title, start_at: values.start_at, duration_min: Number(values.duration_min),
        description: values.description || null, photo_url: values.photo_url || null,
      } });
      toast("Занятие обновлено");
      closeModal();
      await renderPage();
    }, true);
    return;
  }
  const [trainers, halls, types, schedules] = await Promise.all([
    api("/trainers?limit=100&offset=0"), api("/halls?limit=100&offset=0"),
    api("/class-types?limit=100&offset=0"), api("/admin/schedules?limit=100&offset=0"),
  ]);
  if (!trainers.length || !halls.length || !types.length || !schedules.length) {
    toast("Перед занятием добавьте тренера, зал, тип тренировки и расписание.", "error");
    return;
  }
  const fields = `${field("Название", "title", "", "text", { wide: true, max: 120 })}
    ${field("Тренер", "trainer_id", trainers[0].trainer_id, "text", { choices: trainers.map((item) => [item.trainer_id, `${item.name} · ${item.specialization}`]) })}
    ${field("Зал", "hall_id", halls[0].hall_id, "text", { choices: halls.map((item) => [item.hall_id, `${item.name} · ${item.capacity} мест`]) })}
    ${field("Тип занятия", "type_id", types[0].type_id, "text", { choices: types.map((item) => [item.type_id, item.name]) })}
    ${field("Расписание", "schedule_id", schedules[0].schedule_id, "text", { choices: schedules.map((item) => [item.schedule_id, item.name]) })}
    ${field("Дата и время", "start_at", "", "datetime-local")}
    ${field("Длительность, мин.", "duration_min", "60", "number")}
    ${field("Описание", "description", "", "text", { wide: true, required: false })}`;
  modal("Новое занятие", "Занятие появится в расписании после сохранения.", fields, "Создать занятие", async (values) => {
    await api("/admin/sessions", { method: "POST", body: {
      schedule_id: Number(values.schedule_id), trainer_id: Number(values.trainer_id),
      hall_id: Number(values.hall_id), type_id: Number(values.type_id), title: values.title,
      start_at: values.start_at, duration_min: Number(values.duration_min), description: values.description || null,
    } });
    toast("Занятие добавлено в расписание");
    closeModal();
    await renderPage();
  }, true);
}

async function refreshProfile() {
  state.profile = await api("/me");
  renderShell();
}

function bookingActionMessage(error) {
  const errorBox = document.getElementById("modal-error");
  if (errorBox) {
    errorBox.textContent = error.message;
    errorBox.style.display = "block";
  } else {
    toast(error.message, "error");
  }
}

function openRejectBookingModal(bookingId) {
  modal("Отклонить заявку", "Клиент получит уведомление с причиной.", field(
    "Причина", "reason", "", "text", { wide: true, required: false, max: 500 },
  ), "Отклонить", async (values) => {
    await api(`/staff/booking-requests/${bookingId}/reject`, {
      method: "POST", body: { reason: values.reason || null },
    });
    closeModal();
    toast("Заявка отклонена, клиент уведомлён");
    await renderPage();
    await refreshNotificationBadge();
  });
}

async function openRescheduleModal(bookingId, currentSessionId) {
  const result = await api("/sessions?limit=100&offset=0");
  const future = result.items.filter((item) =>
    item.id !== currentSessionId && new Date(item.starts_at) > new Date() && item.free_seats > 0,
  );
  if (!future.length) {
    toast("Нет других занятий со свободными местами.", "error");
    return;
  }
  const choices = future.map((item) => [
    item.id,
    `${dateTime(item.starts_at, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })} · ${item.title} · ${item.hall} · ${item.free_seats} мест`,
  ]);
  modal("Предложить перенос", "Новое время займёт место до ответа клиента.", `
    ${field("Новое занятие", "session_id", choices[0][0], "text", { choices, wide: true })}
    ${field("Комментарий клиенту", "reason", "", "text", { wide: true, required: false, max: 500 })}
  `, "Отправить предложение", async (values) => {
    await api(`/staff/booking-requests/${bookingId}/reschedule`, {
      method: "POST", body: { session_id: Number(values.session_id), reason: values.reason || null },
    });
    closeModal();
    toast("Предложение о переносе отправлено клиенту");
    await renderPage();
    await refreshNotificationBadge();
  }, true);
}

async function openMembershipApprovalModal(button) {
  const requestId = Number(button.dataset.id);
  const fields = `
    <p class="form-note field-wide">Подтвердите только оплату, уже полученную клубом: ${escapeHtml(button.dataset.plan)} · ${money(button.dataset.price)}.</p>
    ${field("Способ оплаты", "method", "cash", "text", { choices: [["cash", "Наличные"], ["card", "Банковская карта"], ["transfer", "Перевод"]] })}
    ${field("Номер чека или комментарий", "reference", "", "text", { required: false, max: 200 })}
  `;
  modal("Подтвердить оплату", `Клиент: ${button.dataset.name}`, fields, "Зафиксировать оплату", async (values) => {
    await api(`/staff/membership-requests/${requestId}/approve`, {
      method: "POST", body: { method: values.method, reference: values.reference || null },
    });
    closeModal();
    toast("Оплата и абонемент зарегистрированы, клиент уведомлён");
    await renderPage();
    await refreshNotificationBadge();
  });
}

async function showBookingHistory(bookingId) {
  const history = await api(`/staff/booking-requests/${bookingId}/history`);
  const rows = history.map((item) => `<div class="history-entry">
    <div class="history-entry-title">${statusBadge(item.new_status)}</div>
    <div class="list-sub">${dateTime(item.created_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })} · ${escapeHtml(item.details || "Изменение статуса")}</div>
  </div>`).join("");
  modal("История записи", `Запись №${bookingId}`, rows || emptyState("История пуста", "События появятся после отправки заявки."), "Закрыть", async () => closeModal());
}

async function handleAction(button) {
  const action = button.dataset.action;
  const id = Number(button.dataset.id);
  if (action === "remove-booking" || action === "remove-trainer") {
    if (!window.confirm("Удалить без возможности восстановления?")) return;
    await api(`/admin/${action === "remove-booking" ? "bookings" : "trainers"}/${id}`, { method: "DELETE" });
    await renderPage();
  } else if (action === "delete-review") {
    await api(`/me/reviews/${id}`, { method: "DELETE" });
    await renderPage();
  } else if (action === "save-booking") {
    const client = Number(document.getElementById("new-client-id").value);
    const detail = await api(`/staff/clients/${client}`);
    const card = detail.memberships.find((c) => c.status === "active" && c.remaining_visits > 0);
    if (!card) return toast("У клиента нет активного абонемента", "error");
    await api("/admin/bookings", { method: "POST", body: { user_id: client,
      session_id: Number(document.getElementById("new-session-id").value), client_membership_id: card.client_membership_id } });
    await renderPage();
  } else if (action === "guest") {
    window.clearInterval(state.healthTimer);
    state.profile = { role: "guest", name: "Гость" };
    state.page = "schedule";
    renderShell();
  } else if (action === "logout" && state.profile?.role === "guest") {
    state.profile = null;
    renderLogin();
  } else if (action === "open-session") {
    state.sessionId = id;
    navigate("session");
  } else if (action === "apply-filters") {
    state.filters = Object.fromEntries([...document.querySelectorAll("[data-filter]")].map((el) => [el.dataset.filter, el.value.trim()]));
    await renderPage();
  } else if (action === "send-review") {
    await api(`/me/bookings/${id}/reviews`, { method: "POST", body: {
      rating: Number(document.getElementById("review-rating").value),
      comment: document.getElementById("review-text").value.trim() || null,
    } });
    await renderPage();
  } else if (action === "close-modal") {
    closeModal();
  } else if (action === "toggle-menu") {
    document.getElementById("sidebar")?.classList.toggle("open");
  } else if (action === "logout") {
    try {
      await api("/auth/logout", { method: "POST" });
    } catch (error) {
      toast(`Локальная сессия закрыта, но серверный выход не подтверждён: ${error.message}`, "error");
    }
    state.token = null;
    state.profile = null;
    renderLogin("Вы вышли из системы.");
  } else if (action === "reload-page") {
    renderPage();
  } else if (action === "dashboard-period") {
    state.dashboardPeriod = Number(button.dataset.period) === 7 ? 7 : 14;
    await renderPage();
  } else if (action === "new-client") {
    openClientModal();
  } else if (action === "client-detail") {
    navigate("client-detail", id);
  } else if (action === "edit-client") {
    const client = await api(`/staff/clients/${id}`);
    openClientModal(client.profile);
  } else if (action === "delete-client") {
    if (!window.confirm("Удалить клиента? Если у него есть история, удаление будет запрещено.")) return;
    await api(`/staff/clients/${id}`, { method: "DELETE" });
    toast("Клиент удалён");
    navigate("clients");
  } else if (action === "assign-membership") {
    await openAssignModal(id);
  } else if (action === "new-trainer") {
    await openTrainerModal();
  } else if (action === "edit-trainer") {
    await openTrainerModal({
      trainer_id: id, user_id: Number(button.dataset.user),
      specialization: button.dataset.specialization, experience_years: button.dataset.experience,
      full_name: button.closest("tr").querySelector(".table-primary").textContent,
    });
  } else if (action === "new-membership") {
    openMembershipModal();
  } else if (action === "edit-membership") {
    openMembershipModal({ membership_id: id, name: button.dataset.name, price: button.dataset.price, visit_count: button.dataset.visits, duration_days: button.dataset.days });
  } else if (action === "delete-membership") {
    if (!window.confirm("Удалить тариф? Тарифы, назначенные клиентам, удалить нельзя.")) return;
    await api(`/admin/memberships/${id}`, { method: "DELETE" });
    toast("Тариф удалён");
    await renderPage();
  } else if (action === "mark-visit") {
    await api(`/staff/visits/${id}/attendance?outcome=${button.dataset.outcome}`, { method: "PUT" });
    toast(button.dataset.outcome === "attended" ? "Посещение отмечено" : "Неявка зафиксирована");
    await renderPage();
    await refreshNotificationBadge();
  } else if (action === "request-membership") {
    await api("/me/memberships", { method: "POST", body: { membership_id: id } });
    toast("Абонемент оформлен");
    await renderPage();
    await refreshNotificationBadge();
  } else if (action === "cancel-booking-request") {
    if (!window.confirm("Отменить запись? Свободное место и посещение по абонементу будут восстановлены по правилам клуба.")) return;
    await api(`/me/bookings/${id}`, { method: "DELETE" });
    toast("Запись отменена");
    await renderPage();
    await refreshNotificationBadge();
  } else if (action === "answer-reschedule") {
    const accept = button.dataset.accept === "true";
    await api(`/me/booking-requests/${id}/reschedule-response`, {
      method: "POST", body: { accept },
    });
    toast(accept ? "Новое время подтверждено" : "Предложение отклонено");
    await renderPage();
    await refreshNotificationBadge();
  } else if (action === "read-notification") {
    await api(`/notifications/${id}/read`, { method: "PUT" });
    await renderPage();
    await refreshNotificationBadge();
  } else if (action === "approve-booking") {
    await api(`/staff/booking-requests/${id}/approve`, { method: "POST" });
    toast("Запись подтверждена, посещение списано");
    await renderPage();
    await refreshNotificationBadge();
  } else if (action === "reject-booking") {
    openRejectBookingModal(id);
  } else if (action === "cancel-staff-booking") {
    modal("Отменить запись", "Клиент получит уведомление с причиной отмены.", field(
      "Причина отмены", "reason", "", "text", { wide: true, required: false, max: 500 },
    ), "Отменить запись", async (values) => {
      await api(`/staff/booking-requests/${id}/cancel`, {
        method: "POST", body: { reason: values.reason || null },
      });
      closeModal();
      toast("Запись отменена, клиент уведомлён");
      await renderPage();
      await refreshNotificationBadge();
    });
  } else if (action === "offer-reschedule") {
    await openRescheduleModal(id, Number(button.dataset.session));
  } else if (action === "booking-history") {
    await showBookingHistory(id);
  } else if (action === "approve-membership-request") {
    await openMembershipApprovalModal(button);
  } else if (action === "reject-membership-request") {
    modal("Отклонить заявку на абонемент", "Клиент увидит причину отказа.", field(
      "Причина", "reason", "", "text", { wide: true, required: false, max: 500 },
    ), "Отклонить", async (values) => {
      await api(`/staff/membership-requests/${id}/reject`, {
        method: "POST", body: { reason: values.reason || null },
      });
      closeModal();
      toast("Заявка отклонена, клиент уведомлён");
      await renderPage();
      await refreshNotificationBadge();
    });
  } else if (action === "apply-visit-filter" || action === "apply-finance-filter" || action === "apply-schedule-filter") {
    await renderPage();
  } else if (action === "clear-visit-filter") {
    document.getElementById("visit-from").value = "";
    document.getElementById("visit-to").value = "";
    await renderPage();
  } else if (action === "clear-finance-filter") {
    document.getElementById("finance-from").value = "";
    document.getElementById("finance-to").value = "";
    await renderPage();
  } else if (action === "clear-schedule-filter") {
    document.getElementById("schedule-date").value = "";
    await renderPage();
  } else if (action === "new-payment") {
    await openPaymentModal();
  } else if (action === "new-session") {
    await openSessionModal();
  } else if (action === "edit-session") {
    await openSessionModal(id);
  } else if (action === "delete-session") {
    if (!window.confirm("Удалить занятие? Занятия с записями удалить нельзя.")) return;
    await api(`/admin/sessions/${id}`, { method: "DELETE" });
    toast("Занятие удалено");
    await renderPage();
  } else if (action === "book-session") {
    const memberships = await api("/me/memberships");
    const active = memberships.filter((item) => item.status === "active" && item.remaining_visits > 0);
    if (!active.length) {
      toast("Для записи нужен действующий абонемент с посещениями.", "error");
      navigate("memberships");
      return;
    }
    const choices = active.map((item) => [item.client_membership_id, `Абонемент №${item.client_membership_id} · ${item.remaining_visits} посещ.`]);
    modal("Запись на тренировку", "Выберите подходящий абонемент. Занятие спишется сразу.", field("Абонемент", "client_membership_id", choices[0][0], "text", { choices }), "Отправить заявку", async (values) => {
      await api("/me/bookings", { method: "POST", body: { session_id: id, client_membership_id: Number(values.client_membership_id) } });
      toast("Вы записаны на занятие");
      closeModal();
      await renderPage();
      await refreshNotificationBadge();
    });
  } else if (action === "new-user") {
    await openUserModal();
  } else if (action === "edit-user") {
    await openUserModal({ user_id: id, full_name: button.dataset.name, email: button.dataset.email, phone: button.dataset.phone });
  } else if (action === "delete-user") {
    if (!window.confirm("Удалить учётную запись? Связанные с клубной историей аккаунты удалить нельзя.")) return;
    await api(`/admin/users/${id}`, { method: "DELETE" });
    toast("Учётная запись удалена");
    await renderPage();
  } else if (action === "new-reference") {
    await openReferenceModal(button.dataset.kind);
  } else if (action === "edit-reference") {
    await openReferenceModal(button.dataset.kind, id);
  } else if (action === "delete-reference") {
    const resource = referenceResources[button.dataset.kind];
    if (!resource) return;
    if (!window.confirm(`Удалить ${resource.label}? Используемые записи удалить нельзя.`)) return;
    await api(`${resource.endpoint}/${id}`, { method: "DELETE" });
    toast("Запись справочника удалена");
    await renderPage();
  }
}

document.addEventListener("click", async (event) => {
  const removeAccountButton = event.target.closest("[data-remove-account]");
  if (removeAccountButton) {
    try {
      state.rememberedAccounts = await deleteRememberedAccount(
        removeAccountButton.dataset.removeAccount,
      );
      renderRememberedAccounts();
    } catch (error) {
      toast(error.message || "Не удалось удалить аккаунт.", "error");
    }
    return;
  }
  const accountButton = event.target.closest("[data-account-email]");
  if (accountButton) {
    const emailInput = document.querySelector("#login-form [name=email]");
    if (emailInput) {
      const email = accountButton.dataset.accountEmail;
      emailInput.value = email;
      const passwordInput = document.querySelector("#login-form [name=password]");
      if (passwordInput && getAccountStore()) {
        try {
          passwordInput.value = await getAccountStore().get_password(email) || "";
        } catch (error) {
          toast(error.message || "Не удалось получить сохранённый пароль.", "error");
          passwordInput.value = "";
        }
      }
      passwordInput?.focus();
    }
    return;
  }
  const authModeButton = event.target.closest("[data-auth-mode]");
  if (authModeButton) {
    renderLogin("", authModeButton.dataset.authMode);
    return;
  }
  const pageButton = event.target.closest("[data-page]");
  if (pageButton) {
    navigate(pageButton.dataset.page);
    return;
  }
  const actionButton = event.target.closest("[data-action]");
  if (!actionButton) return;
  if (actionButton.classList.contains("modal-backdrop") && event.target !== actionButton) return;
  try {
    await handleAction(actionButton);
  } catch (error) {
    const modalError = document.getElementById("modal-error");
    if (modalError && state.modalSubmit) {
      modalError.textContent = error.message;
      modalError.style.display = "block";
    } else {
      toast(error.message, "error");
    }
  }
});

document.addEventListener("input", (event) => {
  if (event.target.id === "client-search") {
    state.clientSearch = event.target.value;
    window.clearTimeout(state.searchTimer);
    state.searchTimer = window.setTimeout(() => renderPage(), 260);
  }
});

document.addEventListener("change", (event) => {
  if (event.target.id === "dashboard-period") {
    state.dashboardPeriod = Number(event.target.value) === 7 ? 7 : 14;
    renderPage();
  }
});

document.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  try {
    if (form.id === "global-search-form") {
      state.clientSearch = form.elements.q.value.trim();
      navigate("clients");
      return;
    }
    if (form.id === "login-form") {
      const errorBox = document.getElementById("login-error");
      const button = form.querySelector("button[type=submit]");
      button.disabled = true;
      button.textContent = "Проверяем доступ…";
      if (errorBox) errorBox.style.display = "none";
      const values = readForm(form);
      const rememberPassword = form.elements.remember_password?.checked ?? false;
      const result = await api("/auth/login", {
        method: "POST",
        body: { email: values.email, password: values.password },
        auth: false,
      });
      state.token = result.access_token;
      state.profile = await api("/me");
      try {
        state.rememberedAccounts = await saveRememberedCredentials(
          values.email,
          values.password,
          rememberPassword,
        );
      } catch (error) {
        toast(error.message || "Не удалось сохранить данные аккаунта на этом устройстве.", "error");
      }
      navigate("dashboard");
      return;
    }
    if (form.id === "register-form") {
      const values = readForm(form);
      const errorBox = document.getElementById("login-error");
      const button = form.querySelector("button[type=submit]");
      const rememberPassword = form.elements.remember_password?.checked ?? false;
      if (values.password !== values.password_confirm) {
        if (errorBox) {
          errorBox.textContent = "Пароли не совпадают.";
          errorBox.style.display = "block";
        }
        return;
      }
      button.disabled = true;
      button.textContent = "Создаём аккаунт…";
      if (errorBox) errorBox.style.display = "none";
      const result = await api("/auth/register", {
        method: "POST",
        body: {
          full_name: values.full_name,
          email: values.email,
          phone: values.phone,
          password: values.password,
        },
        auth: false,
      });
      state.token = result.access_token;
      state.profile = await api("/me");
      try {
        state.rememberedAccounts = await saveRememberedCredentials(
          values.email,
          values.password,
          rememberPassword,
        );
      } catch (error) {
        toast(error.message || "Не удалось сохранить данные аккаунта на этом устройстве.", "error");
      }
      navigate("dashboard");
      return;
    }
    if (form.id === "modal-form") {
      const button = form.querySelector('button[type="submit"]');
      button.disabled = true;
      await state.modalSubmit(readForm(form));
      return;
    }
    if (form.id === "profile-form") {
      const values = readForm(form);
      await api("/me", { method: "PATCH", body: values });
      toast("Профиль обновлён");
      await refreshProfile();
      return;
    }
    if (form.id === "password-form") {
      const values = readForm(form);
      if (!values.current_password || !values.new_password) {
        toast("Введите текущий и новый пароль.", "error");
        return;
      }
      await api("/me", { method: "PATCH", body: { current_password: values.current_password, new_password: values.new_password } });
      form.reset();
      toast("Пароль изменён");
    }
  } catch (error) {
    if (form.id === "login-form" || form.id === "register-form") {
      const errorBox = document.getElementById("login-error");
      if (errorBox) {
        errorBox.textContent = error.message;
        errorBox.style.display = "block";
      }
      if (form.id === "login-form" && error.status === 401) {
        const store = getAccountStore();
        const email = form.elements.email?.value.trim();
        const enteredPassword = form.elements.password?.value || "";
        if (store && email) {
          try {
            const savedPassword = await store.get_password(email);
            if (savedPassword && savedPassword === enteredPassword) {
              await store.forget_password(email);
              if (errorBox) {
                errorBox.textContent = `${error.message}. Сохранённый пароль удалён: введите пароль вручную.`;
              }
            }
          } catch {
            // Если хранилище недоступно, просто показываем исходную ошибку.
          }
        }
      }
      const button = form.querySelector("button[type=submit]");
      button.disabled = !state.serverAvailable;
      button.textContent = form.id === "register-form" ? "Создать аккаунт →" : "Войти в систему →";
    } else if (form.id === "modal-form") {
      const errorBox = document.getElementById("modal-error");
      if (errorBox) {
        errorBox.textContent = error.message;
        errorBox.style.display = "block";
      }
      form.querySelector('button[type="submit"]').disabled = false;
    } else {
      toast(error.message, "error");
    }
  }
});

initialize();
