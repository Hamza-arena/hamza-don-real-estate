(() => {
  const page = document.body.dataset.agentPage;
  const apiOrigin = window.HDRE_AGENT_API_ORIGIN || (location.port === "5500" ? "http://127.0.0.1:5000" : "");
  const api = `${apiOrigin}/api/agent`;
  let csrfToken = "";
  const $ = (selector, root = document) => root.querySelector(selector);
  const esc = (value = "") => String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const money = n => `PKR ${Number(n || 0).toLocaleString("en-PK")}`;
  async function request(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (options.body) headers["Content-Type"] = "application/json";
    if (options.method && options.method !== "GET") {
      if (!csrfToken) csrfToken = (await fetch(`${api}/csrf`, { credentials: "include" }).then(r => r.json())).csrf_token;
      headers["X-CSRFToken"] = csrfToken;
    }
    const response = await fetch(`${api}${path}`, { credentials: "include", ...options, headers });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) { const error = new Error(data.error || `Request failed (${response.status})`); error.status = response.status; throw error; }
    return data;
  }
  function notify(text) { const toast = $("#agent-toast"); if (!toast) return; toast.textContent = text; toast.classList.add("show"); setTimeout(() => toast.classList.remove("show"), 2800); }
  function setMessage(id, text, error = false) { const el = $(`#${id}`); if (el) { el.textContent = text; el.classList.toggle("error", error); } }
  function guardLogin(error) { if (error.status === 401) location.href = `agent-login.html?next=${encodeURIComponent(location.pathname + location.hash)}`; }
  async function boot() {
    try {
      const { agent } = await request("/session");
      document.querySelectorAll(".agent-name-slot").forEach(el => el.textContent = agent.name);
      document.querySelectorAll(".agent-agency-slot").forEach(el => el.textContent = agent.agency);
      const sidebar = $("#agent-sidebar-name"); if (sidebar) sidebar.textContent = agent.name;
      if (page === "dashboard") await loadDashboard();
      if (["listings", "leads", "viewings", "deals", "ai"].includes(page)) await loadPage(page);
    } catch (error) { guardLogin(error); if (error.status !== 401) notify(error.message); }
  }
  async function loadOptions() {
    const [options, listings] = await Promise.all([request("/options"), request("/listings")]);
    document.querySelectorAll(".agent-property-options").forEach(select => {
      select.replaceChildren(new Option("Choose a property", ""));
      listings.items.forEach(item => select.add(new Option(`${item.title} · ${item.locality}, ${item.city}`, item.property_id)));
    });
    const city = $("#listing-city"), hood = $("#listing-neighborhood"), type = $("#listing-type");
    if (city && hood && type) {
      city.replaceChildren(new Option("Choose city", ""));
      type.replaceChildren(new Option("Choose property type", ""));
      options.cities.forEach(row => city.add(new Option(row.name, row.id)));
      options.property_types.forEach(row => type.add(new Option(row.name, row.id)));
      const update = () => { hood.replaceChildren(new Option("Choose locality", "")); options.neighborhoods.filter(row => String(row.city_id) === city.value).forEach(row => hood.add(new Option(row.name, row.id))); };
      city.addEventListener("change", update); update();
    }
  }
  async function loadPage(name) {
    if (name === "listings") { await loadOptions(); await renderListings(); bindListingForm(); }
    if (name === "leads") { await loadOptions(); await renderInquiries(); bindInquiryForm(); }
    if (name === "viewings") { await loadOptions(); await renderViewings(); bindViewingForm(); }
    if (name === "deals") { await loadOptions(); await renderOffers(); bindOfferForm(); }
    if (name === "ai") { await loadOptions(); bindAnalysis(); }
  }
  function bindForm(formId, endpoint, messageId, beforeSend = x => x, after = () => {}) {
    const form = $(`#${formId}`); if (!form) return;
    form.addEventListener("submit", async event => {
      event.preventDefault(); const button = form.querySelector("button[type=submit],button:not([type])");
      if (button) button.disabled = true; setMessage(messageId, "Saving...");
      try { const data = beforeSend(Object.fromEntries(new FormData(form).entries())); const result = await request(endpoint, { method: "POST", body: JSON.stringify(data) }); form.reset(); setMessage(messageId, "Saved to database."); notify("Entry saved successfully."); await after(result); }
      catch (error) { setMessage(messageId, error.message, true); guardLogin(error); }
      finally { if (button) button.disabled = false; }
    });
  }
  function bindListingForm() {
    bindForm("listing-form", "/listings", "listing-message", data => {
      const features = {}; document.querySelectorAll("[data-feature]").forEach(el => features[el.name] = el.value);
      return { ...data, city_id: Number(data.city_id), neighborhood_id: Number(data.neighborhood_id), property_type_id: Number(data.property_type_id), area_sqft: Number(data.area_sqft), bedrooms: Number(data.bedrooms), bathrooms: Number(data.bathrooms), asking_price_pkr: Number(data.asking_price_pkr), model_features: features };
    }, async () => { await loadOptions(); await renderListings(); });
  }
  async function renderListings() {
    const root = $("#listing-table-body"); if (!root) return;
    const { items } = await request("/listings");
    root.innerHTML = items.length ? items.map(x => `<article class="agent-record"><div>${x.image_url ? `<img class="agent-record-thumb" src="${esc(x.image_url.startsWith("/") ? x.image_url : x.image_url.startsWith("assets/") ? x.image_url : `assets/${x.image_url.split("/").pop()}`)}" alt="">` : ""}<strong>${esc(x.title)}</strong><small>${esc(x.locality)}, ${esc(x.city)} · ${esc(x.property_type)} · ${x.area_sqft} sqft</small></div><div class="agent-record-controls"><select data-listing-status="${x.listing_id}" aria-label="Listing status">${["available","under_offer","sold","archived"].map(v => `<option ${v===x.status?"selected":""} value="${v}">${v.replaceAll("_"," ")}</option>`).join("")}</select><strong>${money(x.asking_price_pkr)}</strong></div></article>`).join("") : `<div class="agent-empty">No listings yet. Add your first property using the form.</div>`;
    root.querySelectorAll("[data-listing-status]").forEach(el => el.addEventListener("change", () => patch(`/listings/${el.dataset.listingStatus}`, { status: el.value }, renderListings)));
  }
  async function renderInquiries() {
    const root = $("#lead-records"); const { items } = await request("/inquiries");
    root.innerHTML = items.length ? items.map(x => `<article class="agent-record"><div><strong>${esc(x.subject)}</strong><small>${esc(x.property)} · ${esc(x.client)}</small></div><div class="agent-record-controls"><select data-inquiry-status="${x.id}" aria-label="Inquiry status">${["open","contacted","viewing","closed"].map(s => `<option ${s===x.status?"selected":""} value="${s}">${s}</option>`).join("")}</select></div></article>`).join("") : `<div class="agent-empty">No inquiries recorded for your listings.</div>`;
    root.querySelectorAll("[data-inquiry-status]").forEach(el => el.addEventListener("change", () => patch(`/inquiries/${el.dataset.inquiryStatus}`, { status: el.value }, renderInquiries)));
  }
  function bindInquiryForm() { bindForm("inquiry-form", "/inquiries", "inquiry-message", d => ({ ...d, property_id: Number(d.property_id), client_id: d.client_id ? Number(d.client_id) : null }), renderInquiries); }
  async function renderViewings() {
    const root = $("#viewing-records"), { items } = await request("/viewings");
    root.innerHTML = items.length ? items.map(x => `<article class="agent-record"><div><strong>${esc(x.property)}</strong><small>${new Date(x.scheduled_at).toLocaleString()} · ${esc(x.location)} · ${esc(x.client)}</small></div><div class="agent-record-controls"><select data-viewing-status="${x.id}" aria-label="Viewing status">${["requested","confirmed","completed","cancelled"].map(s => `<option ${s===x.status?"selected":""} value="${s}">${s}</option>`).join("")}</select></div></article>`).join("") : `<div class="agent-empty">No viewings scheduled yet.</div>`;
    root.querySelectorAll("[data-viewing-status]").forEach(el => el.addEventListener("change", () => patch(`/viewings/${el.dataset.viewingStatus}`, { status: el.value }, renderViewings)));
  }
  function bindViewingForm() { bindForm("viewing-form", "/viewings", "viewing-message", d => ({ ...d, property_id: Number(d.property_id), scheduled_at: new Date(d.scheduled_at).toISOString(), client_id: d.client_id ? Number(d.client_id) : null }), renderViewings); }
  async function renderOffers() {
    const root = $("#offer-records"), { items } = await request("/offers");
    root.innerHTML = items.length ? items.map(x => `<article class="agent-record"><div><strong>${esc(x.property)}</strong><small>${esc(x.location)} · ${esc(x.client)} · asking ${money(x.asking_price_pkr)}</small><b>${money(x.amount_pkr)}</b></div><div class="agent-record-controls"><select data-offer-status="${x.id}" aria-label="Offer status">${["draft","pending","countered","accepted","declined","withdrawn"].map(s => `<option ${s===x.status?"selected":""} value="${s}">${s}</option>`).join("")}</select></div></article>`).join("") : `<div class="agent-empty">No offers in your deal pipeline.</div>`;
    root.querySelectorAll("[data-offer-status]").forEach(el => el.addEventListener("change", () => patch(`/offers/${el.dataset.offerStatus}`, { status: el.value }, renderOffers)));
  }
  function bindOfferForm() { bindForm("offer-form", "/offers", "offer-message", d => ({ ...d, property_id: Number(d.property_id), amount_pkr: Number(d.amount_pkr), client_id: d.client_id ? Number(d.client_id) : null }), renderOffers); }
  async function patch(path, data, refresh) { try { await request(path, { method: "PATCH", body: JSON.stringify(data) }); notify("Status updated."); await refresh(); } catch (error) { notify(error.message); guardLogin(error); } }
  function bindAnalysis() {
    const form = $("#analysis-form"); form.addEventListener("submit", async event => {
      event.preventDefault(); const button = $("#run-analysis"); const result = $("#analysis-result"); button.disabled = true; result.textContent = "Running valuation, risk and profit pipeline...";
      try { const data = await request(`/analyze/${Number(new FormData(form).get("property_id"))}`, { method: "POST", body: JSON.stringify({}) }); const r = data.result; result.className = "analysis-result"; result.innerHTML = `<strong>Combined recommendation: ? ${esc(r.property_type)} in ${esc(r.locality)}</strong><p>${esc(r.reasons.join(" "))}</p><div class="analysis-numbers"><span><small>Estimated valuation</small><b>${money(r.predicted_valuation_pkr)}</b></span><span><small>Risk level</small><b>${esc(r.predicted_risk_level)}</b></span><span><small>Projected 3-year ROI</small><b>${esc(r.predicted_roi_3yr_pct)}%</b></span></div><p>${esc(data.disclaimer)}</p><small>Saved to valuation, risk, profit and model-run history. Provenance: ${esc(data.provenance)}.</small>`; }
      catch (error) { result.className = "analysis-result error"; result.textContent = error.message; guardLogin(error); }
      finally { button.disabled = false; }
    });
  }
  async function loadDashboard() {
    const data = await request("/overview");
    for (const [key, value] of Object.entries(data.counts)) { const target = $(`[data-count-value="${key}"]`); if (target) target.textContent = value; document.querySelectorAll(`[data-agent-count="${key}"]`).forEach(el => el.textContent = value); }
    const status = $("#agent-workspace-status"); if (status) status.textContent = "Connected · database live";
    const agency = $("#agent-agency"); if (agency) agency.textContent = "Agent account active";
    const listings = $("#agent-listings-preview"); if (listings) listings.innerHTML = data.listings.length ? data.listings.map(x => `<div class="inventory-row"><img src="${esc(x.image_url || "assets/villa-dha.webp")}" alt=""><span><strong>${esc(x.title)}</strong><small>${esc(x.locality)}, ${esc(x.city)}</small></span><b class="listing-status published">${esc(x.status)}</b><strong class="inventory-price">${money(x.asking_price_pkr)}</strong></div>`).join("") : `<div class="agent-empty">No saved listings yet. <a href="agent-listings.html">Add a listing</a>.</div>`;
    const inquiries = $("#agent-inquiries-preview"); if (inquiries) inquiries.innerHTML = data.inquiries.length ? data.inquiries.map(x => `<div class="lead-row"><span class="lead-avatar">${esc(x.status.slice(0,2).toUpperCase())}</span><span><strong>${esc(x.subject)}</strong><small>${esc(x.property)} · ${esc(x.client)}</small></span><b class="lead-priority">${esc(x.status)}</b></div>`).join("") : `<div class="agent-empty">No inquiries yet.</div>`;
    const viewings = $("#agent-viewings-preview"); if (viewings) viewings.innerHTML = data.viewings.length ? data.viewings.map(x => `<div class="viewing-row"><span class="calendar-icon"><b>${new Date(x.scheduled_at).getDate()}</b><small>${new Date(x.scheduled_at).toLocaleString(undefined,{month:"short"})}</small></span><span><strong>${esc(x.property)}</strong><small>${new Date(x.scheduled_at).toLocaleString()} · ${esc(x.location)}</small></span><b class="viewing-pending">${esc(x.status)}</b></div>`).join("") : `<div class="agent-empty">No upcoming viewings.</div>`;
  }
  document.querySelectorAll("[data-agent-logout]").forEach(link => link.addEventListener("click", async event => { event.preventDefault(); try { await request("/logout", { method: "POST", body: "{}" }); } catch (_) {} location.href = "agent-login.html"; }));
  if (page) boot();
})();
