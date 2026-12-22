// Личный кабинет клиента, админские кнопки записей и поиск по спискам
const list = (data) => data.items || data;

export async function accountPage(ui, loadBookings) {
  const [cards, plans, bookings, visits, reviews] = await Promise.all([
    ui.api("/me/memberships"), ui.api("/memberships?limit=100&offset=0"),
    loadBookings(), ui.api("/me/visits"), ui.api("/me/reviews"),
  ]);
  const e = ui.escapeHtml;
  const me = ui.state.profile;
  const rows = (items, empty) => items.join("") || `<p>${empty}</p>`;
  const active = (b) => b.status === "confirmed" && b.attendance === "pending" && new Date(b.starts_at) > new Date();
  const marks = { attended: "Посещено", no_show: "Неявка", pending: "Ожидает", not_applicable: "Не применимо" };
  const block = (title, body) => `<section class="panel account-block"><h3>${title}</h3>${body}</section>`;
  return `${block(e(me.name), `<p>${e(me.email || "")}<br>${e(me.phone || "")}</p>`)}
    ${block("Мой абонемент", rows(cards.map((c) => `<p><b>${e(list(plans).find((p) => p.membership_id === c.membership_id)?.name || "Абонемент")}</b><br>
      ${c.status === "active" ? "Активен" : "Не активен"} до ${ui.dateTime(c.end_date, { year: "numeric" })}<br>Осталось занятий: ${c.remaining_visits}</p>`), "Абонемента пока нет."))}
    ${block("Мои записи", rows(bookings.map((b) => `<p><b>${e(b.title || "Занятие")}</b> · ${ui.dateTime(b.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })}<br>
      ${b.status === "cancelled" ? "Отменена" : marks[b.attendance]}
      ${active(b) ? `<button class="button button-secondary button-small" data-action="cancel-booking-request" data-id="${b.booking_id}">Отменить</button>` : ""}</p>`), "Записей нет."))}
    ${block("История посещений", rows(bookings.filter((b) => b.attendance === "attended").map((b) => `<p>${ui.dateTime(b.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" })} · ${e(b.title || "Занятие")}</p>`), `Посещений: ${list(visits).length}.`))}
    ${block("Мои отзывы", rows(list(reviews).map((r) => `<p>${r.rating}/5 · ${e(r.comment || "")}
      <button class="button button-danger button-small" data-action="delete-review" data-id="${r.review_id}">Удалить</button></p>`), "Отзывов пока нет."))}`;
}

export async function bookingForm(ui) {
  const [clients, sessions] = await Promise.all([ui.api("/staff/clients?limit=50&offset=0"), ui.api("/sessions?limit=100")]);
  const options = (items) => items.map(([id, name]) => `<option value="${id}">${ui.escapeHtml(name)}</option>`).join("");
  return `<div class="panel account-block"><h3>Новая запись</h3><div class="filter-row">
    <select class="input" id="new-client-id">${options(list(clients).map((c) => [c.user_id, c.full_name]))}</select>
    <select class="input" id="new-session-id">${options(list(sessions).map((s) => [s.id, `${s.title} · ${s.starts_at.slice(0, 16).replace("T", " ")}`]))}</select>
    <button class="button button-primary" data-action="save-booking">Записать</button></div></div>`;
}

export function addListTools() {
  const content = document.getElementById("main-content");
  const items = [...content.querySelectorAll("tbody tr, .plan-card, .list-row")];
  if (!items.length) return;
  const bar = document.createElement("div");
  bar.className = "filter-row account-block";
  bar.innerHTML = `<input class="input" type="search" placeholder="Поиск и фильтр по тексту">
    <select class="input"><option value="0">Исходный порядок</option><option value="1">А → Я</option><option value="-1">Я → А</option></select>`;
  const [input, select] = bar.children;
  input.addEventListener("input", () => items.forEach((el) => {
    el.style.display = el.textContent.toLowerCase().includes(input.value.toLowerCase()) ? "" : "none";
  }));
  select.addEventListener("change", () => {
    const direction = Number(select.value);
    const sorted = direction ? [...items].sort((a, b) => direction * a.textContent.trim().localeCompare(b.textContent.trim(), "ru")) : items;
    sorted.forEach((el) => el.parentNode.appendChild(el));
  });
  content.prepend(bar);
}
