import { useCallback, useEffect, useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { readRegistrationStatus } from "../../api/accountsApi";
import { retryWhileBusy } from "../../api/http/busyRetry";
import {
  joinThroughLink,
  previewJoinLink,
  secretFromFragment,
  type JoinLinkOffer,
  type JoinLinkPreview,
} from "../../api/joinLinksApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { toUiError, type UiError } from "../../errors/uiError";
import { HeldPermissions, systemGroupName } from "../access";
import { useSession } from "../../session/sessionContext";
import { sessionAllowsAppAccess } from "../../session/sessionMachine";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { appPaths, HOME_PATH, placeAddress } from "../../shared/routing/appPaths";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import ButtonLink from "../../ui/buttons/ButtonLink";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import AuthCardPage from "./AuthCardPage";
import { forgetHeldJoinSecret, heldJoinSecret, holdJoinSecret } from "./joinLinkFlow";

/**
 * `/join#secret=…`: a join link (#192.2). It says which project and group it joins, what joining
 * gives there by the permissions' full names, and who made it; a revoked, expired or used-up link
 * says only that. Joined, or in the group already, it says so once, naming the group and the
 * project, with the project to open. A link that does not work says so in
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

/** Why the page lets nobody in: the link does not work, the address is locked (its wait in
 * whole minutes), or this account's join was refused. Kept as the reason and worded when shown,
 * so it reads in the page's language now. */
type Refusal =
  { readonly notWorking: NotWorking } | { readonly lockedForMinutes: number } | { readonly joinRefused: "usedBefore" };

/** In the link's group now: joined just now, or in it before. */
type InGroup = "joined" | "alreadyIn";

/** What opening the link found: its offer, or why it admits nobody. */
type Opened = { readonly offer: JoinLinkOffer } | Refusal;

async function openLink(secret: string, onBusy: (busy: boolean) => void, signal: AbortSignal): Promise<Opened> {
  if (secret === "") return { notWorking: "noSecret" };
  let preview: JoinLinkPreview;
  try {
    preview = await retryWhileBusy(() => previewJoinLink(secret, signal), onBusy, signal);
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
  // One lookup per opening, never repeated by the page itself: it counts against the address's lock.
  const lookup = useCallback((signal: AbortSignal) => openLink(secret, setBusy, signal), [secret]);
  const { state: opened, reload } = useLoad(lookup, { once: true });

  return (
    <AuthCardPage title={t("joinLink.title")}>
      {busy ? <StatusMessage tone="info">{t("joinLink.busy")}</StatusMessage> : null}
      {opened.status !== "loaded" ? (
        <LoadStatus state={opened} loadingLabel={t("common.loading")} onRetry={reload} />
      ) : null}
      {opened.status === "loaded" ? (
        "offer" in opened.value ? (
          <Offer secret={secret} offer={opened.value.offer} />
        ) : (
          <div className="space-y-4 text-sm">
            <StatusMessage tone="info">{refusalText(t, opened.value)}</StatusMessage>
            <Onward />
          </div>
        )
      ) : null}
    </AuthCardPage>
  );
}

function refusalText(t: TFunction, refusal: Refusal): string {
  if ("lockedForMinutes" in refusal) return t("joinLink.tooManyTries", { count: refusal.lockedForMinutes });
  if ("joinRefused" in refusal) return t(`joinLink.${refusal.joinRefused}`);
  const notWorking = refusal.notWorking;
  return t(
    notWorking === "noSecret" || notWorking === "doesNotWork"
      ? `joinLink.${notWorking}`
      : `joinLink.notActive.${notWorking}`,
  );
}

/** A refused join's reason, `alreadyIn` for a person in the group already, or `null` for a failure the page does not word itself. */
function joinRefusalOf(error: UiError): Refusal | "alreadyIn" | null {
  const lockedForMinutes = lockOf(error);
  if (lockedForMinutes !== null) return { lockedForMinutes };
  if (error.kind !== "problem") return null;
  const { code, details } = error.problem;
  if (code === "resource_not_found") return { notWorking: "doesNotWork" };
  if (code === "illegal_state_transition") {
    // A link that ended meanwhile says how.
    const state = details["state"];
    return { notWorking: state === "expired" || state === "used_up" ? state : "revoked" };
  }
  if (code === "resource_already_exists")
    return details["reason"] === "used_before" ? { joinRefused: "usedBefore" } : "alreadyIn";
  return null;
}

/** The way on from a link that admits nobody: into the app, or to sign in. */
function Onward() {
  const { t } = useTranslation();
  const { session } = useSession();
  return sessionAllowsAppAccess(session) ? (
    <ButtonLink to={appPaths.projects()} variant="primary">
      {t("joinLink.toProjects")}
    </ButtonLink>
  ) : (
    <ButtonLink to={appPaths.login()} variant="primary">
      {t("joinLink.signIn")}
    </ButtonLink>
  );
}

function Offer({ secret, offer }: { secret: string; offer: JoinLinkOffer }) {
  const { t, i18n } = useTranslation();
  const group = offer.groupSystem === null ? offer.groupName : systemGroupName(t, offer.groupSystem);
  const navigate = useNavigate();
  const { session } = useSession();
  const signedIn = session.status === "signedIn" && sessionAllowsAppAccess(session);
  const { state, submit } = useSubmission();
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const [inGroup, setInGroup] = useState<InGroup | null>(null);
  const [busy, setBusy] = useState(false);

  const join = () => {
    submit(async () => {
      try {
        await retryWhileBusy(() => joinThroughLink(secret), setBusy);
      } catch (caught) {
        // A link that ended meanwhile, an account that used it before, or a person in the group
        // already, is said plainly.
        const refused = joinRefusalOf(toUiError(caught));
        if (refused === null) throw caught;
        if (refused === "alreadyIn") setInGroup("alreadyIn");
        else setRefusal(refused);
        return;
      }
      setInGroup("joined");
    });
  };

  if (inGroup !== null) {
    return (
      <div className="space-y-4 text-sm">
        <StatusMessage tone={inGroup === "joined" ? "success" : "info"}>
          {t(`joinLink.${inGroup}`, { group, project: offer.projectName })}
        </StatusMessage>
        {/* The project's own address (Q-37): it opens there, whatever project was worked in last. */}
        <AppButton
          variant="primary"
          onClick={() => {
            void navigate(placeAddress(offer.projectId, HOME_PATH));
          }}
        >
          {t("joinLink.open", { project: offer.projectName })}
        </AppButton>
      </div>
    );
  }

  return (
    <div className="space-y-4 text-sm">
      <p>{t("joinLink.offer", { project: offer.projectName, group })}</p>
      <HeldPermissions
        lead={t("joinLink.gives")}
        permissions={offer.holding.permissions}
        curatedKinds={offer.holding.curatedKinds}
      />
      <p className="app-text-muted">
        {offer.madeBy === "" ? null : `${t("joinLink.madeBy", { name: offer.madeBy })} `}
        {t("joinLink.holdsUntil", { at: formatDateTime(offer.expiresAt, i18n.language) })}
      </p>
      {refusal !== null ? <StatusMessage tone="info">{refusalText(t, refusal)}</StatusMessage> : null}
      {busy ? <StatusMessage tone="info">{t("joinLink.busy")}</StatusMessage> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
      {signedIn ? (
        refusal === null ? (
          <AppButton variant="primary" disabled={state.status === "submitting"} onClick={join}>
            {state.status === "submitting" ? t("login.pleaseWait") : t("joinLink.join", { group })}
          </AppButton>
        ) : (
          <Onward />
        )
      ) : (
        <SignedOut secret={secret} />
      )}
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
      <AppButton variant="primary" onClick={signIn}>
        {t("joinLink.signInToJoin")}
      </AppButton>
      {registration.status === "loaded" && registration.value.selfRegistration !== "off" ? (
        <p className="app-text-muted">
          {t("joinLink.newHere")}{" "}
          <button type="button" onClick={register} className="app-link underline">
            {t("login.register")}
          </button>
        </p>
      ) : null}
    </div>
  );
}
