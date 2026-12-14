const directory = document.querySelector("#database-directory-grid");
const search = document.querySelector("#database-search");
const filters = [...document.querySelectorAll("[data-filter]")];
let activeFilter = "all";

function refreshDirectory() {
  if (!directory) return;
  const query = (search?.value || "").trim().toLocaleLowerCase();
  let visible = 0;
  directory.querySelectorAll(".database-table-card").forEach((card) => {
    const key = card.dataset.key || "";
    const label = card.textContent.toLocaleLowerCase();
    const matchesSearch = !query || label.includes(query) || key.includes(query);
    const matchesFilter = activeFilter === "all"
      || (activeFilter === "populated" && Number(card.dataset.count) > 0)
      || (activeFilter === "models" && /(model|valuation|risk|profit|recommendation)/.test(key));
    card.hidden = !(matchesSearch && matchesFilter);
    if (!card.hidden) visible += 1;
  });
  const empty = document.querySelector(".directory-empty");
  if (empty) empty.hidden = visible > 0;
}

search?.addEventListener("input", refreshDirectory);
filters.forEach((button) => button.addEventListener("click", () => {
  activeFilter = button.dataset.filter;
  filters.forEach((item) => item.classList.toggle("selected", item === button));
  refreshDirectory();
}));

document.querySelector(".database-directory")?.addEventListener("toggle", (event) => {
  if (event.target.matches("details")) {
    const icon = event.target.querySelector(".directory-toggle");
    if (icon) icon.textContent = event.target.open ? "−" : "+";
  }
});

document.querySelector("#record-search")?.addEventListener("input", (event) => {
  const query = event.currentTarget.value.trim().toLocaleLowerCase();
  document.querySelectorAll("#record-table tbody tr").forEach((row) => {
    row.hidden = query && !row.textContent.toLocaleLowerCase().includes(query);
  });
});
