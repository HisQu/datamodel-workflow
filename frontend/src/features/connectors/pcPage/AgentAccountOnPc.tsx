import { useState } from "react";
import { useTranslation } from "react-i18next";
import { startAgentSignOut, type AgentSignOutAction, type AgentSignOutOutcome } from "../../../api/connectorsApi";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";
import AppButton from "../../../ui/buttons/AppButton";
import ConfirmAction from "../../../ui/overlays/ConfirmAction";
import { useFollowPc } from "./followPc";

/** The connector's answer, or that it went offline before it could give one. */
type Answer = Exclude<AgentSignOutOutcome, "own_login"> | "offline";

/** What each answer tells the person, under `connectors.pcPage.answers`. */
const ANSWER_KEYS: Readonly<Record<Answer, string>> = {
  started: "signOutStarted",
  busy: "signOutBusy",
  not_available: "signOutNotAvailable",
  no_answer: "noAnswer",
  update_needed: "signOutUpdateNeeded",
  offline: "offline",
};

interface AgentAccountOnPcProps {
  readonly connectorId: string;
  /** The PC's name, as its connector reports it. */
  readonly pc: string;
  readonly agentId: string;
  /** The agent's own name. */
  readonly agentName: string;
}

/**
 * Signing a signed-in agent out on one PC, or changing its account there (IM-CONNECTORS, 30
 * Nov: "i need to be able to logout of my account and login to another"), from the web app,
 * with no console and no tray. The server asks that PC's connector; the agent signs itself out
 * there, and for a change its own login then opens in that PC's browser. An agent on the
 * person's own login is signed out only after this says so (`own_login`). The card follows the
 * PC's report, as after a sign-in (F161).
 */
export default function AgentAccountOnPc({ connectorId, pc, agentId, agentName }: AgentAccountOnPcProps) {
  const { t } = useTranslation();
  const { follow: followPc } = useFollowPc();
  const [asking, setAsking] = useState<AgentSignOutAction | null>(null);
  const [ownLogin, setOwnLogin] = useState<AgentSignOutAction | null>(null);
  const [answer, setAnswer] = useState<{ readonly action: AgentSignOutAction; readonly answer: Answer } | null>(null);
  const names = { pc, agent: agentName };

  const signOut = async (action: AgentSignOutAction, acceptOwnLogin: boolean) => {
    setAnswer(null);
    let outcome: AgentSignOutOutcome | "offline";
    try {
      outcome = await startAgentSignOut(connectorId, agentId, action, acceptOwnLogin);
    } catch (caught) {
      if (!isProblemWithCode(toUiError(caught), "connector_offline")) throw caught;
      outcome = "offline";
    }
    if (outcome === "own_login") {
      setOwnLogin(action);
      return;
    }
    setAnswer({ action, answer: outcome });
    if (outcome === "started") followPc();
  };

  const answerText =
    answer === null
      ? null
      : answer.answer === "started" && answer.action === "change_account"
        ? t("connectors.pcPage.answers.changeAccountStarted", names)
        : t(`connectors.pcPage.answers.${ANSWER_KEYS[answer.answer]}`, names);
  // A ready agent needs neither: both stay quiet, and the change says what it does, as a step stopped by its account's
  // limit offers it (#274; `RouteNotReady`), since DMW can't yet name the account signed in.
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap gap-2">
        <AppButton
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => {
            setAsking("change_account");
          }}
        >
          {t("connectors.providers.signInAnotherOn", { pc })}
        </AppButton>
        <AppButton
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => {
            setAsking("sign_out");
          }}
        >
          {t("connectors.providers.signOutOn", { pc })}
        </AppButton>
      </div>
      <p role="status" aria-live="polite" className="app-text text-xs">
        {answerText}
      </p>
      {asking === null ? null : (
        <ConfirmAction
          title={t(
            asking === "change_account" ? "connectors.signOut.changeTitle" : "connectors.signOut.signOutTitle",
            names,
          )}
          confirmLabel={t(asking === "change_account" ? "connectors.signOut.change" : "connectors.signOut.signOut")}
          tone={asking === "change_account" ? "primary" : "danger"}
          onConfirm={() => signOut(asking, false)}
          onClose={() => {
            setAsking(null);
          }}
        >
          <p>
            {t(
              asking === "change_account"
                ? "connectors.signOut.changeExplanation"
                : "connectors.signOut.signOutExplanation",
              names,
            )}
          </p>
        </ConfirmAction>
      )}
      {ownLogin === null ? null : (
        <ConfirmAction
          title={t("connectors.signOut.ownLoginTitle", names)}
          confirmLabel={t("connectors.signOut.anyway")}
          tone="danger"
          onConfirm={() => signOut(ownLogin, true)}
          onClose={() => {
            setOwnLogin(null);
          }}
        >
          <p>{t("connectors.signOut.ownLoginExplanation", names)}</p>
        </ConfirmAction>
      )}
    </div>
  );
}
