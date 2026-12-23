import { useSyncExternalStore } from "react";
import { createBrowserRouter, matchRoutes, RouterProvider } from "react-router";
import SessionProvider from "../session/SessionProvider";
import { useSignedInUserId } from "../session/sessionContext";
import AppShell from "../shell/AppShell";
import type { WorkspaceWindow } from "../shell/workspace/workspaceController";
import ThemeProvider from "../theme/ThemeProvider";
import { TAB_ROUTES, WINDOW_ROUTES, WORKSPACE_ROUTE_ID } from "./appRoutes";
import "./regestHost";
import RequireSession from "./RequireSession";
import WorkingAppBoundary from "./WorkingAppBoundary";
import WorkingAppRemedies from "./WorkingAppRemedies";

/** The window's one browser router: its own pages, and its history, which the workspace writes too (F90). */
const router = createBrowserRouter(WINDOW_ROUTES);

const isWorkspacePath = (path: string) => matchRoutes(WINDOW_ROUTES, path)?.at(-1)?.route.id === WORKSPACE_ROUTE_ID;
const subscribe = (listener: () => void) => router.subscribe(listener);
const inWorkspace = () => router.state.matches.at(-1)?.route.id === WORKSPACE_ROUTE_ID;

const WORKSPACE_WINDOW: WorkspaceWindow = { router, isWorkspacePath };

/**
 * The working app behind its session gate, under its last boundary (NFR-5). The boundary starts again for each account
 * and once signed out, so a sign-out from its error page reaches the gate, which takes the window to sign-in.
 */
function WorkingApp() {
  return (
    <WorkingAppBoundary key={useSignedInUserId() ?? ""}>
      <RequireSession router={router}>
        {(accountId) => (
          <WorkingAppRemedies>
            <AppShell key={accountId} browser={WORKSPACE_WINDOW} tabRoutes={TAB_ROUTES} accountId={accountId} />
          </WorkingAppRemedies>
        )}
      </RequireSession>
    </WorkingAppBoundary>
  );
}

/**
 * The window shows either one of its own pages, under its router, or the workspace, whose
 * tabs each have a router of their own: React Router allows no router inside another.
 */
export default function App() {
  const workspace = useSyncExternalStore(subscribe, inWorkspace);
  return (
    <ThemeProvider>
      <SessionProvider>{workspace ? <WorkingApp /> : <RouterProvider router={router} />}</SessionProvider>
    </ThemeProvider>
  );
}
