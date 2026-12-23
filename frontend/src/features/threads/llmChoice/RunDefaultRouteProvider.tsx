import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { changeThreadSettings, settingsChange } from "../data/settingsChanges";
import { useThreadContext } from "../page/threadPageContext";
import type { LlmChoice } from "./LlmPicker";
import { RunDefaultRouteContext, type DefaultRouteSurface, type RunDefaultRoute } from "./runDefaultRoute";
import { settingsWithDefaultRoute } from "./stepRoutes";
import { useRouteSave } from "./useRouteSave";
import { useRunLlmChoices } from "./useRunLlmChoices";

/** The Run view's default route, under its `ThreadContext`. */
export default function RunDefaultRouteProvider({ children }: { children: ReactNode }) {
  const { overview } = useThreadContext();
  const { settings } = overview;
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
  const { saving, refused, save } = useRouteSave(route);
  const choose = useCallback(
    (choice: LlmChoice) => {
      setPicking(false);
      // The owner of settings writes the default alone, on what the Run has if the log moved on (review R2-03).
      save(() =>
        changeThreadSettings(
          overview,
          settingsChange((current) => settingsWithDefaultRoute(current, choice, read.choices)),
        ),
      );
    },
    [overview, read.choices, save],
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
    return () => {
      setHolders((count) => count - 1);
    };
  }, []);
  const value: RunDefaultRoute = {
    route,
    read,
    surface,
    picking,
    setPicking,
    open,
    choose,
    saving,
    saveError: refused,
    place,
    hold,
  };
  return <RunDefaultRouteContext.Provider value={value}>{children}</RunDefaultRouteContext.Provider>;
}
