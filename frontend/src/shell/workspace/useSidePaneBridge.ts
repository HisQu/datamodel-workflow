import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { DraftGuardContext } from "../../features/processAuthoring/draft/draftGuardContext";
import { useProjects } from "../../projects/projectContext";
import { useTheme } from "../../theme/themeContext";
import { isAppTheme } from "../../theme/themeTypes";
import { readMainPaneMessage, type PanePreferences, type PaneSettings, type SidePaneMessage } from "./frameBridge";
import { useLegacyLinks } from "./useLegacyLinks";
import { withoutNestedSplit } from "./workspaceAddress";
import type { WorkspaceBinding } from "./workspaceContext";
import type { AppPath, OpenOptions, Workspace } from "./workspaceTypes";

export interface SidePaneBridge {
  readonly binding: WorkspaceBinding;
  /** The settings last received from the main window; `null` until the first arrive. */
  readonly settings: PaneSettings | null;
}

function send(message: SidePaneMessage): void {
  window.parent.postMessage(message, window.location.origin);
}

/**
 * The second pane's half of the workspace (WA-10). It tells the main window where it is and
 * that it was worked in, sends its pages' workspace commands there, goes where the main
 * window sends it, and follows its project, language and theme; a change made on one of its
 * own pages goes to the main window, which owns them. Before the main window closes or
 * replaces it, its draft guard is asked. Only inside the frame.
 */
export function useSidePaneBridge(): SidePaneBridge {
  const location = useLocation();
  const navigate = useNavigate();
  const { i18n } = useTranslation();
  const { theme: currentTheme, setTheme } = useTheme();
  const { selectedProjectId, selectProject } = useProjects();
  const [settings, setSettings] = useState<PaneSettings | null>(null);
  const { requestClose } = useContext(DraftGuardContext);
  const path = `${location.pathname}${location.search}${location.hash}`;

  // An old link inside the second pane keeps its main route; its other half has no third pane to go to.
  useLegacyLinks(useCallback((main: AppPath) => { void navigate(main, { replace: true }); }, [navigate]));

  useEffect(() => {
    send({ type: "dmw.pane.location", path });
  }, [path]);

  useEffect(() => {
    const activated = () => { send({ type: "dmw.pane.activated" }); };
    const onMessage = (event: MessageEvent) => {
      const message = readMainPaneMessage(event.data);
      if (event.origin !== window.location.origin || event.source !== window.parent || message === null) {
        return;
      }
      switch (message.type) {
        case "dmw.pane.navigate":
          // Through the router, so this pane's own draft guard asks first.
          void navigate(withoutNestedSplit(message.path));
          break;
        case "dmw.pane.confirmLeave": {
          const { request } = message;
          requestClose(() => { send({ type: "dmw.pane.leaveConfirmed", request }); });
          break;
        }
        case "dmw.pane.settings":
          setSettings(message.settings);
          break;
      }
    };
    window.addEventListener("pointerdown", activated, true);
    window.addEventListener("focusin", activated, true);
    window.addEventListener("message", onMessage);
    return () => {
      window.removeEventListener("pointerdown", activated, true);
      window.removeEventListener("focusin", activated, true);
      window.removeEventListener("message", onMessage);
    };
  }, [navigate, requestClose]);

  // Follow the main window: it holds the controls.
  const receivedProject = settings?.projectId ?? null;
  const receivedLanguage = settings?.language ?? null;
  const receivedTheme = settings?.theme ?? null;
  useEffect(() => {
    if (receivedProject !== null) selectProject(receivedProject);
  }, [receivedProject, selectProject]);
  useEffect(() => {
    if (receivedLanguage !== null && receivedLanguage !== i18n.language) void i18n.changeLanguage(receivedLanguage);
  }, [receivedLanguage, i18n]);
  useEffect(() => {
    if (receivedTheme !== null && isAppTheme(receivedTheme)) setTheme(receivedTheme);
  }, [receivedTheme, setTheme]);

  // A change made here, not one received: it moved away from before and from what the main window sent.
  const language = i18n.language;
  const previous = useRef<PanePreferences>({ projectId: selectedProjectId, language, theme: currentTheme });
  useEffect(() => {
    const now: PanePreferences = { projectId: selectedProjectId, language, theme: currentTheme };
    const before = previous.current;
    previous.current = now;
    const madeHere = (key: keyof PanePreferences) => settings !== null && now[key] !== before[key] && now[key] !== settings[key];
    if (madeHere("projectId") || madeHere("language") || madeHere("theme")) {
      send({ type: "dmw.pane.preferences", preferences: now });
    }
  }, [selectedProjectId, language, currentTheme, settings]);

  const open = useCallback(
    (route: AppPath, options?: OpenOptions) => {
      if (options?.placement === "beside") {
        send({ type: "dmw.pane.openBeside", route });
      } else {
        void navigate(withoutNestedSplit(route));
      }
    },
    [navigate],
  );
  const active = settings?.active ?? false;
  const workspace = useMemo<Workspace>(
    () => ({
      pane: "side",
      activePane: active ? "side" : "main",
      open,
      split: {
        isOpen: true,
        open: (route) => { send({ type: "dmw.pane.openBeside", route }); },
        close: () => { send({ type: "dmw.pane.close" }); },
        swap: () => { send({ type: "dmw.pane.swap" }); },
      },
    }),
    [active, open],
  );
  const binding = useMemo(() => ({ workspace, addressOf: withoutNestedSplit }), [workspace]);
  return { binding, settings };
}
