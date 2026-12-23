import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AccessList } from "../../../api/access/accessModel";
import { joinLinkAddress, makeJoinLink, type IssuedJoinLink } from "../../../api/joinLinksApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import ModalShell from "../../../ui/overlays/ModalShell";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import StartsElsewhere from "../invitations/StartsElsewhere";
import { useGivableGroups } from "../invitations/useGivableGroups";
import HeldPermissions from "../list/HeldPermissions";
import { curatedKinds, permissionsOf } from "../model/grantSets";
import type { GroupNamer } from "../model/groupNames";
import { defaultGroupForNewMembers } from "../model/newMembers";

/** How long a new link holds, in days, as Discord's invite links offer (the server allows 90 at most). */
const LIFETIMES_IN_DAYS = [1, 7, 30, 90] as const;
/** How many people it admits at most. */
const USE_LIMITS = [1, 5, 10, 25, 50, 100] as const;

interface NewJoinLinkDialogProps {
  projectId: string;
  /** The project's list, for its groups' order, names and what each gives. */
  list: AccessList;
  namer: GroupNamer;
  /** The group it starts at where the user may give it: the project's new-member group, or the group it is made from. */
  preset: string | undefined;
  /** A link was made, for a list of links to read again. */
  onMade?: () => void;
  onClose: () => void;
}

/**
 * Makes a join link into one of the project's groups the user may give (the same choice an
 * invitation offers, GS-7), until when and for how many people; then shows it once to copy.
 * It starts at `preset` (IM-PROJECTS Permissions, F133; Johannes, 17 Nov: "you create them from
 * within a group most of the times"), else the least powerful group offered, and says what joining through it gives, by the permissions' full names.
 * The issued link says apart the group it joins, how many people it admits and when the link
 * expires: the membership itself does not end then.
 */
export default function NewJoinLinkDialog({ projectId, list, namer, preset, onMade, onClose }: NewJoinLinkDialogProps) {
  const { t, i18n } = useTranslation();
  const formId = useId();
  // A link joins one of the groups an invitation into the project may carry.
  const { state: groups, reload } = useGivableGroups(projectId, list);
  const [groupId, setGroupId] = useState("");
  const [days, setDays] = useState<number>(7);
  const [uses, setUses] = useState<number>(25);
  const [issued, setIssued] = useState<IssuedJoinLink | null>(null);
  const { state, submit } = useSubmission();
  const pending = state.status === "submitting";
  const offered = groups.status === "loaded" ? groups.value : [];
  const chosenGroup = offered.find((group) => group.groupId === groupId) ?? defaultGroupForNewMembers(offered, preset);
  const chosen = chosenGroup?.groupId ?? "";

  const make = () => {
    if (chosen === "") return;
    submit(async () => {
      setIssued(await makeJoinLink({ projectId, groupId: chosen, lifetimeHours: days * 24, maximumUses: uses }));
      onMade?.();
    });
  };

  return (
    <ModalShell
      title={t("access.joinLinks.new")}
      onClose={onClose}
      closeDisabled={pending}
      size="md"
      zIndexClassName="z-[60]"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" disabled={pending} onClick={onClose}>
            {t(issued === null ? "common.cancel" : "common.close")}
          </AppButton>
          {issued === null ? (
            <AppButton type="submit" form={formId} variant="primary" size="sm" disabled={pending || chosen === ""}>
              {t("access.joinLinks.make")}
            </AppButton>
          ) : null}
        </div>
      }
    >
      {issued !== null ? (
        <IssuedLink
          issued={issued}
          groupName={namer.name(issued.link.groupId, issued.link.groupName)}
          language={i18n.language}
        />
      ) : (
        <form
          id={formId}
          className="space-y-3 text-sm"
          onSubmit={(event) => {
            event.preventDefault();
            make();
          }}
        >
          {groups.status !== "loaded" ? (
            <LoadStatus state={groups} loadingLabel={t("common.loading")} onRetry={reload} compact={true} />
          ) : groups.value.length === 0 ? (
            <EmptyState>{t("access.joinLinks.noGroups")}</EmptyState>
          ) : (
            <Field label={t("access.joinLinks.group")}>
              {(control) => (
                <select
                  {...control}
                  className={FORM_SELECT_CLASS}
                  value={chosen}
                  disabled={pending}
                  onChange={(event) => {
                    setGroupId(event.target.value);
                  }}
                >
                  {groups.value.map((group) => (
                    <option key={group.groupId} value={group.groupId}>
                      {namer.name(group.groupId)}
                    </option>
                  ))}
                </select>
              )}
            </Field>
          )}
          {/* While the start stands, why it is not the group asked for (walk 5 of 17 Nov). */}
          {groupId === "" ? <StartsElsewhere asked={preset} offered={offered} namer={namer} /> : null}
          {chosenGroup === undefined ? null : (
            <HeldPermissions
              lead={t("access.joinLinks.gives")}
              permissions={permissionsOf(chosenGroup.effective).filter((permission) => permission !== "curate")}
              curatedKinds={curatedKinds(chosenGroup.effective, list.itemKinds)}
            />
          )}
          <Field label={t("access.joinLinks.holdsFor")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={days}
                disabled={pending}
                onChange={(event) => {
                  setDays(Number(event.target.value));
                }}
              >
                {LIFETIMES_IN_DAYS.map((value) => (
                  <option key={value} value={value}>
                    {t("access.joinLinks.days", { count: value })}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label={t("access.joinLinks.admits")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={uses}
                disabled={pending}
                onChange={(event) => {
                  setUses(Number(event.target.value));
                }}
              >
                {USE_LIMITS.map((value) => (
                  <option key={value} value={value}>
                    {t("access.joinLinks.people", { count: value })}
                  </option>
                ))}
              </select>
            )}
          </Field>
          {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
        </form>
      )}
    </ModalShell>
  );
}

function IssuedLink({ issued, groupName, language }: { issued: IssuedJoinLink; groupName: string; language: string }) {
  const { t } = useTranslation();
  const address = joinLinkAddress(issued.secret, window.location.origin);
  return (
    <div className="app-card-muted space-y-2 p-3 text-sm" role="status">
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
        <dt className="app-text-muted">{t("access.joinLinks.group")}</dt>
        <dd>{groupName}</dd>
        <dt className="app-text-muted">{t("access.joinLinks.admits")}</dt>
        <dd>{t("access.joinLinks.people", { count: issued.link.maximumUses })}</dd>
        <dt className="app-text-muted">{t("access.joinLinks.expires")}</dt>
        <dd>{formatDateTime(issued.link.expiresAt, language)}</dd>
      </dl>
      <div className="flex items-center gap-2">
        <input
          className={FORM_CONTROL_CLASS}
          value={address}
          readOnly
          aria-label={t("access.joinLinks.address")}
          onFocus={(event) => {
            event.target.select();
          }}
        />
        <CopyReference value={address} label={t("access.joinLinks.copy")} />
      </div>
      <p className={FORM_HELP_TEXT_CLASS}>{t("access.joinLinks.shownOnce")}</p>
    </div>
  );
}
