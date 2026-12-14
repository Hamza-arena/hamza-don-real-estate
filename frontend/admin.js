const adminPages = [...document.querySelectorAll(".admin-page")];
const navButtons = [...document.querySelectorAll(".admin-nav-link")];
const breadcrumb = document.querySelector("#breadcrumb-current");
const toast = document.querySelector("#admin-toast");
const globalSearch = document.querySelector("#global-search");
let globalQuery = "";
let toastTimer;

function showPage(pageName) {
  const target = document.querySelector(`#page-${pageName}`);
  if (!target) return;
  adminPages.forEach((page) => page.classList.toggle("active", page === target));
  navButtons.forEach((button) => button.classList.toggle("active", button.dataset.page === pageName));
  breadcrumb.textContent = target.dataset.title;
  document.querySelector("#admin-sidebar").classList.remove("open");
  document.querySelector("#admin-menu-toggle").setAttribute("aria-expanded", "false");
  if (globalSearch) globalSearch.value = "";
  globalQuery = "";
  refreshTables();
}

navButtons.forEach((button) => button.addEventListener("click", () => showPage(button.dataset.page)));
document.querySelectorAll("[data-open-page]").forEach((button) => {
  button.addEventListener("click", () => showPage(button.dataset.openPage));
});

function refreshTables() {
  const activePage = document.querySelector(".admin-page.active");
  if (!activePage) return;
  activePage.querySelectorAll(".table-panel").forEach((panel) => {
    const localQuery = panel.querySelector(".table-filter-input")?.value.trim().toLocaleLowerCase() || "";
    const query = [globalQuery, localQuery].filter(Boolean).join(" ");
    const selects = [...panel.querySelectorAll(".status-filter")];
    panel.querySelectorAll("tbody tr").forEach((row) => {
      const content = `${row.dataset.search || ""} ${row.textContent}`.toLocaleLowerCase();
      const queryMatch = !query || query.split(/\s+/).every((term) => content.includes(term));
      const filtersMatch = selects.every((select) => !select.value || content.includes(select.value.toLocaleLowerCase()));
      row.classList.toggle("admin-row-hidden", !(queryMatch && filtersMatch));
    });
  });
}

document.querySelectorAll(".table-filter-input").forEach((input) => input.addEventListener("input", refreshTables));
document.querySelectorAll(".status-filter").forEach((select) => select.addEventListener("change", refreshTables));
globalSearch.addEventListener("input", () => {
  globalQuery = globalSearch.value.trim().toLocaleLowerCase();
  refreshTables();
});

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3500);
}

document.querySelectorAll("[data-toast]").forEach((button) => {
  button.addEventListener("click", () => showToast(button.dataset.toast));
});

document.querySelector("[data-admin-logout]")?.addEventListener("click", async (event) => {
  event.preventDefault();
  try {
    const tokenResponse = await fetch("/api/auth/csrf", { credentials: "same-origin" });
    const { csrf_token: csrfToken } = await tokenResponse.json();
    await fetch("/api/auth/logout", {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrfToken },
    });
  } finally {
    window.location.assign("/admin/login");
  }
});
document.querySelector("#admin-notifications").addEventListener("click", () => {
  showToast("Sample admin alerts only. Live notification delivery is not connected.");
});

document.querySelector("#dataset-file").addEventListener("change", (event) => {
  const file = event.currentTarget.files?.[0];
  document.querySelector("#selected-file").textContent = file
    ? `${file.name} selected locally. It has not been uploaded or processed.`
    : "No file selected.";
});

const sidebar = document.querySelector("#admin-sidebar");
const menuToggle = document.querySelector("#admin-menu-toggle");
menuToggle.addEventListener("click", () => {
  const open = sidebar.classList.toggle("open");
  menuToggle.setAttribute("aria-expanded", String(open));
  menuToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
});

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLocaleLowerCase() === "k") {
    event.preventDefault();
    globalSearch.focus();
  }
});
