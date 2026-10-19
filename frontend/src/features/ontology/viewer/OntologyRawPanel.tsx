import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";

// Monaco is large; it loads only when the raw view is opened.
const TtlMonacoEditor = lazy(() => import("./TtlMonacoEditor"));

interface OntologyRawPanelProps {
  rawTtl?: string | undefined;
  rawEditable?: boolean | undefined;
  rawValue?: string | undefined;
  onRawChange?: ((nextValue: string) => void) | undefined;
}

export default function OntologyRawPanel({
  rawTtl = "",
  rawEditable = false,
  rawValue,
  onRawChange,
}: OntologyRawPanelProps) {
  const { t } = useTranslation();
  return (
    <Suspense fallback={<LoadingIndicator label={t("ontologyViewer.loadingEditor")} className="py-10" />}>
      <TtlMonacoEditor
        rawTtl={rawTtl}
        rawEditable={rawEditable}
        rawValue={rawValue}
        onRawChange={onRawChange}
        className="min-h-[560px]"
        height={560}
      />
    </Suspense>
  );
}
