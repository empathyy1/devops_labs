const rows = document.querySelector("#games");
const rowTemplate = document.querySelector("#game-row");
const filters = document.querySelectorAll(".filters button");
const editor = document.querySelector("#editor");
const form = document.querySelector("#game-form");
const confirmation = document.querySelector("#confirmation");
const deleteForm = document.querySelector("#delete-form");
const addButton = document.querySelector("#add-game");
const loadError = document.querySelector("#load-error");
const loading = document.querySelector("#loading");
const statusNames = {};

let games = [];
let currentFilter = "all";

// Берём подписи из фильтров, чтобы они совпадали в таблице и в форме.
for (const button of filters) {
  const status = button.dataset.status;
  if (status !== "all") {
    statusNames[status] = button.textContent;
    form.elements.status.add(new Option(button.textContent, status));
  }
  button.addEventListener("click", () => selectFilter(status));
}
for (let rating = 1; rating <= 10; rating++) {
  form.elements.rating.add(new Option(rating, rating));
}

async function request(path, method = "GET", data = null) {
  const options = { method };
  if (data !== null) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(data);
  }

  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Сервер недоступен. Проверьте подключение и повторите попытку.");
  }
  if (response.status === 204) return;

  const result = await response.json().catch(() => null);
  if (!response.ok || result === null) {
    throw new Error(result?.detail || "Сервер не смог обработать запрос.");
  }
  return result;
}

function createRow(game) {
  const row = rowTemplate.content.firstElementChild.cloneNode(true);
  row.querySelector(".name").textContent = game.title;
  const badge = row.querySelector(".badge");
  badge.dataset.status = game.status;
  badge.textContent = statusNames[game.status];
  if (game.rating === null) {
    row.querySelector(".rating").textContent = "—";
  } else {
    row.querySelector(".rating strong").textContent = game.rating;
  }

  const edit = row.querySelector(".edit");
  const remove = row.querySelector(".delete");
  edit.setAttribute("aria-label", "Редактировать " + game.title);
  remove.setAttribute("aria-label", "Удалить " + game.title);
  edit.addEventListener("click", () => openEditor(game));
  remove.addEventListener("click", () => {
    deleteForm.dataset.id = game.id;
    document.querySelector("#delete-title").textContent = game.title;
    confirmation.showModal();
  });
  return row;
}

function selectFilter(status) {
  currentFilter = status;
  for (const button of filters) {
    button.setAttribute("aria-pressed", button.dataset.status === status);
  }
  const visible = games.filter(game => status === "all" || game.status === status);
  rows.replaceChildren(...visible.map(createRow));
  document.querySelector("#empty").hidden = games.length > 0;
  document.querySelector("#no-matches").hidden = games.length === 0 || visible.length > 0;
}

async function loadGames() {
  const total = document.querySelector("#total");
  const completed = document.querySelector("#completed");
  loading.hidden = false;
  loadError.hidden = true;
  document.querySelector("#empty").hidden = true;
  document.querySelector("#no-matches").hidden = true;
  rows.replaceChildren();
  addButton.disabled = true;
  for (const button of filters) button.disabled = true;
  try {
    games = await request("/api/games");
    total.textContent = games.length;
    completed.textContent = games.filter(game => game.status === "completed").length;
    selectFilter(currentFilter);
    addButton.disabled = false;
    for (const button of filters) button.disabled = false;
  } catch (error) {
    total.textContent = completed.textContent = "—";
    loadError.querySelector("p").textContent = error.message;
    loadError.hidden = false;
  } finally {
    loading.hidden = true;
  }
}

function openEditor(game = null) {
  form.dataset.id = game?.id ?? "";
  document.querySelector("#editor-heading").textContent = game ? "Редактировать игру" : "Добавить игру";
  form.querySelector(".primary").textContent = game ? "Сохранить" : "Добавить игру";
  form.elements.title.value = game?.title ?? "";
  form.elements.status.value = game?.status ?? "planned";
  form.elements.rating.value = game?.rating ?? "";
  editor.showModal();
}

async function submitChange(dialog, method, data = null) {
  const activeForm = dialog.querySelector("form");
  const id = activeForm.dataset.id;
  const path = id ? "/api/games/" + id : "/api/games";
  const errorMessage = activeForm.querySelector(".form-error");
  errorMessage.textContent = "";
  for (const control of activeForm.elements) control.disabled = true;
  try {
    await request(path, method, data);
    dialog.close();
    // Новая игра должна быть видна даже при другом выбранном статусе.
    if (method === "POST" && currentFilter !== data.status) currentFilter = "all";
    await loadGames();
  } catch (error) {
    errorMessage.textContent = error.message;
  } finally {
    for (const control of activeForm.elements) control.disabled = false;
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  const title = form.elements.title.value.trim();
  if (!title) {
    form.querySelector(".form-error").textContent = "Введите название игры.";
    form.elements.title.focus();
    return;
  }
  const rating = form.elements.rating.value;
  submitChange(editor, form.dataset.id ? "PUT" : "POST", {
    title,
    status: form.elements.status.value,
    rating: rating === "" ? null : Number(rating),
  });
});

deleteForm.addEventListener("submit", event => {
  event.preventDefault();
  submitChange(confirmation, "DELETE");
});

for (const dialog of [editor, confirmation]) {
  for (const button of dialog.querySelectorAll(".cancel")) {
    button.addEventListener("click", () => dialog.close());
  }
  dialog.addEventListener("cancel", event => {
    if (dialog.querySelector("button:disabled")) event.preventDefault();
  });
  dialog.addEventListener("close", () => {
    dialog.querySelector(".form-error").textContent = "";
  });
}

addButton.addEventListener("click", () => openEditor());
document.querySelector("#add-first").addEventListener("click", () => openEditor());
document.querySelector("#reset-filter").addEventListener("click", () => selectFilter("all"));
document.querySelector("#retry").addEventListener("click", loadGames);

loadGames();
