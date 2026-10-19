import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";

// Monaco is large; it loads only when the raw view is opened.
const TtlMonacoEditor = lazy(() => import("./TtlMonacoEditor"));

/** Turtle, read-only. Edits go through proposals, never through free text (MVP). */
export default function OntologyRawPanel({ rawTtl }: { rawTtl: string }) {
  const { t } = useTranslation();
  return (
    <Suspense fallback={<LoadingIndicator label={t("ontologyViewer.loadingEditor")} className="py-10" />}>
      <TtlMonacoEditor rawTtl={rawTtl} rawEditable={false} className="min-h-[560px]" height={560} />
    </Suspense>
  );
}
