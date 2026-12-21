import { useCallback, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { readRegistrationStatus, requestEmailVerification, requestPasswordReset } from "../../api/accountsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadStatus from "../../ui/feedback/LoadStatus";
import StatusMessage from "../../ui/feedback/StatusMessage";
import Field from "../../ui/forms/Field";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";

/** What a new link is for: confirming an address, or choosing a new password. */
export type EmailLinkPurpose = "verification" | "passwordReset";

const REQUEST_OF: Record<EmailLinkPurpose, (email: string) => Promise<void>> = {
  verification: requestEmailVerification,
  passwordReset: requestPasswordReset,
};

/**
 * The way to a new email link from any account page (#335): sends it to the address the page
 * knows, or asks for one. The server answers alike for every address (Q-36), so this says only
 * that a link is on its way if the address waits for one. Where the server sends no mail, it
 * says that no link can be sent and offers nothing.
 */
export default function EmailLinkRequest({ purpose, email }: { purpose: EmailLinkPurpose; email?: string }) {
  const { t } = useTranslation();
  const loadStatus = useCallback((signal: AbortSignal) => readRegistrationStatus(signal), []);
  const { state: status, reload } = useLoad(loadStatus);
  const { state, submit } = useSubmission();
  const [typed, setTyped] = useState("");
  // The address the last request was for: its answer shows only while that address is the one shown.
  const [askedFor, setAskedFor] = useState<string | null>(null);

  if (status.status !== "loaded") {
    return <LoadStatus state={status} loadingLabel={t("common.loading")} onRetry={reload} />;
  }
  if (!status.value.emailDelivery) {
    return <StatusMessage tone="info">{t("emailLink.noDelivery")}</StatusMessage>;
  }
  const send = (address: string) => {
    setAskedFor(address);
    submit(() => REQUEST_OF[purpose](address));
  };
  const answered = askedFor === (email ?? typed);
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    send(typed);
  };

  return (
    <div className="space-y-3">
      {email === undefined ? (
        <form onSubmit={handleSubmit}>
          <Field id="email-link-address" label={t("emailLink.address")}>
            {(control) => (
              <input
                {...control}
                type="email"
                className={`mb-3 ${FORM_CONTROL_CLASS}`}
                value={typed}
                onChange={(event) => {
                  setTyped(event.target.value);
                }}
                autoComplete="email"
                required
              />
            )}
          </Field>
          <AppButton type="submit" disabled={state.status === "submitting"} className="w-full" variant="primary">
            {state.status === "submitting" ? t("login.pleaseWait") : t(`emailLink.send.${purpose}`)}
          </AppButton>
        </form>
      ) : (
        <AppButton
          type="button"
          size="sm"
          disabled={state.status === "submitting"}
          onClick={() => {
            send(email);
          }}
        >
          {t("emailLink.resend")}
        </AppButton>
      )}
      {answered && state.status === "succeeded" ? (
        <StatusMessage tone="success">{t("emailLink.sent")}</StatusMessage>
      ) : null}
      {answered && state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
    </div>
  );
}
