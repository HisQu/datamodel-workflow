import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { AccessPerson } from "../../../api/access/accessModel";
import { changeRoundPeople, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import EmptyState from "../../../ui/feedback/EmptyState";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import Section from "../../../ui/forms/Section";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { roundPeopleChange, type PeopleEdit } from "./peopleEdit";

interface RoundPeopleProps {
  readonly round: ReadingRound;
  /** The project's people, to choose from. */
  readonly people: readonly AccessPerson[];
  readonly nameOf: (userId: string) => string;
  /** A document's name, by its index in the round, as the documents list names it. */
  readonly documentName: (index: number) => ReactNode;
  readonly onChanged: () => void;
}

/**
 * Who takes part, for a lead (the owner, 18 Dec: "Add also the flexibility features"; issue #288; 19 Dec: "multiple and
 * no restrictions"): the leads, and each
 * reader with the documents they read. A person added as a reader reads every document; their fold narrows it. Each
 * change is saved at once, open or closed; a person may lead and read. Shown to who holds the project's right to run
 * reading rounds, who alone changes them and keeps the round after removing themselves.
 */
export default function RoundPeople({ round, people, nameOf, documentName, onChanged }: RoundPeopleProps) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const [unfolded, setUnfolded] = useState<string | null>(null);
  const active = people.filter((person) => person.active);
  const notLeading = active.filter((person) => !round.leads.includes(person.userId));
  const notReading = active.filter((person) => !round.annotators.includes(person.userId));
  const change = (edit: PeopleEdit) => {
    const { leads, readers } = roundPeopleChange(round, edit);
    submission.submit(async () => {
      await changeRoundPeople(round.roundId, leads, readers);
      onChanged();
    });
  };
  const busy = submission.state.status === "submitting";
  // Where nobody is left to add, the picker's place says so (a lead is not left wondering where it went).
  const adding = (label: string, free: typeof active, everyone: string, onPick: (userId: string) => void) =>
    free.length === 0 ? (
      <EmptyState size="small">{everyone}</EmptyState>
    ) : (
      <Field label={label}>
        {(control) => (
          <select
            {...control}
            className={FORM_CONTROL_CLASS}
            value=""
            disabled={busy}
            onChange={(event) => {
              onPick(event.target.value);
            }}
          >
            <option value="" disabled>
              {t("data.readingRounds.people.choosePerson")}
            </option>
            {free.map((person) => (
              <option key={person.userId} value={person.userId}>
                {person.displayName}
              </option>
            ))}
          </select>
        )}
      </Field>
    );
  return (
    <div className="space-y-4">
      {round.open ? null : <p className="app-text-muted text-sm">{t("data.readingRounds.people.closed")}</p>}
      <Section title={t("data.readingRounds.people.leads")} hint={t("data.readingRounds.people.leadsHint")}>
        <ul className="space-y-1 text-sm">
          {round.leads.map((lead) => (
            <li key={lead} className="flex flex-wrap items-center justify-between gap-2">
              <span>{nameOf(lead)}</span>
              <AppButton
                size="xs"
                variant="ghost"
                disabled={busy}
                onClick={() => {
                  change({ kind: "removeLead", userId: lead });
                }}
              >
                {t("data.readingRounds.remove")}
              </AppButton>
            </li>
          ))}
        </ul>
        {round.leads.length === 0 ? (
          <EmptyState size="small">{t("data.readingRounds.people.noLead")}</EmptyState>
        ) : null}
        {adding(
          t("data.readingRounds.people.addLead"),
          notLeading,
          t("data.readingRounds.people.everyoneLeads"),
          (userId) => {
            change({ kind: "addLead", userId });
          },
        )}
      </Section>
      <Section title={t("data.readingRounds.opening.readers")} hint={t("data.readingRounds.people.readersHint")}>
        <ul className="space-y-2">
          {round.annotators.map((reader) => {
            const reading = round.documents.flatMap((document, index) =>
              document.readers.includes(reader) ? [index] : [],
            );
            return (
              <li key={reader}>
                <ExpandableSection
                  title={`${nameOf(reader)}: ${t("data.readingRounds.people.reads", { count: reading.length, total: round.documents.length })}`}
                  expanded={unfolded === reader}
                  onToggle={() => {
                    setUnfolded(unfolded === reader ? null : reader);
                  }}
                  headerActions={
                    <AppButton
                      size="xs"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => {
                        change({ kind: "removeReader", userId: reader });
                      }}
                    >
                      {t("data.readingRounds.remove")}
                    </AppButton>
                  }
                >
                  <FieldGroup legend={t("data.readingRounds.documents")} legendHidden disabled={busy}>
                    {round.documents.map((document, index) => (
                      <OptionLabel key={`${document.document}-${String(index)}`} size="small">
                        <input
                          type="checkbox"
                          checked={reading.includes(index)}
                          onChange={(event) => {
                            change({ kind: "setReads", userId: reader, document: index, reads: event.target.checked });
                          }}
                        />
                        <span>{documentName(index)}</span>
                      </OptionLabel>
                    ))}
                  </FieldGroup>
                </ExpandableSection>
              </li>
            );
          })}
        </ul>
        {adding(
          t("data.readingRounds.people.addReader"),
          notReading,
          t("data.readingRounds.people.everyoneReads"),
          (userId) => {
            change({ kind: "addReader", userId });
          },
        )}
      </Section>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
    </div>
  );
}
