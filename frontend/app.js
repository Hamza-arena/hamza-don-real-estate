const searchForm = document.querySelector("#search-form");
const searchFeedback = document.querySelector("#search-feedback");
const propertyCards = [...document.querySelectorAll(".property-card")];
const toolTabs = [...document.querySelectorAll(".search-tab")];
const demoDialog = document.querySelector("#demo-dialog");

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const values = new FormData(searchForm);
  const query = String(values.get("query") || "").trim().toLocaleLowerCase();
  const type = String(values.get("property_type") || "").toLocaleLowerCase();
  const city = String(values.get("city") || "").toLocaleLowerCase();
  let visible = 0;

  for (const card of propertyCards) {
    const matches = (!query || card.dataset.search.includes(query))
      && (!type || card.dataset.type === type)
      && (!city || card.dataset.city.toLocaleLowerCase() === city);
    card.hidden = !matches;
    if (matches) visible += 1;
  }

  searchFeedback.textContent = visible
    ? `${visible} sample ${visible === 1 ? "property" : "properties"} found. Listings and prices are demo entries.`
    : "No sample listing matches those filters. Try another location or property type.";
  document.querySelector("#properties").scrollIntoView({ behavior: "smooth", block: "start" });
});

toolTabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    toolTabs.forEach((item) => item.classList.toggle("selected", item === tab));
    if (tab.dataset.tool !== "Search Property") {
      searchFeedback.textContent = `${tab.dataset.tool} preview is coming soon. Sample property search is ready below.`;
    } else {
      searchFeedback.textContent = "";
    }
  });
});

document.querySelectorAll(".favorite").forEach((button) => {
  button.addEventListener("click", () => {
    const saved = button.classList.toggle("saved");
    button.textContent = saved ? "♥" : "♡";
    button.setAttribute("aria-pressed", String(saved));
  });
});

document.querySelector("#demo-button").addEventListener("click", () => demoDialog.showModal());
document.querySelector(".dialog-close").addEventListener("click", () => demoDialog.close());
document.querySelector("#dialog-explore").addEventListener("click", () => {
  demoDialog.close();
  document.querySelector("#properties").scrollIntoView({ behavior: "smooth" });
});
demoDialog.addEventListener("click", (event) => {
  if (event.target === demoDialog) demoDialog.close();
});

document.querySelector(".menu-toggle").addEventListener("click", (event) => {
  const button = event.currentTarget;
  const nav = document.querySelector(".main-nav");
  const expanded = button.getAttribute("aria-expanded") === "true";
  button.setAttribute("aria-expanded", String(!expanded));
  nav.classList.toggle("open", !expanded);
});

document.querySelectorAll(".main-nav a").forEach((link) => {
  link.addEventListener("click", () => {
    document.querySelector(".main-nav").classList.remove("open");
    document.querySelector(".menu-toggle").setAttribute("aria-expanded", "false");
  });
});
