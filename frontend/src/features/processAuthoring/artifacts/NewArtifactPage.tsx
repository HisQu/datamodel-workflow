import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import type { ArtifactContent } from "../../../api/content/authoring/processContentDecoders";
import { MODELLING_ISSUE_SCHEMA } from "../../../api/content/workItemsApi";
import { ISSUE_QUOTE_PARAMETER, ISSUE_STATEMENT_PARAMETER } from "../../../shared/routing/appPaths";
import AuthoringPage from "../AuthoringPage";
import NewItemForm from "../NewItemForm";

/** `/workflows/new/artifact`: the artifact form for a new artifact (AU-5); with `?statement=`, a modelling issue seen in that statement (J-XD1). */
export default function NewArtifactPage() {
  const { t } = useTranslation();
  const [search] = useSearchParams();
  const statement = search.get(ISSUE_STATEMENT_PARAMETER);
  const quote = search.get(ISSUE_QUOTE_PARAMETER);
  const initial = useMemo(
    (): ArtifactContent | undefined =>
      statement === null
        ? undefined
        : {
            kind: "artifact",
            name: "",
            media_type: "application/json",
            schema: MODELLING_ISSUE_SCHEMA,
            derived_from: [],
            content: { problem: "", occurrences: [{ statement, ...(quote === null ? {} : { quote }) }], cqs: [] },
          },
    [statement, quote],
  );
  return (
    <AuthoringPage
      title={t(statement === null ? "authoring.artifact.newTitle" : "authoring.artifact.issue.newTitle")}
      intro={t(statement === null ? "authoring.artifact.intro" : "authoring.artifact.issue.intro")}
    >
      {(projectId, options) => (
        <NewItemForm key={statement} item={{ kind: "artifact", initial }} projectId={projectId} options={options} />
      )}
    </AuthoringPage>
  );
}
