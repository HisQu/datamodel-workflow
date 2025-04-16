import React from "react";
import { IOntology } from "../types/regestTypes";

interface OntologyFieldProps {
  ontology: IOntology;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ ontology }) => {
  return (
    <div>
      <div className="px-4 sm:px-0">
        <h3 className="text-base font-semibold text-gray-900">Ontologie</h3>
      </div>
      
      <div className="mt-6 border-t border-gray-100">
        <dl className="divide-y divide-gray-100">
          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900">Erklärung ChatAPI</dt>
            <dd className="mt-1 text-sm text-gray-500">{ontology.explanation}</dd>
          </div>

          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900">TBOX</dt>
            <dd className="mt-1 text-sm text-gray-500 whitespace-pre-wrap font-mono">
              {ontology.tbox}
            </dd>
          </div>

          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900">ABOX</dt>
            <dd className="mt-1 text-sm text-gray-500 whitespace-pre-wrap font-mono">
              {ontology.abox}
            </dd>
          </div>
        </dl>
      </div>
    </div>
  );
};

export default OntologyField;