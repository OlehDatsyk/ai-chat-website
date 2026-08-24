/**
 * theme.js
 * ========
 * Dark / light theme toggling, persisted to localStorage and respecting the
 * user's OS-level preference on first visit.
 */
(function (global) {
  "use strict";

  const STORAGE_KEY = "ai-chat-theme";
  const root = document.documentElement;

  function getSystemPreference() {
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches
      ? "light"
      : "dark";
  }

  function getStoredTheme() {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch (e) {
      return null;
    }
  }

  function setStoredTheme(theme) {
    try {
      localStorage.setItem(STORAGE_KEY, theme);
    } catch (e) {
      /* localStorage unavailable (private mode, etc.) - theme just won't persist */
    }
  }

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute("content", theme === "dark" ? "#0f0f10" : "#ffffff");
    }
  }

  function currentTheme() {
    return root.getAttribute("data-theme") || "dark";
  }

  function toggleTheme() {
    const next = currentTheme() === "dark" ? "light" : "dark";
    applyTheme(next);
    setStoredTheme(next);
    return next;
  }

  function initTheme() {
    const stored = getStoredTheme();
    applyTheme(stored || getSystemPreference());
  }

  initTheme();

  global.ThemeManager = { toggleTheme, applyTheme, currentTheme, initTheme };
})(window);
