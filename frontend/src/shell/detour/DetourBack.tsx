import { ChevronLeftIcon } from "@heroicons/react/20/solid";
import { useCallback, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useMatches, useNavigate, type Path } from "react-router";
import { HOME_PATH } from "../../shared/routing/appPaths";
import { useWorkspace } from "../workspace";
import { detourOfMatches } from "./detourRoutes";

/** Where Escape belongs to something else: typing, an open menu or dialog. */
const ESCAPE_OWNERS = 'input, textarea, select, [contenteditable="true"], [role="menu"], [role="dialog"], [role="listbox"]';

/**
 * The one back control of a detour page (F87), top left above it, the same on every one, as
 * Linear's settings return to the app: it goes back, in its tab, to the place the detour started
 * from, and so does Escape in the tab worked in. The browser's back button keeps working as it
 * always does. On every other page it only notes where the work is.
 *
 * It goes to the address, not back through the history: the window's history also holds the
 * other tabs' steps (F90), so a step count could land in another tab.
 */
export default function DetourBack() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const detourHandle = detourOfMatches(useMatches());
  const detour = detourHandle !== null;
  const returnTo = detourHandle?.returnTo ?? HOME_PATH;
  const work = useRef<Path | null>(null);
  const { isActive } = useWorkspace();

  useEffect(() => {
    if (!detour) work.current = { pathname: location.pathname, search: location.search, hash: location.hash };
  }, [detour, location]);

  const back = useCallback(() => {
    void navigate(work.current ?? returnTo);
  }, [navigate, returnTo]);

  useEffect(() => {
    if (!detour || !isActive) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.repeat) return;
      if (event.target instanceof Element && event.target.closest(ESCAPE_OWNERS) !== null) return;
      if (document.querySelector('[aria-modal="true"]') !== null) return;
      // Decided once every listener had the key: a page that used Escape, such as the review
      // closing its help, marks it, whatever order the listeners were added in.
      window.setTimeout(() => {
        if (!event.defaultPrevented) back();
      }, 0);
    };
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("keydown", onKey); };
  }, [detour, isActive, back]);

  if (!detour) return null;
  return (
    <div className="pt-3">
      <button type="button" className="app-action-link-muted -ml-1 inline-flex items-center gap-0.5 rounded px-1 py-0.5 text-sm" title={t("shell.backKey")} aria-keyshortcuts="Escape" onClick={back}>
        <ChevronLeftIcon className="h-4 w-4" aria-hidden="true" />
        {t("shell.back")}
      </button>
    </div>
  );
}
