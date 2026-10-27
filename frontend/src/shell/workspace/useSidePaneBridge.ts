import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { useProjects } from "../../projects/projectContext";
import { useTheme } from "../../theme/themeContext";
import { isAppTheme } from "../../theme/themeTypes";
import { readMainPaneMessage, type PaneSettings, type SidePaneMessage } from "./frameBridge";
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
 * window sends it, and follows its project, language and theme. Only inside the frame.
 */
export function useSidePaneBridge(): SidePaneBridge {
  const location = useLocation();
  const navigate = useNavigate();
  const { i18n } = useTranslation();
  const { setTheme } = useTheme();
  const { selectProject } = useProjects();
  const [settings, setSettings] = useState<PaneSettings | null>(null);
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
      if (message.type === "dmw.pane.navigate") {
        // Through the router, so this pane's own draft guard asks first.
        void navigate(withoutNestedSplit(message.path));
        return;
      }
      setSettings(message.settings);
    };
    window.addEventListener("pointerdown", activated, true);
    window.addEventListener("focusin", activated, true);
    window.addEventListener("message", onMessage);
    return () => {
      window.removeEventListener("pointerdown", activated, true);
      window.removeEventListener("focusin", activated, true);
      window.removeEventListener("message", onMessage);
    };
  }, [navigate]);

  // Follow the main window: it holds the controls.
  const projectId = settings?.projectId ?? null;
  const language = settings?.language ?? null;
  const theme = settings?.theme ?? null;
  useEffect(() => {
    if (projectId !== null) selectProject(projectId);
  }, [projectId, selectProject]);
  useEffect(() => {
    if (language !== null && language !== i18n.language) void i18n.changeLanguage(language);
  }, [language, i18n]);
  useEffect(() => {
    if (theme !== null && isAppTheme(theme)) setTheme(theme);
  }, [theme, setTheme]);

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
