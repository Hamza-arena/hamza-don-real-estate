const apiOrigin = window.HDRE_AGENT_API_ORIGIN
  || (location.port === "5500" ? "http://127.0.0.1:5000" : "");
const agentApi = `${apiOrigin}/api/agent`;
const form = document.querySelector("#agent-login-form");
const message = document.querySelector("#agent-login-message");

document.querySelector("#agent-toggle-password").addEventListener("click", (event) => {
  const password = document.querySelector("#agent-password");
  const show = password.type === "password";
  password.type = show ? "text" : "password";
  event.currentTarget.setAttribute("aria-label", show ? "Hide password" : "Show password");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = document.querySelector("#agent-email");
  const password = document.querySelector("#agent-password");
  message.className = "form-message";
  if (!email.validity.valid || !email.value.trim()) {
    message.textContent = "Enter a valid agent email address.";
    email.focus();
    return;
  }
  if (password.value.length < 10) {
    message.textContent = "Agent password must be at least 10 characters.";
    password.focus();
    return;
  }

  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  message.textContent = "Checking agent account…";
  try {
    const tokenResponse = await fetch(`${agentApi}/csrf`, { credentials: "include" });
    if (!tokenResponse.ok) throw new Error("Agent API is not available. Start the Flask server and open the portal at /portal/.");
    const { csrf_token: csrfToken } = await tokenResponse.json();
    const response = await fetch(`${agentApi}/login`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      body: JSON.stringify({ email: email.value.trim(), password: password.value })
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || `Sign-in failed (${response.status}).`);
    const next = new URLSearchParams(location.search).get("next");
    location.href = next && next.startsWith("/portal/") ? next : "agent-dashboard.html";
  } catch (error) {
    message.textContent = error.message || "Could not connect to the agent service.";
    message.className = "form-message error";
  } finally {
    button.disabled = false;
  }
});
