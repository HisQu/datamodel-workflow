import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { readRegistrationStatus } from "../../api/accountsApi";
import { retryWhileBusy } from "../../api/http/busyRetry";
import { joinThroughLink, previewJoinLink, secretFromFragment, type JoinLinkOffer, type JoinLinkPreview } from "../../api/joinLinksApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { toUiError, type UiError } from "../../errors/uiError";
import { systemGroupName } from "../access";
import { useSession } from "../../session/sessionContext";
import { sessionAllowsAppAccess } from "../../session/sessionMachine";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { appPaths } from "../../shared/routing/appPaths";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import ButtonLink from "../../ui/buttons/ButtonLink";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import AuthCardPage from "./AuthCardPage";
import { forgetHeldJoinSecret, heldJoinSecret, holdJoinSecret } from "./joinLinkFlow";

/**
 * `/join#secret=…`: a join link (#192.2). It says which project and group it joins and who made
 * it; a revoked, expired or used-up link says only that. A link that does not work says so in
 * its own words, with a way onward: no secret in the address, no link with this secret (one
 * text for a mistyped, made-up or deleted project's link, so it tells a guesser nothing), or
 * too many such tries from this address. Revoked, expired and used up are told apart only to
 * whoever holds a real secret. Signed in, one button joins; signed
 * out, it offers signing in, which comes back here, or registering where the installation
 * allows it, both of which come back here. The secret leaves the address bar once the app has
 * read it; the page holds it while open, and in memory while its holder signs in or registers
 * (`joinLinkFlow`), never in an address or the browser's history state. A preview or join the
 * web server refuses as busy is tried again by itself, saying so; one the server refuses for
 * the address's lock never is, so the page spends no try of its holder's by itself.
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

/** Why a link admits nobody, as the page may say it. */
type NotWorking = "noSecret" | "doesNotWork" | "revoked" | "expired" | "used_up";

/** What opening the link found: its offer, why it admits nobody, the address's lock with its
 * wait in whole minutes, or a failure the page does not word itself. */
type Opened =
  | { readonly offer: JoinLinkOffer }
  | { readonly notWorking: NotWorking }
  | { readonly lockedForMinutes: number };

async function openLink(secret: string, onBusy: (busy: boolean) => void): Promise<Opened> {
  if (secret === "") return { notWorking: "noSecret" };
  let preview: JoinLinkPreview;
  try {
    preview = await retryWhileBusy(() => previewJoinLink(secret), onBusy);
  } catch (caught) {
    const error = toUiError(caught);
    const lockedForMinutes = lockOf(error);
    if (lockedForMinutes !== null) return { lockedForMinutes };
    if (error.kind === "problem" && error.problem.code === "resource_not_found") return { notWorking: "doesNotWork" };
    throw caught;
  }
  if (preview.offer !== null) return { offer: preview.offer };
  return { notWorking: preview.state === "active" ? "doesNotWork" : preview.state };
}

/** The server's lock on this address after too many secrets that matched nothing (sign-in's
 * backoff): how many whole minutes it holds, or `null` for any other failure. */
function lockOf(error: UiError): number | null {
  if (error.kind !== "problem" || error.problem.code !== "rate_limited") return null;
  const seconds = error.problem.details["retry_after_seconds"];
  return typeof seconds === "number" && seconds > 0 ? Math.ceil(seconds / 60) : 1;
}

function JoinLink({ secret }: { secret: string }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  // One lookup per opening: a language change, or the development build's second run of the
  // effect, reads its answer again, never the server, so the page spends no try of its holder's
  // by itself. A lookup that failed for another reason (no answer) is asked again on Retry.
  const lookup = useRef<Promise<Opened> | null>(null);
  const load = useCallback(() => {
    lookup.current ??= openLink(secret, setBusy).catch((caught: unknown) => {
      lookup.current = null;
      throw caught;
    });
    return lookup.current;
  }, [secret]);
  const { state: opened, reload } = useLoad(load);

  return (
    <AuthCardPage title={t("joinLink.title")}>
      {busy ? <StatusMessage tone="info">{t("joinLink.busy")}</StatusMessage> : null}
      {opened.status !== "loaded" ? <LoadStatus state={opened} loadingLabel={t("common.loading")} onRetry={reload} /> : null}
      {opened.status === "loaded" ? (
        "offer" in opened.value ? <Offer secret={secret} offer={opened.value.offer} /> : (
          <div className="space-y-4 text-sm">
            <StatusMessage tone="info">
              {"notWorking" in opened.value ? t(notWorkingText(opened.value.notWorking)) : t("joinLink.tooManyTries", { count: opened.value.lockedForMinutes })}
            </StatusMessage>
            <Onward />
          </div>
        )
      ) : null}
    </AuthCardPage>
  );
}

function notWorkingText(notWorking: NotWorking): string {
  return notWorking === "noSecret" || notWorking === "doesNotWork" ? `joinLink.${notWorking}` : `joinLink.notActive.${notWorking}`;
}

/** The way on from a link that admits nobody: into the app, or to sign in. */
function Onward() {
  const { t } = useTranslation();
  const { session } = useSession();
  return sessionAllowsAppAccess(session)
    ? <ButtonLink to={appPaths.projects()} variant="primary">{t("joinLink.toProjects")}</ButtonLink>
    : <ButtonLink to={appPaths.login()} variant="primary">{t("joinLink.signIn")}</ButtonLink>;
}

function Offer({ secret, offer }: { secret: string; offer: JoinLinkOffer }) {
  const { t, i18n } = useTranslation();
  const group = offer.groupSystem === null ? offer.groupName : systemGroupName(t, offer.groupSystem);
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
        const lockedForMinutes = lockOf(error);
        if (lockedForMinutes !== null) {
          setRefusal(t("joinLink.tooManyTries", { count: lockedForMinutes }));
          return;
        }
        if (error.kind === "problem" && error.problem.code === "resource_not_found") {
          setRefusal(t("joinLink.doesNotWork"));
          return;
        }
        if (error.kind === "problem" && error.problem.code === "illegal_state_transition") {
          setRefusal(t(`joinLink.notActive.${String(error.problem.details["state"])}`, { defaultValue: t("joinLink.notActive.revoked") }));
          return;
        }
        if (error.kind === "problem" && error.problem.code === "resource_already_exists") {
          setRefusal(error.problem.details["reason"] === "used_before" ? t("joinLink.usedBefore") : t("joinLink.alreadyIn", { group }));
          return;
        }
        throw caught;
      }
      void navigate(appPaths.projects(), { replace: true });
    });
  };

  return (
    <div className="space-y-4 text-sm">
      <p>{t("joinLink.offer", { project: offer.projectName, group })}</p>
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
            {state.status === "submitting" ? t("login.pleaseWait") : t("joinLink.join", { group })}
          </AppButton>
        ) : <Onward />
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
