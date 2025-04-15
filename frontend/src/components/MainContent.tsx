import React from "react";
import { IRegesta } from "../types/regestTypes";
import TextField from "./TextField";
import AnnotationField from "./AnnotationField";
import OntologyField from "./OntologyField";

interface MainContentProps {
  regesta: IRegesta | null;
}

const MainContent: React.FC<MainContentProps> = ({ regesta }) => {
  if (!regesta) {
    return <div style={{ flex: 1, padding: "16px" }}>Keine Regesta ausgewählt</div>;
  }

  return (
    <div style={{ flex: 1, padding: "16px", display: "flex", flexDirection: "column" }}>
      <h2>Regesta {regesta.id}</h2>

      {/* Beispielhaft drei Sektionen */}
      <div style={{ marginBottom: "16px" }}>
        <TextField text={regesta.full_text ?? "Kein Fulltext vorhanden"} />
      </div>

      <div style={{ marginBottom: "16px" }}>
        <AnnotationField 
          header={regesta.header} 
          subentries={regesta.subentries ?? []} 
        />
      </div>

      <div>
        {regesta.ontology && (
          <OntologyField ontology={regesta.ontology} />
        )}
      </div>
    </div>
  );
};

export default MainContent;
