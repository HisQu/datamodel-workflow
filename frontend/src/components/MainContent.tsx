import React from "react";
import { IRegestaEntry, RegestType } from "../types/regestTypes";
import TextField from "./TextField";
import AnnotationField from "./AnnotationField";
import OntologyField from "./OntologyField";
import CQ from "./CQ"
import CurationInfo from "./CurrationInfo"

interface MainContentProps {
  regestaEntry: IRegestaEntry | null;
  onDataUpdate?: () => Promise<void>;
  dialogState?: "none" | "ner-generate" | "ner-review" | "ontology-generate" | "ontology-review";
  nerReviewVersionFromUrl?: string;
  ontologyReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: "none" | "ner-generate" | "ner-review" | "ontology-generate" | "ontology-review",
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
}

const MainContent: React.FC<MainContentProps> = ({ 
  regestaEntry,
  onDataUpdate,
  dialogState = "none",
  nerReviewVersionFromUrl,
  ontologyReviewVersionFromUrl,
  onDialogStateChange,
}) => {
  if (!regestaEntry) {
    return (
      <div className="flex-1 p-4">
        <p className="text-sm text-gray-500">Kein Regest ausgewählt. Über die Schaltfläche oben kann eine Auswahl getroffen werden.</p>
      </div>
    );
  }

  const regesta = regestaEntry.regesta;
  const regestId = regestaEntry.id;
  const regestType = regesta.regest_type;

  const getTypeLabel = (type: RegestType) => {
    switch(type) {
      case 'raw': return 'Rohfassung';
      case 'annotated': return 'Annotiert';
      case 'ontology': return 'Ontologie';
      default: return '';
    }
  };

  // regstid for NER 
  const originalRegestId = regestId.split('_')[0];

  return (
    <div className="flex-1 p-4 space-y-8">
      <div className="px-4 sm:px-0">
        <h2 className="text-xl font-bold text-gray-900">
          Regest {originalRegestId} 
          <span className="ml-2 px-2 py-1 text-sm bg-gray-100 text-gray-600 rounded-full">
            {getTypeLabel(regestType)}
          </span>
        </h2>
      </div>

      <div>
        <TextField text={regesta.full_text ?? "Kein Fulltext vorhanden"} />
      </div>

      <div>
        <AnnotationField 
          header={regesta.header} 
          subentries={'subentries' in regesta ? regesta.subentries ?? {} : {}} 
          annotation_guideline_delta={'annotation_guideline_delta' in regesta ? regesta.annotation_guideline_delta : undefined}
          regestId = {originalRegestId}
          onDataUpdate={onDataUpdate}
          dialogState={dialogState}
          nerReviewVersionFromUrl={nerReviewVersionFromUrl}
          onDialogStateChange={onDialogStateChange}
        />

        {'curation' in regesta && regesta.curation && (
        <CurationInfo 
          date={regesta.curation.date}
          curator={regesta.curation.curator}
        />
      )}
      </div>
      <div>
        <OntologyField 
          ontology={'ontology' in regesta && regesta.ontology ? regesta.ontology : undefined}
          regestId={originalRegestId}
          annotationVersion={regesta.annotation_guideline_delta?.version}
          onDataUpdate={onDataUpdate}
          dialogState={dialogState}
          ontologyReviewVersionFromUrl={ontologyReviewVersionFromUrl}
          onDialogStateChange={onDialogStateChange}
        />
      </div>
    

      {'competency_questions' in regesta && regesta.competency_questions && (
        <div>
          <CQ 
            competency_questions={regesta.competency_questions}
            regestId={regestId} 
          />
        </div>
      )}
    </div>
  );
};

export default MainContent;
