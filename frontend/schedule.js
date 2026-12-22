// Расписание карточками, страница занятия и список тренеров
const list = (data) => data.items || data;

// Порядок: ссылка из базы → своё фото photos/<тип>.jpg → рисунок photos/<тип>.svg
const PHOTOS = { "Йога": "yoga", "Пилатес": "pilates", "Кроссфит": "crossfit",
  "Силовой тренинг": "strength", "Стретчинг": "stretching", "Функциональный тренинг": "functional" };

const photo = (ui, s) => {
  const name = PHOTOS[s.class_type] || "functional";
  const sources = [s.photo_url, `/static/photos/${name}.jpg`, `/static/photos/${name}.svg`].filter(Boolean);
  return `<div class="class-photo"><img src="${ui.escapeHtml(sources[0])}" alt="${ui.escapeHtml(s.title)}"
    data-next="${ui.escapeHtml(sources.slice(1).join("|"))}"
    onerror="const n=this.dataset.next.split('|'); const u=n.shift(); this.dataset.next=n.join('|'); if(u) this.src=u; else this.remove()"></div>`;
};

const when = (ui, s) => ui.dateTime(s.starts_at, { year: "numeric", hour: "2-digit", minute: "2-digit" });

function controls(ui, s) {
  const role = ui.state.profile.role;
  if (role === "client") {
    const closed = s.free_seats < 1 || s.hall_available === false;
    return `<button class="button button-primary button-small" data-action="book-session" data-id="${s.id}"${closed ? " disabled" : ""}>Записаться</button>`;
  }
  if (role === "admin") {
    return `<button class="button button-secondary button-small" data-action="edit-session" data-id="${s.id}">Изменить</button>
      <button class="button button-danger button-small" data-action="delete-session" data-id="${s.id}">Удалить</button>`;
  }
  return "";
}

function select(ui, key, label, options) {
  const current = String(ui.state.filters?.[key] ?? "");
  return `<label class="field"><span class="field-label">${label}</span><select class="input" data-filter="${key}">
    ${options.map(([value, name]) => `<option value="${value}"${String(value) === current ? " selected" : ""}>${ui.escapeHtml(name)}</option>`).join("")}</select></label>`;
}

export async function cardsPage(ui) {
  const filters = ui.state.filters || {};
  const params = new URLSearchParams({ limit: "100" });
  Object.entries(filters).forEach(([key, value]) => value && params.set(key, value));
  const [result, trainers, halls, types] = await Promise.all([
    ui.api(`/sessions?${params}`), ui.api("/trainers"), ui.api("/halls"), ui.api("/class-types"),
  ]);
  const all = [["", "Все"]];
  const add = ui.state.profile.role === "admin"
    ? `<button class="button button-primary" data-action="new-session">Добавить занятие</button>` : "";
  return `${ui.heading("Календарь клуба", "Расписание тренировок", `Найдено занятий: ${result.total}`, add)}
    <div class="filter-row">
      <label class="field"><span class="field-label">Поиск</span><input class="input" data-filter="q" value="${ui.escapeHtml(filters.q || "")}"></label>
      <label class="field"><span class="field-label">Дата</span><input class="input" type="date" data-filter="date" value="${ui.escapeHtml(filters.date || "")}"></label>
      ${select(ui, "trainer_id", "Тренер", all.concat(list(trainers).map((t) => [t.trainer_id, t.full_name || t.name])))}
      ${select(ui, "hall_id", "Зал", all.concat(list(halls).map((h) => [h.hall_id, h.name])))}
      ${select(ui, "class_type_id", "Тип", all.concat(list(types).map((t) => [t.type_id, t.name])))}
      ${select(ui, "sort", "Сортировка", [["starts_at", "Сначала ранние"], ["-starts_at", "Сначала поздние"], ["title", "По названию"]])}
      <button class="button button-primary" data-action="apply-filters">Применить</button>
    </div>
    <div class="cards-grid">${result.items.map((s) => `<article class="plan-card">
      ${photo(ui, s)}<div class="plan-name">${ui.escapeHtml(s.title)}</div>
      <div class="plan-feature">${when(ui, s)} · ${s.duration_min} мин.</div>
      <div class="plan-feature">${ui.escapeHtml(s.trainer)} · ${ui.escapeHtml(s.hall)}</div>
      <div class="plan-feature">Свободно мест: ${s.free_seats}</div>
      <button class="button button-secondary button-small" data-action="open-session" data-id="${s.id}">Подробнее</button>
      ${controls(ui, s)}</article>`).join("") || ui.emptyState("Ничего не найдено", "Измените фильтры.")}</div>`;
}

export async function sessionPage(ui) {
  const id = ui.state.sessionId;
  const client = ui.state.profile.role === "client";
  const [s, reviews, bookings, mine] = await Promise.all([
    ui.api(`/sessions/${id}`), ui.api(`/sessions/${id}/reviews`),
    client ? ui.api("/me/bookings") : [], client ? ui.api("/me/reviews") : [],
  ]);
  const reviewed = new Set(list(mine).map((r) => r.booking_id));
  const attended = bookings.find((b) => b.session_id === id && b.attendance === "attended" && !reviewed.has(b.booking_id));
  const form = attended ? `<div class="filter-row">
    <label class="field"><span class="field-label">Оценка</span><select class="input" id="review-rating">${[5, 4, 3, 2, 1].map((n) => `<option>${n}</option>`).join("")}</select></label>
    <label class="field"><span class="field-label">Отзыв</span><input class="input" id="review-text" maxlength="500"></label>
    <button class="button button-primary" data-action="send-review" data-id="${attended.booking_id}">Отправить</button></div>` : "";
  return `<button class="button button-link" data-page="schedule">← К расписанию</button>
    <section class="panel class-page">${photo(ui, s)}<h2>${ui.escapeHtml(s.title)}</h2>
    <p>${ui.escapeHtml(s.description || "")}</p>
    <p>Тренер: ${ui.escapeHtml(s.trainer)}<br>Зал: ${ui.escapeHtml(s.hall)}<br>Время: ${when(ui, s)}, ${s.duration_min} мин.<br>
    Вместимость: ${s.capacity}<br>Свободно мест: ${s.free_seats}</p>${controls(ui, s)}</section>
    <section class="panel"><h3>Отзывы</h3>${form}${reviews.map((r) => `<p><b>${ui.escapeHtml(r.author)}</b> · ${r.rating}/5<br>${ui.escapeHtml(r.comment || "")}</p>`).join("") || "<p>Отзывов пока нет.</p>"}</section>`;
}

export async function trainersList(ui) {
  const trainers = list(await ui.api("/trainers"));
  const q = (ui.state.filters?.trainer_q || "").toLowerCase();
  const rows = trainers
    .filter((t) => `${t.full_name || t.name} ${t.specialization}`.toLowerCase().includes(q))
    .sort((a, b) => (a.full_name || a.name).localeCompare(b.full_name || b.name, "ru"));
  return `${ui.heading("Команда", "Тренеры клуба", "Поиск по имени и специализации")}
    <div class="filter-row"><input class="input" data-filter="trainer_q" value="${ui.escapeHtml(q)}"><button class="button button-primary" data-action="apply-filters">Найти</button></div>
    <div class="cards-grid">${rows.map((t) => `<article class="plan-card"><div class="plan-name">${ui.escapeHtml(t.full_name || t.name)}</div>
      <div class="plan-feature">${ui.escapeHtml(t.specialization || "")}</div></article>`).join("")}</div>`;
}
