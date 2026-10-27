import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type RefObject } from "react";
import { useLocation, useNavigate } from "react-router";
import { reportedSidePath } from "./sidePane";
import { defaultSidePath, mainPathOf, sidePathOf, splitAddress } from "../workspace/workspaceAddress";

/** Two pages side by side from this width; narrower screens show the main page only. */
const WIDE_SCREEN_QUERY = "(min-width: 1024px)";

export interface SidePaneFrame {
  /** What the frame loads; a new key loads it afresh, with its own history. */
  readonly key: number;
  readonly source: string;
}

export interface SplitView {
  /** The side page's path, or `null` without one. */
  readonly sidePath: string | null;
  /** Whether the screen is wide enough to show it. */
  readonly wide: boolean;
  readonly frame: SidePaneFrame | null;
  readonly frameRef: RefObject<HTMLIFrameElement | null>;
  readonly open: () => void;
  readonly close: () => void;
  readonly swap: () => void;
}

function subscribeToWidth(onChange: () => void): () => void {
  const query = window.matchMedia(WIDE_SCREEN_QUERY);
  query.addEventListener("change", onChange);
  return () => {
    query.removeEventListener("change", onChange);
  };
}

const isWide = () => window.matchMedia(WIDE_SCREEN_QUERY).matches;

/**
 * The main page's side of the split view (web-app.md WA-2). The address's `split` names
 * the side page. Pages that rewrite their own query drop it; it is put back, unless the
 * user closed the side page. The side page reports where it went, and the address follows
 * without a new history entry. Only a change of the address the frame didn't report (back
 * button, a link, swap) loads the frame afresh.
 */
export function useSplitView(): SplitView {
  const location = useLocation();
  const navigate = useNavigate();
  const wide = useSyncExternalStore(subscribeToWidth, isWide);
  const addressSide = sidePathOf(location.search);
  const mainPath = mainPathOf(location);
  // The address's side page as last handled, the one kept while a page drops it, the one the
  // frame last reported, and whether the user is closing it.
  const [handled, setHandled] = useState(addressSide);
  const [remembered, setRemembered] = useState(addressSide);
  const [reported, setReported] = useState(addressSide);
  const [closing, setClosing] = useState(false);
  const [frame, setFrame] = useState<SidePaneFrame | null>(addressSide === null ? null : { key: 0, source: addressSide });
  const frameRef = useRef<HTMLIFrameElement>(null);

  if (addressSide !== handled) {
    setHandled(addressSide);
    if (addressSide !== null) {
      setRemembered(addressSide);
      if (addressSide !== reported) {
        setReported(addressSide);
        setFrame({ key: (frame?.key ?? 0) + 1, source: addressSide });
      }
    } else if (closing) {
      setClosing(false);
      setRemembered(null);
      setReported(null);
      setFrame(null);
    }
  }

  const dropped = addressSide === null && remembered !== null && !closing;
  useEffect(() => {
    if (dropped) {
      void navigate(splitAddress(mainPath, remembered), { replace: true });
    }
  }, [dropped, mainPath, remembered, navigate]);

  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      const path = reportedSidePath(event.data);
      if (event.origin !== window.location.origin || event.source !== frameRef.current?.contentWindow || path === null) {
        return;
      }
      setReported(path);
      if (path !== addressSide) {
        void navigate(splitAddress(mainPath, path), { replace: true });
      }
    };
    window.addEventListener("message", onMessage);
    return () => {
      window.removeEventListener("message", onMessage);
    };
  }, [addressSide, mainPath, navigate]);

  const sidePath = addressSide ?? remembered;
  const open = useCallback(() => {
    void navigate(splitAddress(mainPath, defaultSidePath(location.pathname)));
  }, [navigate, mainPath, location.pathname]);
  const close = useCallback(() => {
    setClosing(true);
    void navigate(splitAddress(mainPath, null));
  }, [navigate, mainPath]);
  const swap = useCallback(() => {
    if (sidePath !== null) {
      void navigate(splitAddress(sidePath, mainPath));
    }
  }, [navigate, sidePath, mainPath]);

  return { sidePath, wide, frame, frameRef, open, close, swap };
}
