import { useCallback, useContext, useMemo } from "react";
import { useLocation, useNavigate } from "react-router";
import { withoutLayout } from "./workspaceAddress";
import { WorkspaceContext, type WorkspaceBinding } from "./workspaceContext";
import type { AppPath, PaneQuery, PaneQueryOptions, Workspace } from "./workspaceTypes";

function useBinding(): WorkspaceBinding {
  const binding = useContext(WorkspaceContext);
  if (binding === null) {
    throw new Error("useWorkspace() and usePaneQuery() need the workspace owner (shell/workspace/, WA-10) above them.");
  }
  return binding;
}

/** The workspace: open a route in this pane or beside it, and the split view's commands (WA-10). */
export function useWorkspace(): Workspace {
  return useBinding().workspace;
}

/**
 * The page's own query, without the layout (WA-10). Like `useSearchParams`, the setter keeps
 * the path and drops the fragment; the owner keeps the second pane in the same step.
 */
export function usePaneQuery(): PaneQuery {
  const { addressOf } = useBinding();
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  const query = useMemo(() => withoutLayout(search), [search]);
  const setQuery = useCallback(
    (next: URLSearchParams | Readonly<Record<string, string>>, options?: PaneQueryOptions) => {
      const nextSearch = new URLSearchParams(next).toString();
      void navigate(addressOf(`${pathname}${nextSearch === "" ? "" : `?${nextSearch}`}`), { replace: options?.replace === true });
    },
    [addressOf, pathname, navigate],
  );
  return [query, setQuery] as const;
}

/**
 * Replaces this pane's route without a history entry: an old address that now lives
 * elsewhere, once the page has read where (`/reviews/<id>` to its Thread step, ADR-0031 D4).
 */
export function usePaneRedirect(): (route: AppPath) => void {
  const { addressOf } = useBinding();
  const navigate = useNavigate();
  return useCallback((route: AppPath) => { void navigate(addressOf(route), { replace: true }); }, [addressOf, navigate]);
}
