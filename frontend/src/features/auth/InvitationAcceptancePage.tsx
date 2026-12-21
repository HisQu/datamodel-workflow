import { useCallback, useEffect, useRef, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { acceptInvitation, type AccountWait } from "../../api/accountsApi";
import { previewInvitation, type InvitationPreview } from "../../api/invitationsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { isProblemWithCode, toUiError, type UiError } from "../../errors/uiError";
import { HeldPermissions, systemGroupName } from "../access";
import { useSession } from "../../session/sessionContext";
import { useLoad } from "../../shared/loading/useLoad";
import { appPaths } from "../../shared/routing/appPaths";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";
import EmailLinkRequest from "./EmailLinkRequest";
import NewPasswordFields from "./NewPasswordFields";
import Field from "../../ui/forms/Field";

/** The token may come in the fragment, `/invitation#token=…`, which browsers never send to a server. */
const TOKEN_FRAGMENT_PARAMETER = "token";

function tokenFromFragment(hash: string): string {
  return new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash).get(TOKEN_FRAGMENT_PARAMETER) ?? "";
}

/**
 * `/invitation`: accept an invitation. With the link's token it first says who invited the
 * person and what they get (F133); a token typed in is checked on accepting. Accepting creates
 * the account and puts it into the invitation's groups at once, with no approval (GS-7). An
 * account that waits for nothing is signed in at once (#335); otherwise the page says what it
 * still waits for, as the server says. The inviter passes the link on.
 */
export default function InvitationAcceptancePage() {
  const location = useLocation();
  const linkToken = tokenFromFragment(location.hash);
  // Another invitation's link opened in the same tab starts afresh: its offer, its acceptance.
  return <InvitationAcceptance key={linkToken} linkToken={linkToken} />;
}

function InvitationAcceptance({ linkToken }: { linkToken: string }) {
  const { t } = useTranslation();
  const loadLink = useCallback(
    (signal: AbortSignal) => (linkToken === "" ? Promise.resolve(null) : previewInvitation(linkToken, signal)),
    [linkToken],
  );
  const { state: link, reload } = useLoad(loadLink);
  const [accepted, setAccepted] = useState<Accepted | null>(null);

  return (
    <AuthCardPage title={t("invitation.title")}>
      {accepted !== null ? (
        <AcceptedMessage accepted={accepted} />
      ) : (
        <>
          {link.status === "failed" && isProblemWithCode(link.error, "resource_not_found") ? (
            <StatusMessage tone="error" className="mb-4">
              {t("invitation.linkNotFound")}
            </StatusMessage>
          ) : (
            <LoadStatus state={link} loadingLabel={t("common.loading")} onRetry={reload} />
          )}
          {link.status === "loaded" ? (
            link.value !== null && link.value.state !== "pending" ? (
              <StatusMessage tone="info" className="mb-4">
                {t(`invitation.notPending.${link.value.state}`)}
              </StatusMessage>
            ) : (
              <>
                {link.value?.preview ? <OfferSummary offer={link.value.preview} /> : null}
                <AcceptanceForm linkToken={linkToken} onAccepted={setAccepted} />
              </>
            )
          ) : null}
        </>
      )}
      <BackToSignInLink />
    </AuthCardPage>
  );
}

function OfferSummary({ offer }: { offer: InvitationPreview }) {
  const { t } = useTranslation();
  const { holding } = offer;
  // What they get, as the server works it out: the groups they join, an administrator's the
  // installation's Administrators first (GS-7), then what those let them do there and curate, a
  // line each by the permissions' full names, as a join link's page says it.
  const joins =
    offer.accountRole === "administrator" ? [systemGroupName(t, "administrators"), ...offer.joins] : offer.joins;
  return (
    <div className="mb-4 space-y-1 text-sm">
      <p>
        {offer.projectName === null
          ? t("invitation.offer", { name: offer.invitedBy })
          : t("invitation.offerProject", { name: offer.invitedBy, project: offer.projectName })}
      </p>
      {joins.length === 0 ? null : <p>{t("invitation.join", { groups: joins.join(", ") })}</p>}
      {holding === null ? null : (
        <HeldPermissions
          lead={t("invitation.may")}
          permissions={holding.permissions}
          curatedKinds={holding.curatedKinds}
        />
      )}
      <p className="app-text-muted">{t("invitation.forEmail", { email: offer.email })}</p>
    </div>
  );
}

/** An accepted invitation the page stays on: its account waits, or signing it in failed. */
interface Accepted {
  readonly email: string;
  readonly waitsFor: AccountWait | null;
  readonly signInError: UiError | null;
}

function AcceptedMessage({ accepted: { email, waitsFor, signInError } }: { accepted: Accepted }) {
  const { t } = useTranslation();
  return (
    <div className="mb-4 space-y-3">
      <StatusMessage tone="success">
        {waitsFor === null ? t("invitation.ready") : t(`waitingApproval.waitsFor.${waitsFor}`)}
      </StatusMessage>
      {signInError === null ? null : <ErrorNotice error={signInError} />}
      {waitsFor === "confirm_email" || waitsFor === "confirm_email_then_approval" ? (
        <EmailLinkRequest purpose="verification" email={email} />
      ) : null}
    </div>
  );
}

function AcceptanceForm({ linkToken, onAccepted }: { linkToken: string; onAccepted: (accepted: Accepted) => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { session, signIn } = useSession();
  const { state, submit } = useSubmission();
  // Read when the answer comes: a tab that holds a session by then keeps it (review B1).
  const sessionStatus = useRef(session.status);
  useEffect(() => {
    sessionStatus.current = session.status;
  }, [session.status]);
  const [typedToken, setTypedToken] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [mismatch, setMismatch] = useState(false);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (password !== confirmation) {
      setMismatch(true);
      return;
    }
    setMismatch(false);
    submit(async (unmounted) => {
      const left = (): boolean => unmounted.aborted;
      const { email, waitsFor } = await acceptInvitation({
        acceptanceToken: (linkToken === "" ? typedToken : linkToken).trim(),
        displayName,
        password,
      });
      setPassword("");
      setConfirmation("");
      // A person who left the form (back to sign-in, another invitation's link) is not signed in or sent on.
      if (left()) return;
      const signedOut = sessionStatus.current === "signedOut" || sessionStatus.current === "expired";
      if (waitsFor === null && signedOut) {
        // The password typed here goes to this one sign-in and nowhere else; where a fresh
        // session goes next is the sign-in page's decision (the first sign-in's guide, OB-5).
        // A tab that holds a session is not switched to another account here.
        try {
          await signIn({ email, password });
        } catch (caught) {
          onAccepted({ email, waitsFor, signInError: toUiError(caught) });
          return;
        }
        if (left()) return;
        await navigate(appPaths.login(), { replace: true });
        return;
      }
      onAccepted({ email, waitsFor, signInError: null });
    });
  };

  return (
    <form onSubmit={handleSubmit}>
      <fieldset disabled={state.status === "submitting"}>
        {linkToken === "" ? (
          <Field id="invitation-token" label={t("invitation.token")}>
            {(control) => (
              <input
                {...control}
                type="password"
                className={`mb-3 ${FORM_CONTROL_CLASS}`}
                value={typedToken}
                onChange={(event) => {
                  setTypedToken(event.target.value);
                }}
                autoComplete="off"
                required
              />
            )}
          </Field>
        ) : null}
        <Field id="invitation-name" label={t("newAccount.displayName")}>
          {(control) => (
            <input
              {...control}
              className={`mb-3 ${FORM_CONTROL_CLASS}`}
              value={displayName}
              onChange={(event) => {
                setDisplayName(event.target.value);
              }}
              autoComplete="name"
              required
            />
          )}
        </Field>
        <NewPasswordFields
          idPrefix="invitation"
          password={password}
          confirmation={confirmation}
          onPasswordChange={setPassword}
          onConfirmationChange={setConfirmation}
        />
        {mismatch ? (
          <StatusMessage tone="error" className="mb-3">
            {t("newAccount.passwordMismatch")}
          </StatusMessage>
        ) : null}
        {state.status === "failed" && isProblemWithCode(state.error, "resource_not_found") ? (
          <StatusMessage tone="error" className="mb-3">
            {linkToken === "" ? t("invitation.tokenNotFound") : t("invitation.linkNotFound")}
          </StatusMessage>
        ) : state.status === "failed" ? (
          <ErrorNotice error={state.error} className="mb-3" />
        ) : null}
        <AppButton type="submit" className="w-full" variant="primary">
          {state.status === "submitting" ? t("login.pleaseWait") : t("invitation.submit")}
        </AppButton>
      </fieldset>
    </form>
  );
}
