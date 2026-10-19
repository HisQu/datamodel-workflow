import { useEffect, useMemo, useState, type ReactNode } from "react";
import { ThemeContext } from "./themeContext";
import type { AppTheme } from "./themeTypes";
import { DEFAULT_APP_THEME, isAppTheme } from "./themeTypes";

const STORAGE_KEY = "app.theme";

function resolveInitialTheme(): AppTheme {
  const storedTheme = window.localStorage.getItem(STORAGE_KEY);
  const normalizedTheme = storedTheme === "nebula" ? "neon" : storedTheme;
  return isAppTheme(normalizedTheme) ? normalizedTheme : DEFAULT_APP_THEME;
}

export default function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<AppTheme>(() => resolveInitialTheme());

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.style.colorScheme = theme === "dark" || theme === "neon" ? "dark" : "light";
    window.localStorage.setItem(STORAGE_KEY, theme);
  }, [theme]);

  const value = useMemo(() => ({ theme, setTheme }), [theme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}
