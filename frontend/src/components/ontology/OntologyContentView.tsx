import React, { useEffect, useRef, useState } from "react";
import { IOntology } from "../../types/regestTypes";
import CollapsibleMarkdown from "../CollapsibleMarkdown";

interface OntologyContentViewProps {
  ontology: IOntology;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function OntologyContentView({ ontology, t }: OntologyContentViewProps) {
  const [expandedSection, setExpandedSection] = useState(false);
  const [showExplanation, setShowExplanation] = useState(false);
  const [expandedExplanation, setExpandedExplanation] = useState(false);
  const [tboxWidth, setTboxWidth] = useState(50);
  const [isDragging, setIsDragging] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isDragging) {
      return;
    }
    const handleMouseMove = (event: MouseEvent) => {
      const container = containerRef.current;
      if (!container) {
        return;
      }
      const rect = container.getBoundingClientRect();
      const nextWidth = ((event.clientX - rect.left) / rect.width) * 100;
      setTboxWidth(Math.min(80, Math.max(20, nextWidth)));
    };
    const handleMouseUp = () => setIsDragging(false);

    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);
    return () => {
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
    };
  }, [isDragging]);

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

      <div className="flex h-full gap-2 p-4" ref={containerRef}>
        <div className="app-text flex flex-col text-sm" style={{ width: `${tboxWidth}%` }}>
          <div className="app-title mb-2 font-medium">{t("ontologyField.tboxSchema")}</div>
          <div
            className={`app-code-panel overflow-y-auto whitespace-pre-wrap p-3 font-mono text-xs ${
              expandedSection ? "" : "h-[300px]"
            }`}
          >
            {ontology.tbox}
          </div>
          <div>
            <button
              type="button"
              onClick={() => setExpandedSection((previous) => !previous)}
              className="app-action-link mt-2 text-sm"
            >
              {expandedSection ? t("ontologyField.showLess") : t("ontologyField.showMore")}
            </button>
          </div>
        </div>

        <div
          onMouseDown={(event) => {
            event.preventDefault();
            setIsDragging(true);
          }}
          className="app-resize-handle w-1 flex-shrink-0 cursor-col-resize select-none"
        />

        <div className="app-text flex flex-col text-sm" style={{ width: `${100 - tboxWidth}%` }}>
          <div className="app-title mb-2 font-medium">{t("ontologyField.aboxInstances")}</div>
          <div
            className={`app-code-panel overflow-y-auto whitespace-pre-wrap p-3 font-mono text-xs ${
              expandedSection ? "" : "h-[300px]"
            }`}
          >
            {ontology.abox}
          </div>
        </div>
      </div>
    </div>
  );
}
