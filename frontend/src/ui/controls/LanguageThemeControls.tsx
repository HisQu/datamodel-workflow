import { useTranslation } from "react-i18next";
import { useTheme } from "../../theme/themeContext";
import type { AppTheme } from "../../theme/themeTypes";
import { APP_THEMES } from "../../theme/themeTypes";
import { classNames } from "../styles/classNames";

interface LanguageThemeControlsProps {
  className?: string;
  compact?: boolean;
  subtle?: boolean;
  showLabels?: boolean;
  showSymbols?: boolean;
  slim?: boolean;
  layout?: "grid" | "inline";
  variant?: "panel" | "topbar";
}

const THEME_LABEL_KEY: Record<AppTheme, string> = {
  light: "app.themeLight",
  dark: "app.themeDark",
  retro: "app.themeRetro",
  neon: "app.themeNeon",
};

export default function LanguageThemeControls({
  className,
  compact = false,
  subtle = false,
  showLabels = true,
  showSymbols = true,
  slim = false,
  layout = "grid",
  variant = "panel",
}: LanguageThemeControlsProps) {
  const { t, i18n } = useTranslation();
  const { theme, setTheme } = useTheme();

  const language = i18n.resolvedLanguage?.startsWith("de") ? "de" : "en";
  const selectClass = classNames(
    variant === "topbar"
      ? "app-topbar-select app-locale-theme-select"
      : "app-input app-select app-locale-theme-select",
    variant !== "topbar" && layout === "grid" ? "w-full" : "",
    compact ? "app-input-compact text-xs" : ""
  );
  const labelClass = classNames(
    "app-text-muted app-locale-theme-label text-xs font-medium",
    subtle && variant !== "topbar" ? "opacity-85" : "",
    variant === "topbar" ? "text-[11px]" : ""
  );
  const controlClass = classNames(
    "app-locale-theme-control",
    variant === "topbar" ? "app-topbar-control" : "app-card-muted"
  );

  return (
    <div
      className={classNames(
        "app-locale-theme-controls",
        layout === "inline" ? "app-locale-theme-controls-inline" : "app-locale-theme-controls-grid",
        subtle && "app-locale-theme-controls-subtle",
        slim && "app-locale-theme-controls-slim",
        variant === "topbar" && "app-locale-theme-controls-topbar",
        className
      )}
    >
      <label className={controlClass}>
        <span className="app-locale-theme-meta">
          {showSymbols ? (
            <span
              className={classNames(
                "app-control-symbol app-control-symbol-language",
                variant === "topbar" && "app-control-symbol-topbar"
              )}
              aria-hidden={true}
            />
          ) : null}
          {showLabels ? <span className={labelClass}>{t("app.language")}</span> : <span className="sr-only">{t("app.language")}</span>}
        </span>
        <select
          value={language}
          onChange={(event) => void i18n.changeLanguage(event.target.value)}
          className={selectClass}
          aria-label={t("app.language")}
        >
          <option value="de">{t("app.german")}</option>
          <option value="en">{t("app.english")}</option>
        </select>
      </label>

      <label className={controlClass}>
        <span className="app-locale-theme-meta">
          {showSymbols ? (
            <span
              className={classNames(
                "app-control-symbol app-control-symbol-theme",
                variant === "topbar" && "app-control-symbol-topbar"
              )}
              aria-hidden={true}
            />
          ) : null}
          {showLabels ? <span className={labelClass}>{t("app.theme")}</span> : <span className="sr-only">{t("app.theme")}</span>}
        </span>
        <select
          value={theme}
          onChange={(event) => { setTheme(event.target.value as AppTheme); }}
          className={selectClass}
          aria-label={t("app.theme")}
        >
          {APP_THEMES.map((themeName) => (
            <option key={themeName} value={themeName}>
              {t(THEME_LABEL_KEY[themeName])}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
