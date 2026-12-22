import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { matchPath, useLocation, useNavigate, useRouteError } from "react-router";
import ErrorNotice from "../errors/ErrorNotice";
import { reportUiError, toUiError, type UiError } from "../errors/uiError";
import { useProjects } from "../projects/projectContext";
import { useSession } from "../session/sessionContext";
import { useWorkspace } from "../shell/workspace/useWorkspace";
import { appPaths, HOME_PATH, newTabAddress, ROUTE_PATTERNS } from "../shared/routing/appPaths";
import AppButton from "../ui/buttons/AppButton";

/** Where a route's error shows: a page of the window's own (sign-in, setup, help), or a work tab's page. */
export type RouteErrorPlace = "window" | "tab";

/**
 * Shown when rendering a route throws (NFR-5): the error is logged and said, and the page offers a way to a place
 * that works (A-B10). Reloading alone is a loop when the page throws on every load, since the address comes back.
 * In a work tab the tab's own start, New tab, opens in the tab; the top bar keeps Sign out. In the window, the working
 * app or sign-in, and Sign out. A way to the very place that failed is never offered.
 */
export default function RouteErrorPage({ place }: { place: RouteErrorPlace }) {
  const routeError = useRouteError();
  const error = useMemo(() => toUiError(routeError), [routeError]);
  return place === "tab" ? <TabWaysOut error={error} /> : <WindowWaysOut error={error} />;
}

function TabWaysOut({ error }: { error: UiError }) {
  const { t } = useTranslation();
  const { open } = useWorkspace();
  const projectId = useProjects().selectedProjectId;
  const onNewTab = matchPath(ROUTE_PATTERNS.newTab, useLocation().pathname) !== null;
  return (
    <StoppedPage error={error} fillsWindow={false}>
      {onNewTab ? null : (
        <AppButton
          size="sm"
          onClick={() => {
            open(newTabAddress(projectId));
          }}
        >
          {t("app.toNewTab")}
        </AppButton>
      )}
    </StoppedPage>
  );
}

function WindowWaysOut({ error }: { error: UiError }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const signedIn = useSession().session.status === "signedIn";
  // The sign-in form is also the landing's; a page that is it gets no way to itself.
  const onSignIn = [ROUTE_PATTERNS.landing, ROUTE_PATTERNS.login].some((pattern) => matchPath(pattern, pathname));
  const wayOn = signedIn
    ? { label: t("app.toHome"), to: HOME_PATH }
    : onSignIn
      ? null
      : { label: t("app.toLogin"), to: appPaths.login() };
  return (
    <StoppedPage
      error={error}
      fillsWindow={true}
      onSignedOut={() => {
        void navigate(appPaths.login());
      }}
    >
      {wayOn === null ? null : (
        <AppButton
          size="sm"
          onClick={() => {
            void navigate(wayOn.to);
          }}
        >
          {wayOn.label}
        </AppButton>
      )}
    </StoppedPage>
  );
}

/**
 * An error that stopped a whole page, logged once and said by the one notice, with "Try again" (a reload, which also
 * fetches a part that failed to load) and the caller's ways on. Filling the window, outside the tabs and their top bar,
 * it offers Sign out where someone is signed in: a failed sign-out stays here and says why. It reads only the session,
 * which sits above every page and the working app (`App`), so it is not what threw.
 */
export function StoppedPage({
  error,
  fillsWindow,
  onSignedOut,
  children,
}: {
  error: UiError;
  fillsWindow: boolean;
  /** Where the window goes once signed out; without it, `RequireSession` takes the working app to sign-in itself. */
  onSignedOut?: () => void;
  children?: ReactNode;
}) {
  const { t } = useTranslation();
  const { session, signOut } = useSession();
  const [signOutFailed, setSignOutFailed] = useState<UiError | null>(null);
  useEffect(() => {
    reportUiError(error);
  }, [error]);
  const signedIn = fillsWindow && session.status === "signedIn";
  return (
    <div
      className={
        fillsWindow ? "app-main flex min-h-screen items-center justify-center p-6" : "flex justify-center py-6"
      }
    >
      <div className="w-full max-w-md space-y-3">
        <ErrorNotice
          error={error}
          onRetry={() => {
            window.location.reload();
          }}
          actions={
            <>
              {children}
              {signedIn ? (
                <AppButton
                  size="sm"
                  onClick={() => {
                    setSignOutFailed(null);
                    void signOut().then(onSignedOut, (failed: unknown) => {
                      setSignOutFailed(toUiError(failed));
                    });
                  }}
                >
                  {t("profile.logout")}
                </AppButton>
              ) : null}
            </>
          }
        />
        {signOutFailed === null ? null : <ErrorNotice error={signOutFailed} compact />}
      </div>
    </div>
  );
}
