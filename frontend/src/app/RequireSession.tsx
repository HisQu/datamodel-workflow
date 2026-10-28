import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, Outlet, useLocation } from "react-router";
import { loadProcessTerms } from "../api/content/processTermWords";
import ErrorNotice from "../errors/ErrorNotice";
import { useSession } from "../session/sessionContext";
import { sessionAllowsAppAccess } from "../session/sessionMachine";
import LoadingIndicator from "../ui/feedback/LoadingIndicator";
import { appPaths, type ReturnAfterSignIn } from "../shared/routing/appPaths";

/** Opens the working app only with a session; otherwise sends the user to sign in, and back here after. */
export default function RequireSession() {
  const { t } = useTranslation();
  const location = useLocation();
  const { session, retrySessionCheck } = useSession();
  const signedIn = session.status !== "checking" && session.status !== "checkFailed" && sessionAllowsAppAccess(session);
  // The ontology's words for its terms, which every view names types and kinds by (V23).
  useEffect(() => {
    if (signedIn) void loadProcessTerms();
  }, [signedIn]);

  if (session.status === "checking") {
    return (
      <div className="app-main flex h-screen items-center justify-center">
        <LoadingIndicator label={t("session.checking")} />
      </div>
    );
  }
  if (session.status === "checkFailed") {
    return (
      <div className="app-main flex h-screen items-center justify-center p-6">
        <ErrorNotice error={session.error} onRetry={retrySessionCheck} className="w-full max-w-md" />
      </div>
    );
  }
  if (!sessionAllowsAppAccess(session)) {
    const state: ReturnAfterSignIn = { returnTo: `${location.pathname}${location.search}${location.hash}` };
    return <Navigate to={appPaths.login()} replace={true} state={state} />;
  }
  return <Outlet />;
}
