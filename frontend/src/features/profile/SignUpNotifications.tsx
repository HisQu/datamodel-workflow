import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readSignUpNotifications, setSignUpNotifications } from "../../api/accountNotificationApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import OptionLabel from "../../ui/forms/OptionLabel";

export default function SignUpNotifications() {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readSignUpNotifications(signal), []);
  const { state, reload } = useLoad(load);
  const submission = useSubmission();
  return (
    <div className="mt-4">
      {state.status === "loaded" ? (
        <OptionLabel>
          <input type="checkbox" checked={state.value} disabled={submission.state.status === "submitting"}
            onChange={(event) => {
              const enabled = event.target.checked;
              submission.submit(async () => { await setSignUpNotifications(enabled); reload(); });
            }} />
          {t("profile.notifySignUps")}
        </OptionLabel>
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} onRetry={reload} /> : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} /> : null}
    </div>
  );
}
