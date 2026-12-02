/* =========================================================
   script.js
   Handles: theme (light/dark) persistence, delete confirmation,
   auto-dismissing flash alerts, and income/expense category lists.
   ========================================================= */

// ---------- THEME TOGGLE ----------
function initTheme() {
  const savedTheme = localStorage.getItem("expense_tracker_theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  updateThemeIcon(savedTheme);
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") || "light";
  const next = current === "light" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("expense_tracker_theme", next);
  updateThemeIcon(next);
}

function updateThemeIcon(theme) {
  const icon = document.getElementById("theme-icon");
  if (!icon) return;
  icon.className = theme === "light" ? "bi bi-moon-stars-fill" : "bi bi-sun-fill";
}

// ---------- DELETE CONFIRMATION ----------
function confirmDelete(formId, itemLabel) {
  if (confirm(`Are you sure you want to delete this ${itemLabel || "item"}? This cannot be undone.`)) {
    document.getElementById(formId).submit();
  }
}

// ---------- AUTO-DISMISS FLASH ALERTS ----------
function autoDismissAlerts() {
  const alerts = document.querySelectorAll(".alert-auto-dismiss");
  alerts.forEach((alert) => {
    setTimeout(() => {
      alert.classList.remove("show");
      alert.classList.add("fade");
      setTimeout(() => alert.remove(), 300);
    }, 4000);
  });
}

// ---------- INCOME / EXPENSE CATEGORY LISTS ----------
// The allowed categories come from the server (json_script "category-map"),
// so this file never has to be kept in sync by hand. The server validates again.
function initTransactionForms() {
  const mapEl = document.getElementById("category-map");
  if (!mapEl) return;
  const categoryMap = JSON.parse(mapEl.textContent);

  document.querySelectorAll("form[data-txn-form]").forEach((form) => {
    const typeSelect = form.querySelector('[name="type"]');
    const categorySelect = form.querySelector('[name="category"]');
    if (!typeSelect || !categorySelect) return;

    const refill = () => {
      const allowed = categoryMap[typeSelect.value] || [];
      const previous = categorySelect.value;
      categorySelect.innerHTML = "";
      allowed.forEach((name) => {
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        categorySelect.appendChild(option);
      });
      if (allowed.includes(previous)) categorySelect.value = previous;
    };

    typeSelect.addEventListener("change", refill);
    refill();
  });
}

// ---------- INIT ON PAGE LOAD ----------
document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  autoDismissAlerts();

  const themeBtn = document.getElementById("theme-toggle-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", toggleTheme);
  }

  initTransactionForms();
});
