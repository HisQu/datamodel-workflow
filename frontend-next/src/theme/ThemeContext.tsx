import React, { useEffect, useMemo, useState } from "react";
import { AppTheme, DEFAULT_APP_THEME, isAppTheme } from "./themeTypes";

const STORAGE_KEY = "app.theme";

import { ThemeContext } from "./themeState";

function resolveInitialTheme(): AppTheme {
  const storedTheme = window.localStorage.getItem(STORAGE_KEY);
  const normalizedTheme = storedTheme === "nebula" ? "neon" : storedTheme;
  return isAppTheme(normalizedTheme) ? normalizedTheme : DEFAULT_APP_THEME;
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<AppTheme>(() => resolveInitialTheme());

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme === "dark" || theme === "neon" ? "dark" : "light";
    window.localStorage.setItem(STORAGE_KEY, theme);
  }, [theme]);

  const value = useMemo(() => ({ theme, setTheme }), [theme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}


