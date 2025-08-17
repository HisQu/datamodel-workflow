import React, {useState, useEffect} from "react";
import { IOntology } from "../types/regestTypes";
import { ChevronDownIcon } from "@heroicons/react/20/solid";

interface OntologyFieldProps {
  ontology: IOntology;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ ontology }) => {
  
  const [expandedSection, setExpandedSection] = useState(false);
  const toggleBoxes = () => setExpandedSection(!expandedSection)

  const [showExplanation, setShowExplanation] = useState(false);
  const toggleExplanation = () => setShowExplanation(!showExplanation)

  const importDropdownRef = React.useRef<HTMLDivElement>(null);
  const [importDropdownOpen, setImportDropdownOpen] = useState(false);

  useEffect(() => {
      function handleClickOutside(event: MouseEvent) {
        if (importDropdownRef.current && !importDropdownRef.current.contains(event.target as Node)) {
          setImportDropdownOpen(false);
        }
      }
      document.addEventListener('mousedown', handleClickOutside);
      return () => {
        document.removeEventListener('mousedown', handleClickOutside);
      };
    }, []);
  

  return (
    <div>
      <div className="px-4 sm:px-0 flex justify-between items-center">
        <h3 className="text-base font-semibold text-gray-900">
          Ontologie
          {ontology.version && (
            <span className="ml-2 text-sm text-gray-500 font-normal">
              v{ontology.version}
            </span>
          )}
        </h3>
        {/* Creation Date */}
        {ontology.date && (
          <span className="text-sm text-gray-500">
            Erstellt am: {new Date(ontology.date).toLocaleDateString('de-DE')}
          </span>
        )}
        {/* Action Bar */}
        <div className="flex space-x-2">
          <div className="relative" ref={importDropdownRef}>
            <button
              type="button"
              onClick={() => setImportDropdownOpen(!importDropdownOpen)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
              >
              Import
              <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${importDropdownOpen ? 'rotate-180' : ''}`} />
            </button>

            {importDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  <p className="text-sm font-medium text-gray-900 border-b border-gray-100 pb-2">Annotation Import</p>
                  <button
                      type="button"
                      onClick={() => {
                        console.log("Load from OPA, to be implemented")
                      }}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      Importiere von OPA
                    </button>
                  <p className="mt-2 text-xs text-gray-500">
                    Ruft den Ontologie Parser Assistenten (OPA) auf, um die aktuellen Werte in T-Box und A-Box zu überschreiben.
                  </p>
                </div>
              </div>
              )}
          </div>
        </div>
      </div>

      <div className="mt-6 border-t border-gray-100">
      {ontology.tbox && ontology.tbox.length > 1 && (
        <>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 p-4">
            {/* TBOX Column */}
            <div className="text-sm text-gray-700">
              <div className="font-medium mb-2">TBOX (Schema)</div>
              {expandedSection ? (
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
                  onClick={() => toggleExplanation()}
                  className="text-sm font-medium text-blue-600 hover:text-blue-800 transition-colors"
                >
                  {showExplanation ? 'Reasoning ausblenden' : 'Reasoning anzeigen'}
                </button>
              </div>
            </div>

            {/* ABOX Column */}
            <div className="text-sm text-gray-700">
              <div className="font-medium mb-2">ABOX (Instances)</div>
              {expandedSection ? (
                <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 overflow-y-auto">
                  {ontology.abox}
                </div>
              ) : (
                <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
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
        </>
      )}
      </div>
    </div>
  );
};

export default OntologyField;