import React, {useState} from "react";
import { IOntology } from "../types/regestTypes";

interface OntologyFieldProps {
  ontology: IOntology;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ ontology }) => {
  
  const [expandedSection, setExpandedSection] = useState(false);
  const toggleBoxes = () => setExpandedSection(!expandedSection)

  const [showExplanation, setShowExplanation] = useState(false);
  const toggleExplanation = () => setShowExplanation(!showExplanation)
  

  return (
    <div>
      <div className="px-4 sm:px-0">
        <h3 className="text-base font-semibold text-gray-900">Ontologie</h3>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 p-4">
        {/* TBOX Column */}
        <div className="text-sm text-gray-700">
          <div className="font-medium mb-2">TBOX (Schema)</div>
          {expandedSection? (
            <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 overflow-y-auto">
            {ontology.tbox}
          </div>
          ) : (
            <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
            {ontology.tbox}
          </div>
          )} 
          <div>
            <button 
              onClick={() => toggleBoxes()}
              className="mt-2 text-sm text-blue-600 hover:text-blue-800 transition-colors"
            >
              {expandedSection ? ('Weniger anzeigen') : ('Mehr anzeigen')}
            </button>
          </div>
          <div>
            <button 
            onClick={() => setShowExplanation(!showExplanation)}
            className="text-sm font-medium text-blue-600 hover:text-blue-800 transition-colors"
            >
            {showExplanation ? 'Reasoning ausblenden' : 'Reasoning anzeigen'}
            </button>
          </div>
        </div>

        {/* ABOX Column */}
        <div className="text-sm text-gray-700">
          <div className="font-medium mb-2">ABOX (Instances)</div>
          {expandedSection? (
            <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 overflow-y-auto">
            {ontology.abox}
          </div>
          ) : (
            <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-[300px] overflow-y-auto">
            {ontology.abox}
          </div>
          )}
        </div>
      </div>

      <div>   
        {showExplanation && (
          <div className="px-4 py-3 border-b border-gray-200 bg-gray-50">
            <div className="text-sm font-medium text-gray-700 mb-1">Modeling Decisions & Reasoning:</div>
            <div className="text-sm text-gray-600 whitespace-pre-wrap">
              {ontology.explanation}
            </div>
          </div>
        )}
      </div>
      
    </div>
  );
};

export default OntologyField;