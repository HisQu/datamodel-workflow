import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readOntologyTerm, type OntologyModule, type TermDetails, type TermStatement } from "../../../api/content/ontologyApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import DiscussionPanel from "../../discussion/DiscussionPanel";
import ProposeTermEditDialog from "../proposals/ProposeTermEditDialog";
import type { TermEditRequest } from "../proposals/termEditDraft";
import { targetModuleOf } from "../proposals/termPatches";
import { DetailSection, EntityChipList, EntityHeader, type EntityLookup } from "../viewer/detailParts";
import { orderedLabels } from "../viewer/ontologyModel";
import { compactIri } from "../viewer/types";
import TermRestrictionList from "./TermRestrictionList";
import { USUAL_DEFINITION_PREDICATES, USUAL_LABEL_PREDICATES } from "./statementText";
import TermStatementList from "./TermStatementList";
import TermUsageList from "./TermUsageList";
import Chip from "../../../ui/feedback/Chip";
import SourceView from "../../../ui/content/source/SourceView";
import LoadStatus from "../../../ui/feedback/LoadStatus";

interface TermDetailCardProps {
  projectId: string;
  commit: string;
  iri: string;
  /** Whether the version shown is the latest, the one proposals apply to. */
  canPropose: boolean;
  /** Every term IRI of the version, so a new term gets a free IRI. */
  knownIris: readonly string[];
  /** The modules of the version, to name the ones the term is declared in. */
  modules: readonly OntologyModule[];
  lookup: EntityLookup;
}

/** One term at one model version, read from all its modules: what it is, how it relates,
 * where it is used, its Turtle, its discussion, and simple edits proposed for review. */
export default function TermDetailCard({ projectId, commit, iri, canPropose, knownIris, modules, lookup }: TermDetailCardProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readOntologyTerm(projectId, commit, iri, signal), [projectId, commit, iri]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("ontologyViewer.loadingTerm")} loadingClassName="py-10" onRetry={reload} />;
  return (
    <TermDetailsView projectId={projectId} details={state.value} canPropose={canPropose} knownIris={knownIris} modules={modules} lookup={lookup} />
  );
}

interface TermDetailsViewProps extends Omit<TermDetailCardProps, "commit" | "iri"> {
  details: TermDetails;
}

export function TermDetailsView({ projectId, details, canPropose, knownIris, modules, lookup }: TermDetailsViewProps) {
  const { t, i18n } = useTranslation();
  const projects = useProjects();
  const [request, setRequest] = useState<TermEditRequest | null>(null);
  const [proposedIn, setProposedIn] = useState<string | null>(null);
  const { term } = details;
  const name = orderedLabels(term.labels, i18n.language)[0]?.value ?? compactIri(term.iri);
  // What only inherited modules hold, such as the DMW basis's, is read-only here: an edit goes
  // into one of the project's own modules (`targetModuleOf`), statement by statement.
  const ownModules = new Set(modules.filter((module) => module.library === null).map((module) => module.reference));
  const ownTerm = targetModuleOf(details, { kind: "addLabel", text: "", language: null }, ownModules) !== null;
  const ownStatement = (statement: TermStatement) => targetModuleOf(details, { kind: "renameLabel", statement, text: "" }, ownModules) !== null;
  const mayPropose = ownTerm && chosenProjectPermits(projects, "propose_change");
  const proposing = canPropose && mayPropose;
  const isProperty = term.kind === "object_property" || term.kind === "datatype_property" || term.kind === "annotation_property";
  const action = (label: string, next: TermEditRequest) =>
    proposing ? (
      <AppButton
        type="button"
        variant="ghost"
        size="xs"
        onClick={() => {
          setRequest(next);
        }}
      >
        {label}
      </AppButton>
    ) : undefined;

  return (
    <div className="space-y-4">
      <EntityHeader name={name} iri={term.iri} badge={<Chip>{t(`ontologyViewer.termKinds.${term.kind}`)}</Chip>}>
        <p className="app-text-muted flex flex-wrap items-center gap-x-1 text-xs">
          {t("ontologyViewer.declaredIn")}
          {details.declaredIn.map((module) => (
            <span key={module} className="inline-flex items-center">
              <Link className="app-action-link" to={appPaths.item(module)}>
                {modules.find((candidate) => candidate.reference === module)?.name ?? module}
              </Link>
              <CopyReference value={module} label={t("ontologyViewer.copyModule")} />
            </span>
          ))}
        </p>
      </EntityHeader>

      {proposedIn !== null ? (
        <StatusMessage tone="success" title={t("ontologyViewer.proposals.sentTitle")}>
          <Link className="app-action-link" to={appPaths.review(proposedIn)}>
            {t("ontologyViewer.proposals.openReview")}
          </Link>
        </StatusMessage>
      ) : null}
      {!canPropose && mayPropose ? (
        <p className="app-text-muted text-xs">{t("ontologyViewer.proposals.latestOnly")}</p>
      ) : null}

      <DetailSection title={t("ontologyViewer.labels")} actions={action(t("ontologyViewer.proposals.addLabel"), { kind: "addLabel" })}>
        <TermStatementList
          statements={details.labels}
          emptyText={t("ontologyViewer.noLabels")}
          usualPredicates={USUAL_LABEL_PREDICATES}
          editLabel={proposing ? t("ontologyViewer.proposals.rename") : undefined}
          onEdit={(statement) => {
            setRequest({ kind: "renameLabel", statement });
          }}
          isEditable={ownStatement}
        />
      </DetailSection>
      <DetailSection
        title={t("ontologyViewer.definitions")}
        actions={details.definitions.length === 0 ? action(t("ontologyViewer.proposals.addDefinition"), { kind: "editDefinition", statement: null }) : undefined}
      >
        <TermStatementList
          statements={details.definitions}
          emptyText={t("ontologyViewer.noDefinitions")}
          usualPredicates={USUAL_DEFINITION_PREDICATES}
          editLabel={proposing ? t("ontologyViewer.proposals.edit") : undefined}
          onEdit={(statement) => {
            setRequest({ kind: "editDefinition", statement });
          }}
          isEditable={ownStatement}
        />
      </DetailSection>
      {term.kind !== "individual" ? (
        <>
          <DetailSection title={t("ontologyViewer.parents")}>
            <EntityChipList values={term.parents} lookup={lookup} emptyText={t("ontologyViewer.noParents")} />
          </DetailSection>
          <DetailSection
            title={t("ontologyViewer.children")}
            actions={term.kind === "class" ? action(t("ontologyViewer.proposals.addSubclass"), { kind: "addSubclass" }) : undefined}
          >
            <EntityChipList values={details.children} lookup={lookup} emptyText={t("ontologyViewer.noChildren")} />
          </DetailSection>
        </>
      ) : null}
      {isProperty ? (
        <>
          <DetailSection title={t("ontologyViewer.domain")}>
            <EntityChipList values={term.domain} lookup={lookup} emptyText={t("ontologyViewer.noDomain")} />
          </DetailSection>
          <DetailSection title={t("ontologyViewer.range")}>
            <EntityChipList values={term.range} lookup={lookup} emptyText={t("ontologyViewer.noRange")} />
          </DetailSection>
        </>
      ) : null}
      {term.kind === "class" ? (
        <DetailSection title={t("ontologyViewer.restrictions.title")}>
          <TermRestrictionList termName={name} restrictions={details.restrictions} lookup={lookup} />
        </DetailSection>
      ) : null}
      <DetailSection title={t("ontologyViewer.usage.title")}>
        <TermUsageList usage={details.usage} projectId={projectId} term={term} />
      </DetailSection>
      <DetailSection title={t("ontologyViewer.termTurtle")}>
        <SourceView label={t("ontologyViewer.termTurtle")} language="turtle" value={details.turtle} />
      </DetailSection>
      <DetailSection title={t("discussion.termTitle")}>
        <DiscussionPanel projectId={projectId} subject={{ kind: "ontology_term", value: term.iri }} />
      </DetailSection>

      {request !== null ? (
        <ProposeTermEditDialog
          projectId={projectId}
          details={details}
          request={request}
          knownIris={knownIris}
          ownModules={ownModules}
          onClose={() => {
            setRequest(null);
          }}
          onProposed={(changeSetId) => {
            setRequest(null);
            setProposedIn(changeSetId);
          }}
        />
      ) : null}
    </div>
  );
}
