const sidebar = document.querySelector("#sidebar");
const menuButton = document.querySelector(".sidebar-toggle");

menuButton?.addEventListener("click", () => {
  const open = sidebar.classList.toggle("open");
  menuButton.setAttribute("aria-expanded", String(open));
  menuButton.setAttribute("aria-label", open ? "Close menu" : "Open menu");
});

document.querySelectorAll(".side-link[href^='#']").forEach((link) => {
  link.addEventListener("click", () => {
    document.querySelectorAll(".side-link").forEach((item) => item.classList.remove("active"));
    link.classList.add("active");
    sidebar.classList.remove("open");
    menuButton?.setAttribute("aria-expanded", "false");
  });
});

document.querySelector(".notification-button")?.addEventListener("click", (event) => {
  const button = event.currentTarget;
  const isDemo = document.body.dataset.dashboard;
  button.setAttribute("aria-label", isDemo ? "Demo notifications: sample activity only" : "Notifications");
  button.title = "Sample notifications are for the dashboard preview only.";
});
