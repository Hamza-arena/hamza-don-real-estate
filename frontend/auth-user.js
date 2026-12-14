(() => {
  const api = "/api/auth";
  const setInitials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join("").toUpperCase();

  window.HDRE_USER_SESSION = { authenticated: false };
  window.hdreApiRequest = async (path, options = {}) => {
    const method = String(options.method || "GET").toUpperCase();
    const headers = { ...(options.headers || {}) };
    if (method !== "GET" && method !== "HEAD") {
      const tokenResponse = await fetch("/api/auth/csrf", { credentials: "same-origin" });
      const tokenData = await tokenResponse.json().catch(() => ({}));
      if (!tokenResponse.ok || !tokenData.csrf_token) throw new Error("Could not prepare a secure request. Reload and try again.");
      headers["X-CSRFToken"] = tokenData.csrf_token;
      if (options.body && typeof options.body !== "string") {
        headers["Content-Type"] = "application/json";
        options = { ...options, body: JSON.stringify(options.body) };
      }
    }
    const response = await fetch(path, { credentials: "same-origin", ...options, method, headers });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(data.error || `Request failed (${response.status}).`);
      error.status = response.status;
      throw error;
    }
    return data;
  };

  fetch(`${api}/session`, { credentials: "same-origin" })
    .then(response => response.ok ? response.json() : null)
    .then(data => {
      window.HDRE_USER_SESSION = data || { authenticated: false };
      document.dispatchEvent(new CustomEvent("hdre:user-session", { detail: window.HDRE_USER_SESSION }));
      if (!data?.authenticated || data.account_type !== "user") return;
      document.querySelectorAll("[data-user-name], .portal-profile p b").forEach(node => node.textContent = data.name);
      document.querySelectorAll("[data-user-first-name]").forEach(node => node.textContent = data.name.trim().split(/\s+/)[0]);
      document.querySelectorAll("[data-user-initials], .portal-profile > span, .account-chip .profile-avatar:not(.agent-avatar)").forEach(node => node.textContent = setInitials(data.name));
    })
    .catch(() => document.dispatchEvent(new CustomEvent("hdre:user-session", { detail: { authenticated: false } })));

  document.querySelectorAll("[data-auth-logout]").forEach(link => link.addEventListener("click", async event => {
    event.preventDefault();
    try {
      await window.hdreApiRequest(`${api}/logout`, { method: "POST", body: {} });
    } finally {
      window.location.assign("login.html");
    }
  }));
})();
