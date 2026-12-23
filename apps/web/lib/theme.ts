export type Theme = "dark" | "light";

export const THEME_STORAGE_KEY = "compresso-theme";
export const DEFAULT_THEME: Theme = "dark";

/**
 * Runs synchronously in <head> before first paint, so the stored theme is applied
 * without a flash. Kept dependency-free and tiny.
 */
export const themeInitScript = `(function(){try{var t=localStorage.getItem("${THEME_STORAGE_KEY}");if(t==="light"){document.documentElement.dataset.theme="light"}}catch(e){}})();`;

export function readTheme(): Theme {
  if (typeof document === "undefined") return DEFAULT_THEME;
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

export function applyTheme(theme: Theme): void {
  const root = document.documentElement;
  if (theme === "light") root.dataset.theme = "light";
  else delete root.dataset.theme;
  try {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Storage can be unavailable (private mode); the choice then lasts for this page only.
  }
}
