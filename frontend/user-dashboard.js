(() => {
  const money = value => `PKR ${Number(value || 0).toLocaleString("en-PK")}`;
  const safeImage = value => {
    if (typeof value !== "string" || !value.trim()) return "assets/family-bahria.webp";
    try {
      const url = new URL(value, location.href);
      if (url.origin === location.origin && (url.pathname.startsWith("/portal/assets/") || url.pathname.startsWith("/assets/"))) return url.href;
    } catch (_) {}
    return "assets/family-bahria.webp";
  };

  function emptyMessage(text) {
    const note = document.createElement("p");
    note.className = "user-data-empty";
    note.textContent = text;
    return note;
  }

  function savedSearchHref(search) {
    const params = new URLSearchParams();
    if (search.query) params.set("query", search.query);
    if (search.city) params.set("city", search.city);
    if (search.property_type) params.set("type", search.property_type);
    if (search.max_price_pkr) params.set("max_price_pkr", String(search.max_price_pkr));
    if (search.min_bedrooms) params.set("min_bedrooms", String(search.min_bedrooms));
    if (search.goal) params.set("goal", search.goal);
    return `user-search.html?${params.toString()}`;
  }

  function renderSavedProperties(items) {
    const root = document.querySelector("#user-saved-properties");
    if (!root) return;
    root.replaceChildren();
    if (!items.length) {
      root.append(emptyMessage("No properties saved yet. Save an available listing to see it here."));
      return;
    }
    for (const item of items) {
      const wrapper = document.createElement("div");
      wrapper.className = "user-saved-property";
      const link = document.createElement("a");
      link.className = "saved-row";
      link.href = `/properties/${encodeURIComponent(item.id)}`;
      const image = document.createElement("img");
      image.src = safeImage(item.image_url);
      image.alt = "Property listing photo";
      const description = document.createElement("span");
      const title = document.createElement("strong");
      title.textContent = item.title;
      const detail = document.createElement("small");
      detail.textContent = `${item.locality}, ${item.city} · ${item.bedrooms} beds`;
      description.append(title, detail);
      const price = document.createElement("b");
      price.textContent = money(item.asking_price_pkr);
      const icon = document.createElement("i");
      icon.textContent = "♡";
      link.append(image, description, price, icon);
      const remove = document.createElement("button");
      remove.className = "user-remove-button";
      remove.type = "button";
      remove.textContent = "Remove";
      remove.setAttribute("aria-label", `Remove ${item.title} from saved properties`);
      remove.addEventListener("click", async () => {
        remove.disabled = true;
        try {
          await window.hdreApiRequest(`/api/user/saved-properties/${encodeURIComponent(item.public_id)}`, { method: "DELETE" });
          await loadDashboard();
        } catch (error) {
          remove.disabled = false;
          remove.title = error.message;
        }
      });
      wrapper.append(link, remove);
      root.append(wrapper);
    }
  }

  function renderSavedSearches(items) {
    const root = document.querySelector("#user-saved-searches");
    if (!root) return;
    root.replaceChildren();
    if (!items.length) {
      root.append(emptyMessage("No saved searches yet. Use Search to save your filters."));
      return;
    }
    for (const item of items) {
      const wrapper = document.createElement("div");
      wrapper.className = "user-saved-search";
      const link = document.createElement("a");
      link.className = "search-row";
      link.href = savedSearchHref(item);
      const icon = document.createElement("span");
      icon.className = "search-row-icon";
      icon.textContent = "⌕";
      const labels = document.createElement("span");
      const title = document.createElement("strong");
      title.textContent = item.label;
      const detail = document.createElement("small");
      const criteria = [item.city, item.property_type, item.min_bedrooms ? `${item.min_bedrooms}+ beds` : null, item.max_price_pkr ? `up to ${money(item.max_price_pkr)}` : null].filter(Boolean);
      detail.textContent = criteria.join(" · ") || "Any location or property type";
      labels.append(title, detail);
      const arrow = document.createElement("b");
      arrow.textContent = "→";
      link.append(icon, labels, arrow);
      const remove = document.createElement("button");
      remove.className = "user-remove-button";
      remove.type = "button";
      remove.textContent = "Remove";
      remove.setAttribute("aria-label", `Remove saved search ${item.label}`);
      remove.addEventListener("click", async () => {
        remove.disabled = true;
        try {
          await window.hdreApiRequest(`/api/user/saved-searches/${item.id}`, { method: "DELETE" });
          await loadDashboard();
        } catch (error) {
          remove.disabled = false;
          remove.title = error.message;
        }
      });
      wrapper.append(link, remove);
      root.append(wrapper);
    }
  }

  async function loadDashboard() {
    const dashboard = await window.hdreApiRequest("/api/user/dashboard");
    for (const [key, value] of Object.entries(dashboard.counts)) {
      const target = document.querySelector(`[data-user-count="${key}"]`);
      if (target) target.textContent = String(value);
    }
    const notes = {
      saved_properties: "Saved in your account",
      saved_searches: "Saved filters in your account",
      profile_match: "Requires verified preferences and live data",
      recently_viewed: "View history is not recorded yet",
    };
    for (const [key, value] of Object.entries(notes)) {
      const target = document.querySelector(`[data-user-count-note="${key}"]`);
      if (target) target.textContent = value;
    }
    const profileMatch = document.querySelector('[data-user-count="profile_match"]');
    if (profileMatch) profileMatch.textContent = "—";
    const shortlist = document.querySelector("#user-shortlist-preview");
    if (shortlist) shortlist.replaceChildren(emptyMessage("No live recommendations are configured. Verified listings and approved real-data model bundles are required."));
    renderSavedProperties(dashboard.saved_properties || []);
    renderSavedSearches(dashboard.saved_searches || []);
  }

  document.addEventListener("hdre:user-session", event => {
    const userSession = event.detail;
    if (!userSession?.authenticated || userSession.account_type !== "user" || !window.hdreApiRequest) return;
    loadDashboard().catch(error => {
      const note = emptyMessage(error.status === 401 ? "Sign in with a client account to load your saved items." : "Your account data could not be loaded. Reload and try again.");
      document.querySelector("#user-saved-properties")?.replaceChildren(note.cloneNode(true));
      document.querySelector("#user-saved-searches")?.replaceChildren(note);
    });
  });
})();
