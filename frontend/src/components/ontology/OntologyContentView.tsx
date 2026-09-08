import React, { useState } from "react";
import { IOntology } from "../../types/regestTypes";
import CollapsibleMarkdown from "../CollapsibleMarkdown";
import ResizableSplitPane from "../ui/ResizableSplitPane";
import TtlMonacoEditor from "./TtlMonacoEditor";

interface OntologyContentViewProps {
  ontology: IOntology;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function OntologyContentView({ ontology, t }: OntologyContentViewProps) {
  const [expandedSection, setExpandedSection] = useState(false);
  const [showExplanation, setShowExplanation] = useState(false);
  const [expandedExplanation, setExpandedExplanation] = useState(false);
  const editorHeight = expandedSection ? "65vh" : 300;

  return (
    <div className="app-divider-top mt-6">
      <div className="px-4 pt-4">
        <button
          type="button"
          onClick={() =>
            setShowExplanation((previous) => {
              if (previous) {
                setExpandedExplanation(false);
              }
              return !previous;
            })
          }
          className="app-action-link text-sm font-medium"
        >
          {showExplanation ? t("ontologyField.hideReasoning") : t("ontologyField.showReasoning")}
        </button>
      </div>

      {showExplanation ? (
        <div className="px-4 py-3">
          <div className="app-card-muted p-3">
            <div className="app-title mb-2 text-sm font-medium">
              {t("ontologyField.modelingDecisions")}
            </div>
            <div className={expandedExplanation ? "" : "max-h-[340px] overflow-y-auto pr-1"}>
              <CollapsibleMarkdown markdown={ontology.explanation || ""} />
            </div>
            <div className="mt-2">
              <button
                type="button"
                onClick={() => setExpandedExplanation((previous) => !previous)}
                className="app-action-link text-sm"
              >
                {expandedExplanation ? t("ontologyField.showLess") : t("ontologyField.showMore")}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <ResizableSplitPane
        storageKey="ontologyField:tboxAboxSplitWidth"
        ariaLabel={t("ontologyField.resizeTboxAbox")}
        defaultLeftWidth={50}
        minLeftWidth={20}
        maxLeftWidth={80}
        minLeftPaneSize="260px"
        className="p-4"
        leftPaneClassName="app-text flex flex-col text-sm"
        rightPaneClassName="app-text flex flex-col text-sm"
        left={
          <>
            <div className="app-title mb-2 font-medium">{t("ontologyField.tboxSchema")}</div>
            <TtlMonacoEditor rawTtl={ontology.tbox} rawEditable={false} height={editorHeight} />
            <div>
              <button
                type="button"
                onClick={() => setExpandedSection((previous) => !previous)}
                className="app-action-link mt-2 text-sm"
              >
                {expandedSection ? t("ontologyField.showLess") : t("ontologyField.showMore")}
              </button>
            </div>
          </>
        }
        right={
          <>
            <div className="app-title mb-2 font-medium">{t("ontologyField.aboxInstances")}</div>
            <TtlMonacoEditor rawTtl={ontology.abox} rawEditable={false} height={editorHeight} />
          </>
        }
      />
    </div>
  );
}
