(function () {
  const form = document.getElementById("live-prediction-form");
  const result = document.getElementById("live-prediction-result");
  if (!form || !result) return;
  const api = (window.HDRE_CONFIG && window.HDRE_CONFIG.apiBaseUrl) || "http://127.0.0.1:8000";
  const numeric = ["area_sqft", "bedrooms", "bathrooms", "latitude", "longitude", "date_year", "date_month"];
  const params = new URLSearchParams(location.search);
  for (const [key, value] of params.entries()) {
    const field = form.elements.namedItem(key);
    if (field && value) field.value = value;
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form).entries());
    numeric.forEach((key) => { if (data[key] !== "") data[key] = Number(data[key]); });
    result.className = "prediction-result is-loading";
    result.textContent = "Calculating live estimate…";
    try {
      const response = await fetch(`${api}/predict`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Prediction request failed");
      result.className = "prediction-result is-success";
      result.innerHTML = `<span>Predicted historical asking price</span><strong>PKR ${Number(payload.predicted_asking_price_pkr).toLocaleString("en-PK", { maximumFractionDigits: 0 })}</strong><small>Model: ${payload.model_version}. This is an estimate, not a transaction guarantee.</small>`;
    } catch (error) {
      result.className = "prediction-result is-error";
      result.textContent = `Prediction unavailable: ${error.message}`;
    }
  });
})();
