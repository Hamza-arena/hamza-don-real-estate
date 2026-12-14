const portalToast = document.querySelector("#portal-toast");
let portalToastTimer;

function notifyPortal(message) {
  if (!portalToast) return;
  portalToast.textContent = message;
  portalToast.classList.add("show");
  window.clearTimeout(portalToastTimer);
  portalToastTimer = window.setTimeout(() => portalToast.classList.remove("show"), 3200);
}

document.querySelectorAll("[data-toast]").forEach((button) => {
  button.addEventListener("click", () => notifyPortal(button.dataset.toast));
});

const portalSidebar = document.querySelector("#portal-sidebar");
const portalMenu = document.querySelector(".portal-menu");
portalMenu?.addEventListener("click", () => {
  const open = portalSidebar.classList.toggle("open");
  portalMenu.setAttribute("aria-expanded", String(open));
  portalMenu.setAttribute("aria-label", open ? "Close menu" : "Open menu");
});

// The feature pages intentionally work with local sample entries only.
const propertyGrid = document.querySelector("#property-results");
if (propertyGrid) {
  let cards = [...propertyGrid.querySelectorAll(".portal-property-card")];
  let catalogMode = false;
  const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
  const citySelect = document.querySelector("#filter-city");
  const typeSelect = document.querySelector("#filter-type");
  const budgetInput = document.querySelector("#max-budget");
  const budgetValue = document.querySelector("#budget-value");
  const noResults = document.querySelector("#no-results");
  const resultCount = document.querySelector("#result-count");
  const aiOnly = document.querySelector("#ai-only");
  const priority = document.querySelector("#recommendation-goal");
  const naturalInput = document.querySelector("#natural-search-form input");
  let minBedrooms = 0;
  let keyword = "";

  function emptyMessage(text) {
    const message = document.createElement("p");
    message.className = "user-data-empty";
    message.textContent = text;
    return message;
  }

  function formatCrore(value) {
    const cr = value / 10_000_000;
    return cr >= 1 ? `PKR ${Number.isInteger(cr) ? cr : cr.toFixed(1)} Cr` : `PKR ${(value / 100_000).toFixed(0)} L`;
  }

  function filterCards() {
    let visibleCount = 0;
    const city = citySelect.value.toLocaleLowerCase();
    const type = typeSelect.value.toLocaleLowerCase();
    const maxBudget = Number(budgetInput.value);
    const terms = keyword.split(/\s+/).filter(Boolean);

    for (const card of cards) {
      const searchable = `${card.dataset.search} ${card.textContent}`.toLocaleLowerCase();
      const matches = (!city || card.dataset.city.toLocaleLowerCase() === city)
        && (!type || card.dataset.type === type)
        && Number(card.dataset.price) <= maxBudget
        && Number(card.dataset.beds) >= minBedrooms
        && (!aiOnly.checked || Number(card.dataset.match) >= 80)
        && terms.every((term) => searchable.includes(term));
      card.hidden = !matches;
      if (matches) visibleCount += 1;
    }

    resultCount.textContent = `${visibleCount} ${catalogMode ? "real" : "sample"} ${visibleCount === 1 ? "property" : "properties"} found`;
    noResults.hidden = visibleCount !== 0;
    budgetValue.textContent = formatCrore(maxBudget);
  }

  async function fetchRealCatalog() {
    const params = new URLSearchParams({ limit: "100", city: citySelect.value, property_type: typeSelect.value, max_price_pkr: budgetInput.value, min_bedrooms: String(minBedrooms) });
    if (keyword) params.set("query", keyword);
    resultCount.textContent = "Loading real listings…";
    try {
      const response = await fetch(`/api/public/properties/search?${params}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Real listing search is unavailable.");
      propertyGrid.replaceChildren();
      for (const item of payload.items) {
        const card = document.createElement("article");
        card.className = "portal-property-card";
        card.dataset.city = item.city; card.dataset.type = item.property_type; card.dataset.price = item.asking_price_pkr; card.dataset.beds = item.bedrooms || 0; card.dataset.match = "100"; card.dataset.search = `${item.property_type} ${item.location} ${item.city}`.toLowerCase();
        const photo = document.createElement("div"); photo.className = "portal-property-photo catalog-photo"; photo.innerHTML = "<span class=photo-sale>REAL CATALOG</span>";
        const copy = document.createElement("div"); copy.className = "property-card-copy";
        const predictionUrl = `property-insights.html?city=${encodeURIComponent(item.city)}&location=${encodeURIComponent(item.location)}&property_type=${encodeURIComponent(item.property_type)}&area_sqft=${encodeURIComponent(item.area_sqft || "")}&bedrooms=${encodeURIComponent(item.bedrooms || "")}&bathrooms=${encodeURIComponent(item.bathrooms || "")}&latitude=${encodeURIComponent(item.latitude)}&longitude=${encodeURIComponent(item.longitude)}`;
        copy.innerHTML = `<div class="property-name-row"><span><h2>${escapeHtml(item.property_type.replace(/\b\w/g, c => c.toUpperCase()))}</h2><small>⌖ ${escapeHtml(item.location)}, ${escapeHtml(item.city)}</small></span><b class="fair-chip">Verified source</b></div><div class="property-features"><span>▱ ${item.area_sqft ? Number(item.area_sqft).toLocaleString() : "—"} sqft</span><span>♙ ${item.bedrooms ?? "—"} Bed</span><span>▢ ${item.bathrooms ?? "—"} Bath</span></div><div class="property-price-row"><span><small>Historical asking price</small><strong>PKR ${Number(item.asking_price_pkr).toLocaleString("en-PK")}</strong></span><a href="${predictionUrl}">Predict →</a></div>`;
        card.append(photo, copy); propertyGrid.append(card);
      }
      cards = [...propertyGrid.querySelectorAll(".portal-property-card")];
      resultCount.textContent = `${payload.total.toLocaleString()} real listings found`;
      noResults.hidden = payload.items.length !== 0;
      document.querySelector(".results-toolbar small").textContent = "Verified real listing catalog · Pakistan";
    } catch (error) {
      resultCount.textContent = "Real listing search unavailable";
      noResults.hidden = false;
      noResults.querySelector("b").textContent = error.message;
    }
  }

  citySelect.addEventListener("change", () => catalogMode ? fetchRealCatalog() : filterCards());
  typeSelect.addEventListener("change", () => catalogMode ? fetchRealCatalog() : filterCards());
  budgetInput.addEventListener("input", () => catalogMode ? fetchRealCatalog() : filterCards());
  aiOnly?.addEventListener("change", filterCards);
  document.querySelectorAll(".filter-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      minBedrooms = Number(chip.dataset.bedrooms);
      document.querySelectorAll(".filter-chip").forEach((item) => item.classList.toggle("active", item === chip));
      catalogMode ? fetchRealCatalog() : filterCards();
    });
  });

  document.querySelector("#reset-filters").addEventListener("click", () => {
    citySelect.value = "";
    typeSelect.value = "";
    budgetInput.value = budgetInput.max;
    aiOnly.checked = false;
    if (priority) priority.value = "balanced";
    minBedrooms = 0;
    keyword = "";
    naturalInput.value = "";
    document.querySelectorAll(".filter-chip").forEach((chip) => chip.classList.toggle("active", chip.dataset.bedrooms === "0"));
    catalogMode ? fetchRealCatalog() : filterCards();
  });

  document.querySelector("#sort-results").addEventListener("change", (event) => {
    const sort = event.currentTarget.value;
    const sorted = [...cards].sort((a, b) => {
      if (sort === "price-low") return Number(a.dataset.price) - Number(b.dataset.price);
      if (sort === "price-high") return Number(b.dataset.price) - Number(a.dataset.price);
      return Number(b.dataset.match) - Number(a.dataset.match);
    });
    sorted.forEach((card) => propertyGrid.append(card));
  });

  function applyNaturalQuery(value) {
    const query = value.trim().toLocaleLowerCase();
    if (!query) {
      keyword = "";
      catalogMode ? fetchRealCatalog() : filterCards();
      return;
    }
    if (query.includes("near school")) {
      notifyPortal("School distance needs verified amenity data; this demo catalogue has no live map data.");
    }
    const cityNames = [...citySelect.options].map((option) => option.value).filter(Boolean);
    const detectedCity = cityNames.find((city) => query.includes(city.toLocaleLowerCase()));
    if (detectedCity) citySelect.value = detectedCity;

    const types = ["commercial", "apartment", "plot", "house"];
    const detectedType = types.find((type) => query.includes(type));
    if (detectedType) typeSelect.value = detectedType;

    const beds = query.match(/\b([3-5])\s*(?:bed|bedroom)/);
    if (beds) {
      minBedrooms = Number(beds[1]);
      document.querySelectorAll(".filter-chip").forEach((chip) => chip.classList.toggle("active", Number(chip.dataset.bedrooms) === minBedrooms));
    }
    const budget = query.match(/(?:under|below|up to)\s*(\d+(?:\.\d+)?)\s*(?:cr|crore)/);
    if (budget) budgetInput.value = String(Math.min(Number(budgetInput.max), Math.max(Number(budgetInput.min), Number(budget[1]) * 10_000_000)));
    aiOnly.checked = query.includes("low risk") || query.includes("ai picks");
    if (priority) {
      priority.value = query.includes("low risk") ? "low_risk" : query.includes("high return") ? "high_return" : "balanced";
    }

    const stopWords = new Set(["in", "under", "below", "up", "to", "the", "with", "for", "and", "bed", "beds", "bedroom", "bedrooms", "house", "home", "cr", "crore", "good", "yield", "rental", "low", "risk", "ai", "pick", "picks", "near", "school", "schools"]);
    keyword = query.replace(/\b\d+(?:\.\d+)?\s*(?:cr|crore)\b/g, " ").split(/[^a-z0-9-]+/).filter((term) => term && !stopWords.has(term) && !/^\d+$/.test(term)).join(" ");
    catalogMode ? fetchRealCatalog() : filterCards();
    document.querySelector("#results").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  document.querySelector("#natural-search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    applyNaturalQuery(event.currentTarget.querySelector("input").value);
  });
  document.querySelectorAll(".query-chips button").forEach((chip) => {
    chip.addEventListener("click", () => {
      const value = chip.dataset.query;
      if (value === "near schools") {
        notifyPortal("School distance needs verified amenity data; this demo catalogue has no live map data.");
        return;
      }
      document.querySelector("#natural-search-form input").value = value;
      applyNaturalQuery(value);
    });
  });

  document.querySelector("#save-search")?.addEventListener("click", async () => {
    if (!window.hdreApiRequest) {
      notifyPortal("Search saving is unavailable. Reload the page and try again.");
      return;
    }
    if (window.HDRE_USER_SESSION?.account_type !== "user" || !window.HDRE_USER_SESSION.authenticated) {
      notifyPortal("Sign in with a client account to save searches.");
      return;
    }
    const rawQuery = naturalInput.value.trim();
    if (/near\s+schools?/i.test(rawQuery)) {
      notifyPortal("This preview has no verified school-distance data, so that filter was not saved.");
      return;
    }
    const city = citySelect.value || null;
    const propertyType = typeSelect.value || null;
    const maxPrice = Number(budgetInput.value);
    const beds = minBedrooms || null;
    const labelParts = [beds ? `${beds}+ bed` : "Any bedrooms", propertyType || "any type", city || "any city", `up to ${formatCrore(maxPrice)}`];
    const label = rawQuery || labelParts.join(" · ");
    const button = document.querySelector("#save-search");
    button.disabled = true;
    try {
      const result = await window.hdreApiRequest("/api/user/saved-searches", {
        method: "POST",
        body: {
          label,
          query: keyword,
          city,
          property_type: propertyType,
          max_price_pkr: maxPrice,
          min_bedrooms: beds,
          goal: priority?.value || "balanced",
        },
      });
      notifyPortal(result.duplicate ? "This search is already saved in your account." : "Search saved to your account.");
    } catch (error) {
      notifyPortal(error.status === 401 ? "Sign in with a client account to save searches." : error.message);
    } finally {
      button.disabled = false;
    }
  });

  document.querySelector("#run-live-search")?.addEventListener("click", async event => {
    const button = event.currentTarget;
    const root = document.querySelector("#live-recommendation-results");
    if (window.HDRE_USER_SESSION?.account_type !== "user" || !window.HDRE_USER_SESSION.authenticated) {
      notifyPortal("Sign in with a client account to request live recommendations.");
      return;
    }
    if (/near\s+schools?/i.test(naturalInput.value)) {
      notifyPortal("Live search cannot filter by school distance because verified amenity data is not configured.");
      return;
    }
    button.disabled = true;
    button.textContent = "Checking live sources…";
    root.hidden = false;
    root.replaceChildren(emptyMessage("Checking the configured listing source and model bundles…"));
    try {
      const response = await window.hdreApiRequest("/api/user/recommendations", {
        method: "POST",
        body: {
          query: keyword,
          city: citySelect.value || null,
          property_type: typeSelect.value || null,
          max_price_pkr: Number(budgetInput.value),
          min_bedrooms: minBedrooms || null,
          goal: priority?.value || "balanced",
          limit: 5,
        },
      });
      const result = response.result;
      root.replaceChildren();
      const heading = document.createElement("h2");
      heading.textContent = `${result.recommendations.length} live recommendation${result.recommendations.length === 1 ? "" : "s"} · ${result.evaluated_count} evaluated · ${result.skipped_count} skipped`;
      root.append(heading);
      if (!result.recommendations.length) root.append(emptyMessage(result.answer));
      for (const item of result.recommendations) {
        const card = document.createElement("article");
        card.className = "live-recommendation-card";
        const title = document.createElement("h3");
        title.textContent = `${item.property_type} in ${item.locality}`;
        const location = document.createElement("small");
        location.textContent = `${item.city} · ${item.property_id}`;
        const metrics = document.createElement("div");
        metrics.className = "live-recommendation-metrics";
        const facts = [
          ["Asking price", `PKR ${Number(item.asking_price_pkr).toLocaleString("en-PK")}`],
          ["Estimated value", `PKR ${Number(item.predicted_valuation_pkr).toLocaleString("en-PK")}`],
          ["Estimated 3-year ROI", `${item.predicted_roi_3yr_pct}%`],
          ["Predicted risk", item.predicted_risk_level],
        ];
        for (const [label, value] of facts) {
          const cell = document.createElement("span");
          const name = document.createElement("small"); name.textContent = label;
          const metric = document.createElement("b"); metric.textContent = value;
          cell.append(name, metric); metrics.append(cell);
        }
        const reasons = document.createElement("p");
        reasons.textContent = item.reasons.join(" ");
        card.append(title, location, metrics, reasons);
        root.append(card);
      }
      const disclaimer = document.createElement("p");
      disclaimer.className = "live-recommendation-disclaimer";
      disclaimer.textContent = result.disclaimer;
      root.append(disclaimer);
    } catch (error) {
      root.replaceChildren(emptyMessage(error.status === 401
        ? "Sign in with a client account to request live recommendations."
        : error.message));
    } finally {
      button.disabled = false;
      button.textContent = "Get live matches";
    }
  });

  document.querySelectorAll(".photo-heart").forEach((heart) => {
    heart.addEventListener("click", async (event) => {
      event.preventDefault();
      const publicId = heart.closest(".portal-property-card")?.dataset.publicId;
      if (!publicId) {
        notifyPortal("This is a sample card, so it cannot be saved to your account.");
        return;
      }
      heart.disabled = true;
      try {
        const response = await window.hdreApiRequest("/api/user/saved-properties", {
          method: "POST",
          body: { public_id: publicId },
        });
        heart.classList.add("saved");
        heart.textContent = "\u2665";
        heart.setAttribute("aria-label", "Saved listing");
        notifyPortal(response.duplicate ? "This listing is already saved in your account." : "Listing saved to your account.");
      } catch (error) {
        notifyPortal(error.status === 401 ? "Sign in with a client account to save listings." : error.message);
      } finally {
        heart.disabled = false;
      }
    });
  });

  document.querySelectorAll(".portal-search-global input").forEach((input) => {
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        document.querySelector("#natural-search-form input").value = input.value;
        applyNaturalQuery(input.value);
      }
    });
  });

  const savedFilters = new URLSearchParams(location.search);
  if (savedFilters.has("city")) citySelect.value = savedFilters.get("city");
  if (savedFilters.has("type")) typeSelect.value = savedFilters.get("type");
  if (savedFilters.has("max_price_pkr")) {
    const value = Number(savedFilters.get("max_price_pkr"));
    if (Number.isFinite(value)) budgetInput.value = String(Math.min(Number(budgetInput.max), Math.max(Number(budgetInput.min), value)));
  }
  if (savedFilters.has("min_bedrooms")) minBedrooms = Number(savedFilters.get("min_bedrooms")) || 0;
  if (priority && ["balanced", "low_risk", "high_return"].includes(savedFilters.get("goal"))) priority.value = savedFilters.get("goal");
  if (savedFilters.has("query")) {
    keyword = savedFilters.get("query").trim().toLocaleLowerCase();
    naturalInput.value = savedFilters.get("query");
  }
  document.querySelectorAll(".filter-chip").forEach(chip => chip.classList.toggle("active", Number(chip.dataset.bedrooms) === minBedrooms));
  filterCards();
  catalogMode = true;
  fetchRealCatalog();
}

const offerRows = document.querySelector("#offer-rows");
if (offerRows) {
  document.querySelectorAll("[data-offer-filter]").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("[data-offer-filter]").forEach((item) => item.classList.toggle("active", item === tab));
      const filter = tab.dataset.offerFilter;
      offerRows.querySelectorAll("tr").forEach((row) => {
        row.hidden = filter === "waiting" ? row.dataset.offerStatus !== "waiting" : false;
      });
    });
  });
}

document.querySelectorAll(".calendar-grid button").forEach((day) => {
  day.addEventListener("click", () => {
    document.querySelectorAll(".calendar-grid button").forEach((item) => item.classList.remove("selected-day"));
    day.classList.add("selected-day");
    const date = Number(day.textContent.trim());
    notifyPortal(`December ${date}, 2026 selected. Appointment data is sample only.`);
  });
});
