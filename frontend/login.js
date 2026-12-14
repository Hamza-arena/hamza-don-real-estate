const slides = [...document.querySelectorAll(".slide")];
const dots = [...document.querySelectorAll(".slide-dot")];
const formMessage = document.querySelector("#form-message");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
let activeSlide = 0;
let rotationTimer;

function showSlide(index) {
  activeSlide = (index + slides.length) % slides.length;
  slides.forEach((slide, slideIndex) => {
    const active = slideIndex === activeSlide;
    slide.classList.toggle("active", active);
    slide.setAttribute("aria-hidden", String(!active));
    dots[slideIndex].classList.toggle("active", active);
    dots[slideIndex].setAttribute("aria-selected", String(active));
  });
}

function restartRotation() {
  window.clearInterval(rotationTimer);
  if (!reduceMotion.matches) {
    rotationTimer = window.setInterval(() => showSlide(activeSlide + 1), 10_000);
  }
}

document.querySelector("#previous-slide").addEventListener("click", () => {
  showSlide(activeSlide - 1);
  restartRotation();
});
document.querySelector("#next-slide").addEventListener("click", () => {
  showSlide(activeSlide + 1);
  restartRotation();
});
dots.forEach((dot, index) => dot.addEventListener("click", () => {
  showSlide(index);
  restartRotation();
}));
reduceMotion.addEventListener?.("change", restartRotation);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) window.clearInterval(rotationTimer);
  else restartRotation();
});
restartRotation();

document.querySelector("#toggle-password").addEventListener("click", (event) => {
  const button = event.currentTarget;
  const password = document.querySelector("#password");
  const show = password.type === "password";
  password.type = show ? "text" : "password";
  button.setAttribute("aria-label", show ? "Hide password" : "Show password");
  button.setAttribute("aria-pressed", String(show));
});

document.querySelector("#forgot-button").addEventListener("click", () => {
  formMessage.textContent = "Password reset is managed by the project administrator. Use the email registered for your account.";
  formMessage.className = "form-message";
});

document.querySelector("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = document.querySelector("#email");
  const password = document.querySelector("#password");
  formMessage.className = "form-message";

  if (!email.validity.valid || !email.value.trim()) {
    formMessage.textContent = "Enter a valid email address to continue.";
    email.focus();
    return;
  }
  if (password.value.length < 8) {
    formMessage.textContent = "Password must be at least 8 characters.";
    password.focus();
    return;
  }

  const submit = event.currentTarget.querySelector("button[type=submit]");
  submit.disabled = true;
  submit.setAttribute("aria-busy", "true");
  formMessage.textContent = "Signing in securely...";
  try {
    const csrfResponse = await fetch("/api/auth/csrf", { credentials: "same-origin" });
    if (!csrfResponse.ok) throw new Error("Could not reach the sign-in service. Open this page through the Flask server at /portal/login.html.");
    const { csrf_token: csrfToken } = await csrfResponse.json();
    const response = await fetch("/api/auth/login", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      body: JSON.stringify({ email: email.value.trim(), password: password.value, remember: document.querySelector('[name="remember"]').checked })
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "Sign-in failed. Check your account details and try again.");
    formMessage.textContent = `Signed in as ${data.name}. Opening your ${data.account_type.replaceAll("_", " ")} workspace...`;
    formMessage.className = "form-message success";
    window.location.assign(data.redirect_url);
  } catch (error) {
    formMessage.textContent = error.message || "Could not connect to the sign-in service.";
    formMessage.className = "form-message";
  } finally {
    submit.disabled = false;
    submit.removeAttribute("aria-busy");
  }
});
