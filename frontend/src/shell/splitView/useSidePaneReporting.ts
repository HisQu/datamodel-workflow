import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { LANGUAGE_STORAGE_KEY } from "../../i18n";
import { SELECTED_PROJECT_STORAGE_KEY, useProjects } from "../../projects/projectContext";
import { useTheme } from "../../theme/themeContext";
import { isAppTheme, THEME_STORAGE_KEY } from "../../theme/themeTypes";
import { sidePaneLocationMessage } from "./sidePane";

/**
 * The side page's half of the split view (web-app.md WA-2): it tells the main page where it
 * is, and follows the main page's project, language and theme, which it has no controls
 * for. Both pages share local storage, so a choice made on the main page arrives here as
 * a storage event. `active` is false outside the side page.
 */
export function useSidePaneReporting(active: boolean): void {
  const location = useLocation();
  const path = `${location.pathname}${location.search}${location.hash}`;
  const { i18n } = useTranslation();
  const { setTheme } = useTheme();
  const { selectProject } = useProjects();

  useEffect(() => {
    if (active) {
      window.parent.postMessage(sidePaneLocationMessage(path), window.location.origin);
    }
  }, [active, path]);

  useEffect(() => {
    if (!active) {
      return undefined;
    }
    const follow = (event: StorageEvent) => {
      const value = event.newValue;
      if (value === null) {
        return;
      }
      if (event.key === THEME_STORAGE_KEY && isAppTheme(value)) {
        setTheme(value);
      } else if (event.key === LANGUAGE_STORAGE_KEY) {
        void i18n.changeLanguage(value);
      } else if (event.key === SELECTED_PROJECT_STORAGE_KEY) {
        selectProject(value);
      }
    };
    window.addEventListener("storage", follow);
    return () => {
      window.removeEventListener("storage", follow);
    };
  }, [active, i18n, setTheme, selectProject]);
}
