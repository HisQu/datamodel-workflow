import React from "react";
import { IRegesta, IRegestaEntry } from "../types/regestTypes";
import TextField from "./TextField";
import AnnotationField from "./AnnotationField";
import OntologyField from "./OntologyField";
import CQ from "./CQ"

interface MainContentProps {
  regestaEntry: IRegestaEntry | null;
}

const MainContent: React.FC<MainContentProps> = ({ regestaEntry }) => {
  if (!regestaEntry) {
    return (
      <div className="flex-1 p-4">
        <p className="text-sm text-gray-500">Kein Regest ausgewählt. Über die Schaltfläche oben kann eine Auswahl getroffen werden.</p>
      </div>
    );
  }

  const regesta = regestaEntry.regesta
  const regestId = regestaEntry.id

  return (
    <div className="flex-1 p-4 space-y-8">
      <div className="px-4 sm:px-0">
        <h2 className="text-xl font-bold text-gray-900">Regest {regestId}</h2>
      </div>

      <div>
        <TextField text={regesta.full_text ?? "Kein Fulltext vorhanden"} />
      </div>

      <div>
        <AnnotationField 
          header={regesta.header} 
          subentries={regesta.subentries ?? {}} 
          annotation_guideline_delta={regesta.annotation_guideline_delta}
        />
      </div>

      {regesta.ontology && (
        <div>
          <OntologyField ontology={regesta.ontology} />
        </div>
      )}

      {regesta.competency_questions && (
        <div>
          <CQ 
          competency_questions={regesta.competency_questions}
          regestId={regestId} />
        </div>
      )}


    </div>
  );
};

export default MainContent;