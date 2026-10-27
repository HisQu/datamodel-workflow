import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type RefObject } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { useProjects } from "../../projects/projectContext";
import { useTheme } from "../../theme/themeContext";
import { isAppTheme } from "../../theme/themeTypes";
import { readSidePaneMessage, type LeaveRequest, type MainPaneMessage } from "./frameBridge";
import { useSidebarLayout } from "./sidebarLayoutPreference";
import { useLegacyLinks } from "./useLegacyLinks";
import { initialSplitState, nextSplitState, type SplitEvent, type SplitState } from "./splitState";
import { defaultSidePath, isSplitClosing, mainPathOf, sidePathOf, splitAddress, splitClosingState } from "./workspaceAddress";
import type { WorkspaceBinding } from "./workspaceContext";
import type { AppPath, OpenOptions, PaneId, Workspace } from "./workspaceTypes";

/** Two panes side by side from this width; narrower screens show one, with a toggle (WA-10). */
const WIDE_SCREEN_QUERY = "(min-width: 1024px)";

function subscribeToWidth(onChange: () => void): () => void {
  const query = window.matchMedia(WIDE_SCREEN_QUERY);
  query.addEventListener("change", onChange);
  return () => {
    query.removeEventListener("change", onChange);
  };
}

const isWide = () => window.matchMedia(WIDE_SCREEN_QUERY).matches;

/** What the top bar and the shell need from the owner, besides what panes get. */
export interface WorkspaceOwner {
  readonly binding: WorkspaceBinding;
  readonly state: SplitState;
  readonly mainPath: AppPath;
  readonly wide: boolean;
  readonly frameRef: RefObject<HTMLIFrameElement | null>;
  /** The top bar's section: it replaces the pane last worked in (F22). */
  readonly openSection: (path: AppPath) => void;
  /** The top bar's split button: opens the default second page, or closes the split keeping the active pane (F53). */
  readonly toggleSplit: () => void;
  readonly activate: (pane: PaneId) => void;
  /** The route waiting for the answer to "Open in split view?", or `null`. */
  readonly question: AppPath | null;
  readonly answer: { readonly split: () => void; readonly single: () => void; readonly cancel: () => void };
}

/**
 * The workspace owner in the main window (WA-10): the two pane routes, the pane last worked
 * in, and every command that places a page. The address's `split` names the second pane;
 * only this hook writes it. Replacing the second pane sends the frame where to go, so its
 * own history and draft guard work as in a tab of its own.
 */
export function useWorkspaceOwner(): WorkspaceOwner {
  const location = useLocation();
  const navigate = useNavigate();
  const wide = useSyncExternalStore(subscribeToWidth, isWide);
  const addressSide = sidePathOf(location.search);
  const mainPath = mainPathOf(location);
  const [state, setState] = useState<SplitState>(() => initialSplitState(addressSide));
  const [question, setQuestion] = useState<AppPath | null>(null);
  const frameRef = useRef<HTMLIFrameElement>(null);
  const dispatch = useCallback((event: SplitEvent) => {
    setState((current) => nextSplitState(current, event));
  }, []);

  if (addressSide !== state.addressSide) {
    setState(nextSplitState(state, { type: "addressRead", side: addressSide, closing: isSplitClosing(location.state) }));
  }

  // A link in the main pane names only its own path: keep the second pane beside it.
  const dropped = addressSide === null ? state.side : null;
  useEffect(() => {
    if (dropped !== null) {
      void navigate(splitAddress(mainPath, dropped), { replace: true });
    }
  }, [dropped, mainPath, navigate]);

  useLegacyLinks(
    useCallback((main: AppPath, side: AppPath | null) => { void navigate(splitAddress(main, side), { replace: true }); }, [navigate]),
  );

  const post = useCallback((message: MainPaneMessage) => {
    frameRef.current?.contentWindow?.postMessage(message, window.location.origin);
  }, []);

  /** The second pane shows `route`: the frame goes there itself once it runs, else it loads it. */
  const showBeside = useCallback(
    (route: AppPath) => {
      if (state.frame?.running === true) {
        post({ type: "dmw.pane.navigate", path: route });
      } else {
        void navigate(splitAddress(mainPath, route));
      }
    },
    [state.frame?.running, post, navigate, mainPath],
  );
  const showInMain = useCallback(
    (route: AppPath) => {
      void navigate(splitAddress(route, state.side));
    },
    [navigate, state.side],
  );
  const leave = useCallback(
    (request: LeaveRequest) => {
      if (state.side === null) {
        return;
      }
      switch (request) {
        case "close":
          void navigate(splitAddress(mainPath, null), { state: splitClosingState() });
          break;
        case "keepSide":
          // The main pane's own draft guard asks before its page goes; stopped there, the split stays.
          void navigate(splitAddress(state.side, null), { state: splitClosingState() });
          break;
        case "swap":
          void navigate(splitAddress(state.side, mainPath));
          break;
      }
    },
    [navigate, mainPath, state.side],
  );
  // Closing or swapping removes the frame's page: its own draft guard decides first (WA-10).
  const askFrameToLeave = useCallback(
    (request: LeaveRequest) => {
      if (state.frame?.running === true) {
        post({ type: "dmw.pane.confirmLeave", request });
      } else {
        leave(request);
      }
    },
    [state.frame?.running, post, leave],
  );
  const close = useCallback(() => { askFrameToLeave("close"); }, [askFrameToLeave]);
  const swap = useCallback(() => { askFrameToLeave("swap"); }, [askFrameToLeave]);
  const { i18n } = useTranslation();
  const { setTheme } = useTheme();
  const { selectProject } = useProjects();
  const activate = useCallback((pane: PaneId) => { dispatch({ type: "activated", pane }); }, [dispatch]);

  const open = useCallback(
    (route: AppPath, options?: OpenOptions) => {
      if (options?.placement !== "beside") {
        showInMain(route);
      } else if (state.side !== null) {
        showBeside(route);
      } else {
        setQuestion(route);
      }
    },
    [showInMain, showBeside, state.side],
  );

  // The frame's half of the bridge: where it went, that it was worked in, and its pages' commands.
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      const message = readSidePaneMessage(event.data);
      if (event.origin !== window.location.origin || event.source !== frameRef.current?.contentWindow || message === null) {
        return;
      }
      switch (message.type) {
        case "dmw.pane.location":
          dispatch({ type: "frameReported", path: message.path });
          if (message.path !== addressSide) {
            void navigate(splitAddress(mainPath, message.path), { replace: true });
          }
          break;
        case "dmw.pane.activated":
          activate("side");
          break;
        case "dmw.pane.openBeside":
          showInMain(message.route);
          break;
        case "dmw.pane.close":
          close();
          break;
        case "dmw.pane.swap":
          swap();
          break;
        case "dmw.pane.leaveConfirmed":
          leave(message.request);
          break;
        case "dmw.pane.preferences": {
          // The main window owns these; the frame changed one on its own page.
          const { projectId, language, theme } = message.preferences;
          if (projectId !== null) selectProject(projectId);
          if (language !== i18n.language) void i18n.changeLanguage(language);
          if (isAppTheme(theme)) setTheme(theme);
          break;
        }
      }
    };
    window.addEventListener("message", onMessage);
    return () => {
      window.removeEventListener("message", onMessage);
    };
  }, [addressSide, mainPath, navigate, dispatch, activate, showInMain, close, swap, leave, selectProject, i18n, setTheme]);

  usePaneSettingsSync(post, state);

  const workspace = useMemo<Workspace>(
    () => ({
      pane: "main",
      activePane: state.active,
      open,
      split: { isOpen: state.side !== null, open: showBeside, close, swap },
    }),
    [state.active, state.side, open, showBeside, close, swap],
  );
  const addressOf = useCallback((panePath: AppPath) => splitAddress(panePath, state.side), [state.side]);
  const binding = useMemo(() => ({ workspace, addressOf }), [workspace, addressOf]);

  const openSection = useCallback(
    (path: AppPath) => {
      if (state.active === "side" && state.side !== null) {
        showBeside(path);
      } else {
        showInMain(path);
      }
    },
    [state.active, state.side, showBeside, showInMain],
  );
  const toggleSplit = useCallback(() => {
    if (state.side === null) {
      showBeside(defaultSidePath(location.pathname));
    } else {
      askFrameToLeave(state.active === "side" ? "keepSide" : "close");
    }
  }, [state.side, state.active, showBeside, askFrameToLeave, location.pathname]);
  const answer = useMemo(
    () => ({
      split: () => {
        if (question !== null) showBeside(question);
        setQuestion(null);
      },
      single: () => {
        if (question !== null) showInMain(question);
        setQuestion(null);
      },
      cancel: () => { setQuestion(null); },
    }),
    [question, showBeside, showInMain],
  );

  return { binding, state, mainPath, wide, frameRef, openSection, toggleSplit, activate, question, answer };
}

/** The second pane follows the main window's project, language, theme and sidebar layout, and knows whether it is active. */
function usePaneSettingsSync(post: (message: MainPaneMessage) => void, state: SplitState): void {
  const { i18n } = useTranslation();
  const { theme } = useTheme();
  const { selectedProjectId } = useProjects();
  const sidebarLayout = useSidebarLayout();
  const language = i18n.language;
  const active = state.active === "side";
  // Sent again to each new frame once it runs: its first report says it listens.
  const running = state.frame?.running === true;
  const frameKey = state.frame?.key;
  useEffect(() => {
    if (running && frameKey !== undefined) {
      post({ type: "dmw.pane.settings", settings: { projectId: selectedProjectId, language, theme, sidebarLayout, active } });
    }
  }, [post, running, frameKey, selectedProjectId, language, theme, sidebarLayout, active]);
}
