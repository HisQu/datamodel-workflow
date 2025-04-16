import React, { useState, useEffect } from "react";
import { IHeader, ISubentry, IAnnotationGuidelineDelta } from "../types/regestTypes";
import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/20/solid";
import { Dialog, DialogTitle, DialogContent, DialogActions, Button } from "@mui/material";
import Editor from "@monaco-editor/react";
import yaml from 'js-yaml';

interface AnnotationFieldProps {
  header: IHeader;
  subentries: ISubentry[];
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
}

const guidelineContext = require.context('../data/annotation', false, /guidelines_v.*\.yaml$/);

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

  // Within the useEffect hook that loads the guideline content

  // Wird ausgeführt wenn immer sich ein Wert im Array ändert (guidelineDialogOpen oder annotation_guideline_delta)
  useEffect(() => {
    if (guidelineDialogOpen && annotation_guideline_delta?.version) {
      try {
        //Find fitting annotation file
        const fileName = `guidelines_v${annotation_guideline_delta.version}.yaml`;
        const matchingFile = guidelineContext.keys().find((key: string) => 
          key.includes(fileName)
        );
        
        if (matchingFile) {
          const content = guidelineContext(matchingFile);
          
          // If content is a URL (starts with /static/ or http)
          if (typeof content === 'string' && (content.startsWith('/static/') || content.startsWith('http'))) {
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
          // If content is an object with default export (ES modules)
          else if (content && typeof content === 'object' && 'default' in content) {
            if (typeof content.default === 'string') {
              setGuidelineContent(content.default);
            } else {
              setGuidelineContent(yaml.dump(content.default));
            }
          }
          // If content is a regular object
          else if (typeof content === 'object') {
            setGuidelineContent(yaml.dump(content));
          }
          // If content is already a string and not a URL
          else if (typeof content === 'string') {
            setGuidelineContent(content);
          }
          else {
            setGuidelineContent(`# Unable to parse content format: ${typeof content}`);
          }
        } else {
          setGuidelineContent(`# No guideline file found for version ${annotation_guideline_delta.version}`);
        }
      } catch (error) {
        console.error("Error loading guideline file:", error);
        setGuidelineContent(`# Error loading guideline file: ${error instanceof Error ? error.message : String(error)}`);
      }
    }
  }, [guidelineDialogOpen]);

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

  return (
    <div>
      <div className="px-4 sm:px-0">
        <h3 className="text-base font-semibold text-gray-900">Annotationen</h3>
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
                    className="flex items-center gap-1 px-1 py-0.5 rounded-full bg-gray-100 hover:bg-gray-200"
                    >
                    {headerExpanded ? (
                      <>
                      <span>[Weniger]</span>
                      <ChevronUpIcon className="h-5 w-5 text-gray-500" />
                      </> 
                    ) : (
                      <>
                      <span>[Mehr]</span>
                      <ChevronDownIcon className="h-5 w-5 text-gray-500" />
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
                Untereinträge {sub.id}
              </dt>
              <dd className="mt-1 text-sm text-gray-500">
                <div className="flex items-center gap-1 flex-wrap">
                  <span>{sub.text}</span>
                    {sub.entities && sub.entities.length > 0 && (
                      <button
                        type="button"
                        onClick={() => toggleSubentry(sub.id)}
                        className="flex items-center gap-1 px-1 py-0.5 rounded-full bg-gray-100 hover:bg-gray-200"
                        >
                        {expandedSubentryIds.has(sub.id) ? (
                          <>
                          <span>[Weniger]</span>
                          <ChevronUpIcon className="h-5 w-5 text-gray-500" />
                          </> 
                        ) : (
                          <>
                          <span>[Mehr]</span>
                          <ChevronDownIcon className="h-5 w-5 text-gray-500" />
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

          {/* Annotation Guideline Delta */}
          {annotation_guideline_delta && (
            <div className="px-4 py-6 sm:px-0">
              <dt className="text-sm font-medium text-gray-900">Annotationsrichtlinien</dt>
              <dd className="mt-1 text-sm text-gray-500 space-y-4">
                <div>
                  <span className="font-medium">Version: </span>
                  <span>{annotation_guideline_delta.version}</span>
                </div>
                
                {annotation_guideline_delta.changes_summary && (
                  <div>
                    <span className="font-medium">Letzte Änderungen: </span>
                    <span>{annotation_guideline_delta.changes_summary}</span>
                  </div>
                )}
                
                <button
                  type="button"
                  onClick={handleOpenGuidelineDialog}
                  className="inline-flex items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                >
                  Vollansicht
                </button>
              </dd>
            </div>
          )}
        </dl>
      </div>

      {/* Guidelines Full View Dialog */}
      <Dialog
        open={guidelineDialogOpen}
        onClose={handleCloseGuidelineDialog}
        aria-labelledby="guideline-dialog-title"
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle id="guideline-dialog-title">
          Annotationsrichtlinien v{annotation_guideline_delta?.version}
        </DialogTitle>
        <DialogContent dividers sx={{ padding: 0 }}>
          <Editor
            height="500px"
            defaultLanguage="yaml"
            defaultValue={guidelineContent || ""}
            theme="guidelineTheme"
            loading={
              <div className="flex items-center justify-center h-[500px]">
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
        </DialogContent>
        <DialogActions>
          <Button onClick={handleCloseGuidelineDialog} color="primary">
            Schließen
          </Button>
        </DialogActions>
      </Dialog>
    </div>
  );
};

export default AnnotationField;