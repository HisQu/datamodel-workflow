import { useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import { termsOf } from "./grantRules";
import { GRANT_KINDS, issueGrant, type Account, type GrantKind } from "./serverKeysApi";
import Field from "../../ui/forms/Field";
import OptionLabel from "../../ui/forms/OptionLabel";

interface GrantFormProps {
  readonly accounts: readonly Account[];
  readonly routes: readonly string[];
  readonly onIssued: () => void;
}

/**
 * Grant a user key use. A trial gets the configured budget and expiry where none is given,
 * and reaches only keys that allow trials.
 */
export default function GrantForm({ accounts, routes, onIssued }: GrantFormProps) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const [userId, setUserId] = useState("");
  const [kind, setKind] = useState<GrantKind>("standard");
  const [calls, setCalls] = useState("");
  const [tokens, setTokens] = useState("");
  const [expires, setExpires] = useState("");
  const [chosen, setChosen] = useState<readonly string[] | null>(null);

  const toggle = (route: string, on: boolean) => {
    const current = chosen ?? [];
    setChosen(on ? [...current, route] : current.filter((item) => item !== route));
  };

  return (
    <form
      className={FORM_CARD_TIGHT_CLASS}
      onSubmit={(event) => {
        event.preventDefault();
        submit(async () => {
          await issueGrant(kind === "pool" ? null : userId, kind, termsOf({ calls, tokens, expires, chosen }));
          setUserId("");
          onIssued();
        });
      }}
    >
      <p className="text-sm font-semibold">{t("serverKeys.issueGrant")}</p>
      <Field label={t("serverKeys.user")} hidden={kind === "pool"}>
        {(control) => (
          <select {...control} className={FORM_SELECT_CLASS} required={kind !== "pool"} value={userId} onChange={(event) => { setUserId(event.target.value); }}>
            <option value="">{t("serverKeys.chooseUser")}</option>
            {accounts.map((account) => (
              <option key={account.userId} value={account.userId}>
                {account.displayName} ({account.email})
              </option>
            ))}
          </select>
        )}
      </Field>
      <Field label={t("serverKeys.kind")}>
        {(control) => (
          <select {...control} className={FORM_SELECT_CLASS} value={kind} onChange={(event) => { setKind(event.target.value as GrantKind); }}>
            {GRANT_KINDS.map((option) => (
              <option key={option} value={option}>
                {t(`serverKeys.kinds.${option}`)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={t("serverKeys.budgetCalls")}>
          {(control) => (
            <input {...control} className={FORM_CONTROL_CLASS} type="number" min={1} value={calls} onChange={(event) => { setCalls(event.target.value); }} />
          )}
        </Field>
        <Field label={t("serverKeys.budgetTokens")}>
          {(control) => (
            <input {...control} className={FORM_CONTROL_CLASS} type="number" min={1} value={tokens} onChange={(event) => { setTokens(event.target.value); }} />
          )}
        </Field>
        <Field label={t("serverKeys.expires")}>
          {(control) => (
            <input {...control} className={FORM_CONTROL_CLASS} type="date" value={expires} onChange={(event) => { setExpires(event.target.value); }} />
          )}
        </Field>
      </div>
      <fieldset className="space-y-1">
        <OptionLabel>
          <input type="checkbox" checked={chosen === null} onChange={(event) => { setChosen(event.target.checked ? null : []); }} />
          {t("serverKeys.allRoutes")}
        </OptionLabel>
        {chosen !== null
          ? routes.map((route) => (
              <OptionLabel key={route}>
                <input type="checkbox" checked={chosen.includes(route)} onChange={(event) => { toggle(route, event.target.checked); }} />
                {route}
              </OptionLabel>
            ))
          : null}
      </fieldset>
      <p className={FORM_HELP_TEXT_CLASS}>{t(`serverKeys.kindHelp.${kind}`)}</p>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" size="sm" variant="primary" disabled={state.status === "submitting" || (kind !== "pool" && userId === "")}>
        {t("serverKeys.issueGrant")}
      </AppButton>
    </form>
  );
}
