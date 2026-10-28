import { ChevronLeftIcon } from "@heroicons/react/20/solid";
import { useCallback, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useMatches, useNavigate } from "react-router";
import { HOME_PATH } from "../../shared/routing/appPaths";
import { backTargetOf, historyIndexOf, isDetourOfMatches, type WorkPlace } from "./detourRoutes";

/** Where Escape belongs to something else: typing, an open menu or dialog. */
const ESCAPE_OWNERS = 'input, textarea, select, [contenteditable="true"], [role="menu"], [role="dialog"], [role="listbox"]';

/**
 * The one back control of a detour page (F87), top left above it, the same on every one, as
 * Linear's settings return to the app: it goes back to the exact place the detour started
 * from, and so does Escape. The browser's back button keeps working as it always does. On
 * every other page it only notes where the work is.
 */
export default function DetourBack() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const detour = isDetourOfMatches(useMatches());
  const work = useRef<WorkPlace | null>(null);

  useEffect(() => {
    if (detour) return;
    work.current = {
      to: { pathname: location.pathname, search: location.search, hash: location.hash },
      historyIndex: historyIndexOf(window.history.state),
    };
  }, [detour, location]);

  const back = useCallback(() => {
    const target = backTargetOf(work.current, historyIndexOf(window.history.state));
    if (target === null) void navigate(HOME_PATH);
    else if ("steps" in target) void navigate(target.steps);
    else void navigate(target.to);
  }, [navigate]);

  useEffect(() => {
    if (!detour) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented || event.repeat) return;
      if (event.target instanceof Element && event.target.closest(ESCAPE_OWNERS) !== null) return;
      if (document.querySelector('[aria-modal="true"]') !== null) return;
      event.preventDefault();
      back();
    };
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("keydown", onKey); };
  }, [detour, back]);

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
