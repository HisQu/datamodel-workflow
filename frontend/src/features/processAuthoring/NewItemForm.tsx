import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import type { ArtifactContent } from "../../api/content/authoring/processContentDecoders";
import { NEW_OVERRIDES, type CapabilityOverridesContent } from "./capabilities/overrideDrafts";
import type { AuthoringOptions } from "./draft/authoringOptions";
import type { NewFormKind } from "./itemEditForms";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";

// Each form loads when its kind is made: a page or a preparation needs one of them.
const ArtifactForm = lazy(() => import("./artifacts/ArtifactForm"));
const CapabilityOverridesForm = lazy(() => import("./capabilities/CapabilityOverridesForm"));
const LabelListForm = lazy(() => import("./labelLists/LabelListForm"));
const SkillForm = lazy(() => import("./skills/SkillForm"));
const StepForm = lazy(() => import("./steps/StepForm"));
const ToolForm = lazy(() => import("./tools/ToolForm"));

/** What is made new: its kind, with the first content an address gives an artifact or capability overrides. */
export type NewItem =
  | { readonly kind: Exclude<NewFormKind, "artifact" | "capability_overrides"> }
  | { readonly kind: "artifact"; readonly initial?: ArtifactContent }
  | { readonly kind: "capability_overrides"; readonly initial?: CapabilityOverridesContent };

interface NewItemFormProps {
  readonly item: NewItem;
  readonly projectId: string;
  readonly options: AuthoringOptions;
}

/**
 * The form a new item is made in by hand (F37), beside `ItemEditForm` for a stored one: the one switch for the
 * `/workflows/new/…` pages and the preparation of "New …". A Workflow is made in its graph editor
 * (`NewWorkflowEditor`).
 */
export default function NewItemForm(props: NewItemFormProps) {
  const { t } = useTranslation();
  return (
    <Suspense fallback={<LoadingIndicator label={t("common.loading")} />}>
      <FormOfKind {...props} />
    </Suspense>
  );
}

function FormOfKind({ item, projectId, options }: NewItemFormProps) {
  switch (item.kind) {
    case "step":
      return <StepForm projectId={projectId} options={options} base={null} />;
    case "tool":
      return <ToolForm projectId={projectId} base={null} />;
    case "skill":
      return <SkillForm projectId={projectId} options={options} />;
    case "label_list":
      return <LabelListForm projectId={projectId} base={null} />;
    case "artifact":
      return <ArtifactForm projectId={projectId} options={options} base={null} initial={item.initial} />;
    case "capability_overrides":
      return <CapabilityOverridesForm projectId={projectId} base={null} initial={item.initial ?? NEW_OVERRIDES} />;
  }
}
