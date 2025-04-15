import React from "react";
import { IOntology } from "../types/regestTypes";

interface OntologyFieldProps {
  ontology: IOntology;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ ontology }) => {
  return (
    <div>
      <h3>Ontology</h3>
      <p><strong>Erklärung:</strong> {ontology.explanation}</p>
      <p><strong>TBOX:</strong> {ontology.tbox}</p>
      <p><strong>ABOX:</strong> {ontology.abox}</p>
    </div>
  );
};

export default OntologyField;
