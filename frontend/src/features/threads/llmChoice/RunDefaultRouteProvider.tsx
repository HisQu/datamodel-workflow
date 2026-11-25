import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useSubmission } from "../../../shared/state/useSubmission";
import { changeThreadSettings } from "../data/settingsChanges";
import { useThreadContext } from "../page/threadPageContext";
import type { LlmChoice } from "./LlmPicker";
import { RunDefaultRouteContext, type DefaultRouteSurface, type RunDefaultRoute } from "./runDefaultRoute";
import { settingsWithDefaultRoute } from "./stepRoutes";
import { useRunLlmChoices } from "./useRunLlmChoices";

/** The Run view's default route, under its `ThreadContext`. */
export default function RunDefaultRouteProvider({ children }: { children: ReactNode }) {
  const { threadId, overview } = useThreadContext();
  const { settings, lastEntryNumber, bindings } = overview;
  const route = settings.route;
  const read = useRunLlmChoices(null, route);
  // The server's answer for the default leaves out the steps with their own LLM: asked again
  // whenever they change (Sol R2 S7), as the hosting line reads again when hosting changes.
  const stepRoutes = JSON.stringify(settings.step_routes);
  const readFor = useRef(stepRoutes);
  const { refresh } = read;
  useEffect(() => {
    if (readFor.current === stepRoutes) return;
    readFor.current = stepRoutes;
    refresh();
  }, [stepRoutes, refresh]);
  const [picking, setPicking] = useState(false);
  const [holders, setHolders] = useState(0);
  const surface: DefaultRouteSurface = holders > 0 ? "step" : "header";
  const scrolls = useRef(new Map<DefaultRouteSurface, () => void>());
  const { state: saving, submit } = useSubmission();
  const choose = useCallback(
    (choice: LlmChoice) => {
      const changed = settingsWithDefaultRoute(settings, choice, read.choices);
      setPicking(false);
      if (changed === null) return;
      // The owner of settings writes, which sends once more if the log moved on (Sol R3 S8).
      submit(async () => { await changeThreadSettings(threadId, lastEntryNumber, changed, bindings); });
    },
    [settings, read.choices, submit, threadId, lastEntryNumber, bindings],
  );
  const open = useCallback(() => {
    setPicking(true);
    scrolls.current.get(surface)?.();
  }, [surface]);
  const place = useCallback((placed: DefaultRouteSurface, scroll: () => void) => {
    scrolls.current.set(placed, scroll);
    return () => {
      if (scrolls.current.get(placed) === scroll) scrolls.current.delete(placed);
    };
  }, []);
  const hold = useCallback(() => {
    setHolders((count) => count + 1);
    return () => { setHolders((count) => count - 1); };
  }, []);
  const value: RunDefaultRoute = {
    route,
    read,
    surface,
    picking,
    setPicking,
    open,
    choose,
    saving: saving.status === "submitting",
    saveError: saving.status === "failed" ? saving.error : null,
    place,
    hold,
  };
  return <RunDefaultRouteContext.Provider value={value}>{children}</RunDefaultRouteContext.Provider>;
}

