import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { readRegistrationStatus } from "../../api/accountsApi";
import { retryWhileBusy } from "../../api/http/busyRetry";
import { joinThroughLink, previewJoinLink, secretFromFragment, type JoinLinkOffer } from "../../api/joinLinksApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { toUiError } from "../../errors/uiError";
import { useSession } from "../../session/sessionContext";
import { sessionAllowsAppAccess } from "../../session/sessionMachine";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { appPaths } from "../../shared/routing/appPaths";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import AuthCardPage from "./AuthCardPage";
import { forgetHeldJoinSecret, heldJoinSecret, holdJoinSecret } from "./joinLinkFlow";

/**
 * `/join#secret=…`: a join link (#192.2). It says which project and group it joins and who made
 * it; a revoked, expired or used-up link says only that. Signed in, one button joins; signed
 * out, it offers signing in, which comes back here, or registering where the installation
 * allows it, both of which come back here. The secret leaves the address bar once the app has
 * read it; the page holds it while open, and in memory while its holder signs in or registers
 * (`joinLinkFlow`), never in an address or the browser's history state. A preview or join the
 * server refuses as busy is tried again by itself, saying so.
 */
export default function JoinLinkPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const [secret] = useState(() => secretFromFragment(location.hash) || heldJoinSecret());
  const hasFragment = location.hash !== "";
  useEffect(() => {
    forgetHeldJoinSecret();
    if (hasFragment) void navigate(appPaths.joinLink(), { replace: true });
  }, [hasFragment, navigate]);
  return <JoinLink key={secret} secret={secret} />;
}

function JoinLink({ secret }: { secret: string }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const load = useCallback(
    (signal: AbortSignal) => (secret === "" ? Promise.resolve(null) : retryWhileBusy(() => previewJoinLink(secret, signal), setBusy)),
    [secret],
  );
  const { state: preview, reload } = useLoad(load);

  return (
    <AuthCardPage title={t("joinLink.title")}>
      {busy ? <StatusMessage tone="info">{t("joinLink.busy")}</StatusMessage> : null}
      {preview.status !== "loaded" ? <LoadStatus state={preview} loadingLabel={t("common.loading")} onRetry={reload} /> : null}
      {preview.status === "loaded" && preview.value === null ? <StatusMessage tone="info">{t("joinLink.noSecret")}</StatusMessage> : null}
      {preview.status === "loaded" && preview.value !== null ? (
        preview.value.offer === null
          ? <StatusMessage tone="info">{t(`joinLink.notActive.${preview.value.state}`)}</StatusMessage>
          : <Offer secret={secret} offer={preview.value.offer} />
      ) : null}
    </AuthCardPage>
  );
}

function Offer({ secret, offer }: { secret: string; offer: JoinLinkOffer }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { session } = useSession();
  const signedIn = session.status === "signedIn" && sessionAllowsAppAccess(session);
  const { state, submit } = useSubmission();
  const [refusal, setRefusal] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const join = () => {
    submit(async () => {
      try {
        await retryWhileBusy(() => joinThroughLink(secret), setBusy);
      } catch (caught) {
        // A link that ended meanwhile, an account that used it before, or a person in the group
        // already, is said plainly.
        const error = toUiError(caught);
        if (error.kind === "problem" && error.problem.code === "illegal_state_transition") {
          setRefusal(t(`joinLink.notActive.${String(error.problem.details["state"])}`, { defaultValue: t("joinLink.notActive.revoked") }));
          return;
        }
        if (error.kind === "problem" && error.problem.code === "resource_already_exists") {
          setRefusal(error.problem.details["reason"] === "used_before" ? t("joinLink.usedBefore") : t("joinLink.alreadyIn", { group: offer.groupName }));
          return;
        }
        throw caught;
      }
      void navigate(appPaths.projects(), { replace: true });
    });
  };

  return (
    <div className="space-y-4 text-sm">
      <p>{t("joinLink.offer", { project: offer.projectName, group: offer.groupName })}</p>
      <p className="app-text-muted">
        {offer.madeBy === "" ? null : `${t("joinLink.madeBy", { name: offer.madeBy })} `}
        {t("joinLink.holdsUntil", { at: formatDateTime(offer.expiresAt, i18n.language) })}
      </p>
      {refusal !== null ? <StatusMessage tone="info">{refusal}</StatusMessage> : null}
      {busy ? <StatusMessage tone="info">{t("joinLink.busy")}</StatusMessage> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      {signedIn ? (
        refusal === null ? (
          <AppButton variant="primary" disabled={state.status === "submitting"} onClick={join}>
            {state.status === "submitting" ? t("login.pleaseWait") : t("joinLink.join", { group: offer.groupName })}
          </AppButton>
        ) : null
      ) : <SignedOut secret={secret} />}
    </div>
  );
}

/** Sign in, or register where the installation allows it, and come back here: the secret held
 * in memory, only the way back in the routing state. */
function SignedOut({ secret }: { secret: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const loadRegistration = useCallback((signal: AbortSignal) => readRegistrationStatus(signal), []);
  const { state: registration } = useLoad(loadRegistration);
  const signIn = () => {
    void navigate(appPaths.login(), { state: holdJoinSecret(secret) });
  };
  const register = () => {
    void navigate(appPaths.register(), { state: holdJoinSecret(secret) });
  };
  return (
    <div className="space-y-2">
      <AppButton variant="primary" onClick={signIn}>{t("joinLink.signInToJoin")}</AppButton>
      {registration.status === "loaded" && registration.value.selfRegistration !== "off" ? (
        <p className="app-text-muted">
          {t("joinLink.newHere")}{" "}
          <button type="button" onClick={register} className="app-link underline">{t("login.register")}</button>
        </p>
      ) : null}
    </div>
  );
}
