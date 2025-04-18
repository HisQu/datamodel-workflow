import React, { useState, useEffect, Component } from "react";
import { IHeader, ISubentry, IAnnotationGuidelineDelta } from "../types/regestTypes";
import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/20/solid";
import Editor from "@monaco-editor/react";
import axios from "axios";


interface AnnotationFieldProps {
  header: IHeader;
  subentries: ISubentry[];
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
}
// [./guidelines_v1.yaml, ./guidelines_v2.yaml, ...]
const guidelineContext = require.context('../data/annotation', false, /guidelines_v.*\.yaml$/);
//DEBUG
console.log("Guidelines", guidelineContext.keys());

const AnnotationField: React.FC<AnnotationFieldProps> = ({
  header,
  subentries,
  annotation_guideline_delta,
}) => {
  // Hooks: const[state, Funktion um aktuellen State zu updaten] = Initialwert
  // Die funktion setzt den state von dem was im usestate steht
  const [headerExpanded, setHeaderExpanded] = useState(false);
  const toggleHeader = () => setHeaderExpanded(!headerExpanded);

  const [expandedSubentryIds, setExpandedSubentryIds] = useState<Set<number>>(new Set());
  const toggleSubentry = (id: number) => {
    setExpandedSubentryIds(prevState => {
      const newState = new Set(prevState);
      if (newState.has(id)) {
        newState.delete(id);
      } else {
        newState.add(id);
      }
      return newState;
    });
  };

  const [guidelineDialogOpen, setGuidelineDialogOpen] = useState(false);
  const [guidelineContent, setGuidelineContent] = useState<string | null>(null);
  const [selectedFileName, setSelectedFileName] = useState<string>("");
  const [importDropdownOpen, setImportDropdownOpen] = useState(false);
  const [guidelineDropdownOpen, setGuidelineDropdownOpen] = useState(false);

  
  useEffect(() => {
    if (annotation_guideline_delta?.version) {
      try {
        //Find fitting annotation file
        const fileName = `guidelines_v${annotation_guideline_delta.version}.yaml`;
        const matchingFile = guidelineContext.keys().find((key: string) => 
          key.includes(fileName)
        );
        
        if (matchingFile) {
          const content = guidelineContext(matchingFile);
          console.log("Matching file content:", content);
          
          fetch(content)
            .then(response => {
              if (!response.ok) {
                throw new Error(`Failed to fetch: ${response.status}`);
              }
              return response.text();
            })
            // set guildelinecontent to extracted text
            .then(yamlContent => {
              setGuidelineContent(yamlContent);
            })
            .catch(error => {
              console.error("Error fetching YAML file:", error);
              setGuidelineContent(`# Error loading guideline file: ${error.message}`);
            });
        }
        else {
          console.log("No fitting file found");
          setGuidelineContent(`# No guideline file found for version ${annotation_guideline_delta.version}`);
        }
      } catch (error) {
        console.error("Error loading guideline file:", error);
        setGuidelineContent(`# Error loading guideline file: ${error instanceof Error ? error.message : String(error)}`);
      }
    }
  }, [guidelineDialogOpen, annotation_guideline_delta]);

  const handleOpenGuidelineDialog = () => {
    setGuidelineDialogOpen(true);
  };

  const handleCloseGuidelineDialog = () => {
    setGuidelineDialogOpen(false);
  };

  // Configure Monacco
  const handleEditorWillMount = (monaco: any) => {
    monaco.editor.defineTheme('guidelineTheme', {
      base: 'vs',
      inherit: true,
      rules: [],
      colors: {
        'editor.background': '#f9fafb', // light gray
      }
    });
  };

  const importDropdownRef = React.useRef<HTMLDivElement>(null);
  const guidelineDropdownRef = React.useRef<HTMLDivElement>(null);
  
  // Close dropdowns when clicking outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (importDropdownRef.current && !importDropdownRef.current.contains(event.target as Node)) {
        setImportDropdownOpen(false);
      }
      if (guidelineDropdownRef.current && !guidelineDropdownRef.current.contains(event.target as Node)) {
        setGuidelineDropdownOpen(false);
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
        <h3 className="text-base font-semibold text-gray-900">Annotationen</h3>
        
        {/* Action Bar */}
        <div className="flex space-x-2">
          {/* Import Dropdown */}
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
                  <div className="mt-3">
                    <input
                      type="file"
                      id="select_annotation"
                      className="hidden"
                      onChange={(e) => {
                        const fileName = e.target.files?.[0]?.name || "";
                        setSelectedFileName(fileName);
                        console.log("Chosen file: ", e.target.files?.[0]);
                      }}
                    />
                    <div className="flex flex-col space-y-3">
                      <label
                        htmlFor="select_annotation"
                        className="inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                      >
                        Wähle Datei
                      </label>
                      
                      <span className="text-sm text-gray-600">
                        {selectedFileName || "Keine Datei ausgewählt"}
                      </span>
                      
                      <button
                        type="button"
                        className={`inline-flex justify-center items-center px-4 py-2 rounded-md text-sm font-medium shadow-sm
                          ${selectedFileName 
                            ? 'bg-green-600 text-white hover:bg-green-500' 
                            : 'bg-gray-100 text-gray-400 cursor-not-allowed'}`}
                        disabled={!selectedFileName}
                        onClick={() => {
                          console.log("Importing annotation from:", selectedFileName);
                          setSelectedFileName("");
                          setImportDropdownOpen(false);
                        }}
                      >
                        Import Annotation
                      </button>
                    </div>
                    <p className="mt-2 text-xs text-gray-500">
                      Lädt Annotationen aus einer JSON-Datei (Format wie vom NER-Assi erzeugt) und überschreibt die aktuellen Annotationen.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>
          
          {/* Guidelines Button/Dropdown */}
          {annotation_guideline_delta && (
            <div className="relative" ref={guidelineDropdownRef}>
              <button
                type="button"
                onClick={() => setGuidelineDropdownOpen(!guidelineDropdownOpen)}
                className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
              >
                Richtlinien
                <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${guidelineDropdownOpen ? 'rotate-180' : ''}`} />
              </button>
              
              {guidelineDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  <p className="text-sm font-medium text-gray-900 border-b border-gray-100 pb-2">Annotationsrichtlinien v{annotation_guideline_delta.version}</p>
                  <div className="mt-2 text-sm text-gray-500">
                    {annotation_guideline_delta.changes_summary && (
                      <p className="mb-3">
                        <span className="font-medium">Letzte Änderungen: </span>
                        <span>{annotation_guideline_delta.changes_summary}</span>
                      </p>
                    )}
                    
                    <button
                      type="button"
                      onClick={() => {
                        handleOpenGuidelineDialog();
                        setGuidelineDropdownOpen(false);
                      }}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      Vollansicht
                    </button>
                  </div>
                </div>
              </div>
              )}
            </div>
          )}
        </div>
      </div>
      
      <div className="mt-6 border-t border-gray-100">
        <dl className="divide-y divide-gray-100">
          {/* Header */}
          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900 flex items-center gap-1 flex-wrap">Header</dt>
            <dd className="mt-1 text-sm text-gray-500">
              <div className="flex items-center gap-1 flex-wrap">
                <span>{header.text}</span>
                {header.entities && header.entities.length > 0 && (
                  <button
                    type="button"
                    onClick={toggleHeader}
                    className="inline-flex items-center ml-1 gap-1 px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                    >
                    {headerExpanded ? (
                      <>
                      Weniger
                      <ChevronUpIcon className="h-4 w-4 text-gray-500" />
                      </> 
                    ) : (
                      <>
                      Mehr
                      <ChevronDownIcon className="ml-2 h-4 w-4 text-gray-500" />
                      </>
                    )}
                    </button>
                )}
              </div>
            </dd>
            {/* Entities in Header, visible only when expanded */}
            {header.entities && header.entities.length > 0 && headerExpanded && (
              <div className="mt-4">
                <table className="min-w-full divide-y divide-gray-300">
                  <thead>
                    <tr>
                      <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Entität</th>
                      <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">Wert</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {header.entities.map((entity, i) => (
                      <tr key={i}>
                        <td className="whitespace-nowrap py-4 pl-4 pr-3 text-sm font-medium text-gray-900">
                          {entity.type}
                        </td>
                        <td className="whitespace-nowrap px-3 py-4 text-sm text-gray-500">
                          {entity.value}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Subentries */}
          {subentries.map((sub) => (
            <div key={sub.id} className="px-4 py-6 sm:px-0">
              <dt className="text-sm font-medium text-gray-900">
                Untereintrag {sub.id}
              </dt>
              <dd className="mt-1 text-sm text-gray-500">
                <div className="flex items-center gap-1 flex-wrap">
                  <span>{sub.text}</span>
                    {sub.entities && sub.entities.length > 0 && (
                      <button
                        type="button"
                        onClick={() => toggleSubentry(sub.id)}
                        className="inline-flex items-center ml-1 gap-1 px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                        >
                        {expandedSubentryIds.has(sub.id) ? (
                          <>
                          Weniger
                          <ChevronDownIcon className="ml-2 h-4 w-4 text-gray-500 " />
                          </> 
                        ) : (
                          <>
                          Mehr
                          <ChevronDownIcon className="ml-2 h-4 w-4 text-gray-500" />
                          </>
                        )}
                      </button>
                    )}
                </div>
              </dd>
              {sub.entities && sub.entities.length > 0 && expandedSubentryIds.has(sub.id) && (
                <div className="mt-4">
                  <table className="min-w-full divide-y divide-gray-300">
                    <thead>
                      <tr>
                        <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Entity</th>
                        <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">Value</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200">
                      {sub.entities.map((entity, i) => (
                        <tr key={i}>
                          <td className="whitespace-nowrap py-4 pl-4 pr-3 text-sm font-medium text-gray-900">
                            {entity.type}
                          </td>
                          <td className="whitespace-nowrap px-3 py-4 text-sm text-gray-500">
                            {entity.value}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
        </dl>
      </div>

      {/* Guidelines Full View Dialog */}
      {guidelineDialogOpen && (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-40">
        <div className="w-full max-w-4xl rounded-lg bg-white shadow-lg">
          {/* Dialog Header */}
          <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
            <h2 className="text-lg font-semibold text-gray-800">
              Annotationsrichtlinien v{annotation_guideline_delta?.version}
            </h2>
            <button
              onClick={handleCloseGuidelineDialog}
              className="rounded-md p-2 text-gray-400 hover:text-gray-500"
            >
              <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          {/* Dialog Content */}
          <div className="h-[500px] w-full">
            <Editor
              height="100%"
              defaultLanguage="yaml"
              defaultValue={guidelineContent || ""}
              theme="guidelineTheme"
              loading={
                <div className="flex h-full items-center justify-center">
                  <span className="text-gray-500">Wird geladen...</span>
                </div>
              }
              options={{
                readOnly: true,
                minimap: { enabled: false },
                scrollBeyondLastLine: false,
                folding: true,
                lineNumbers: 'on',
                wordWrap: 'on',
                automaticLayout: true,
              }}
              beforeMount={handleEditorWillMount}
            />
          </div>

          {/* Dialog Footer */}
          <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
            <button
              onClick={handleCloseGuidelineDialog}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Schließen
            </button>
          </div>
        </div>
      </div>
      )}
    </div>
    
  );
};

export default AnnotationField;