import { useCallback, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { listProjectPeople } from "../../../api/access/accessApi";
import { changeRoundPeople, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSignedInUserId } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import Section from "../../../ui/forms/Section";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { roundPeopleChange, type PeopleEdit } from "./peopleEdit";

interface RoundPeopleProps {
  readonly round: ReadingRound;
  /** A document's name, by its index in the round, as the documents list names it. */
  readonly documentName: (index: number) => ReactNode;
  readonly onChanged: () => void;
}

/**
 * Who takes part, for a lead (the owner, 18 Dec: "Add also the flexibility features"; issue #288): the leads, and each
 * reader with the documents they read. A person added as a reader reads every document; their fold narrows it. Each
 * change is saved at once. Readers stay as they are once the round is closed; leads can still change. A lead who
 * removes themselves hands the round over and leaves its page, as after deleting it.
 */
export default function RoundPeople({ round, documentName, onChanged }: RoundPeopleProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listProjectPeople(round.projectId, signal), [round.projectId]);
  const { state, reload } = useLoad(load);
  const submission = useSubmission();
  const me = useSignedInUserId() ?? "";
  const navigate = useNavigate();
  const [unfolded, setUnfolded] = useState<string | null>(null);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const names = new Map(state.value.map((person) => [person.userId, person.displayName]));
  const nameOf = (userId: string) => names.get(userId) ?? t("data.readingRounds.formerMember");
  const free = state.value.filter((person) => person.active && !round.leads.includes(person.userId) && !round.annotators.includes(person.userId));
  const change = (edit: PeopleEdit) => {
    const { leads, readers } = roundPeopleChange(round, edit);
    submission.submit(async () => {
      await changeRoundPeople(round.roundId, leads, readers);
      if (leads.includes(me)) onChanged();
      else void navigate(appPaths.sources(), { replace: true });
    });
  };
  const busy = submission.state.status === "submitting";
  const adding = (label: string, onPick: (userId: string) => void) => free.length === 0 ? null : (
    <Field label={label}>
      {(control) => (
        <select {...control} className={FORM_CONTROL_CLASS} value="" disabled={busy} onChange={(event) => { onPick(event.target.value); }}>
          <option value="" disabled>{t("data.readingRounds.people.choosePerson")}</option>
          {free.map((person) => <option key={person.userId} value={person.userId}>{person.displayName}</option>)}
        </select>
      )}
    </Field>
  );
  return (
    <div className="space-y-4">
      <Section title={t("data.readingRounds.people.leads")} hint={t("data.readingRounds.people.leadsHint")}>
        <ul className="space-y-1 text-sm">
          {round.leads.map((lead) => (
            <li key={lead} className="flex flex-wrap items-center justify-between gap-2">
              <span>{nameOf(lead)}</span>
              {round.leads.length > 1 ? <AppButton size="xs" variant="ghost" disabled={busy} onClick={() => { change({ kind: "removeLead", userId: lead }); }}>{t("data.readingRounds.remove")}</AppButton> : null}
            </li>
          ))}
        </ul>
        {adding(t("data.readingRounds.people.addLead"), (userId) => { change({ kind: "addLead", userId }); })}
      </Section>
      <Section title={t("data.readingRounds.opening.readers")} hint={t(round.open ? "data.readingRounds.people.readersHint" : "data.readingRounds.people.readersClosed")}>
        <ul className="space-y-2">
          {round.annotators.map((reader) => {
            const reading = round.documents.flatMap((document, index) => (document.readers.includes(reader) ? [index] : []));
            return (
              <li key={reader}>
                <ExpandableSection title={`${nameOf(reader)}: ${t("data.readingRounds.people.reads", { count: reading.length, total: round.documents.length })}`}
                  expanded={unfolded === reader} onToggle={() => { setUnfolded(unfolded === reader ? null : reader); }}
                  headerActions={round.open ? <AppButton size="xs" variant="ghost" disabled={busy} onClick={() => { change({ kind: "removeReader", userId: reader }); }}>{t("data.readingRounds.remove")}</AppButton> : undefined}>
                  <FieldGroup legend={t("data.readingRounds.documents")} legendHidden disabled={busy || !round.open}>
                    {round.documents.map((document, index) => (
                      <OptionLabel key={`${document.document}-${String(index)}`} size="small">
                        <input type="checkbox" checked={reading.includes(index)} onChange={(event) => { change({ kind: "setReads", userId: reader, document: index, reads: event.target.checked }); }} />
                        <span>{documentName(index)}</span>
                      </OptionLabel>
                    ))}
                  </FieldGroup>
                </ExpandableSection>
              </li>
            );
          })}
        </ul>
        {round.open ? adding(t("data.readingRounds.people.addReader"), (userId) => { change({ kind: "addReader", userId }); }) : null}
      </Section>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </div>
  );
}
