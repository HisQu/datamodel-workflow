import React, {useState, useEffect} from "react";
import { IOntology } from "../types/regestTypes";
import { ChevronDownIcon } from "@heroicons/react/20/solid";
import { XMarkIcon } from '@heroicons/react/24/outline';

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

interface OntologyFieldProps {
  ontology?: IOntology;
  regestId?: string;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ ontology, regestId }) => {
  
  const [expandedSection, setExpandedSection] = useState(false);
  const toggleBoxes = () => setExpandedSection(!expandedSection);

  const [showExplanation, setShowExplanation] = useState(false);
  const toggleExplanation = () => setShowExplanation(!showExplanation);

  const ontologyDropdownRef = React.useRef<HTMLDivElement>(null);
  const [ontologyDropdownOpen, setOntologyDropdownOpen] = useState(false);
  const [ontologyDialogOpen, setOntologyDialogOpen] = useState(false);

  const [selectedTab, setSelectedTab] = useState<'view' | 'import'>('view');
  
  // State for file contents
  const [ttlContent, setTtlContent] = useState<string>('');
  const [omnContent, setOmnContent] = useState<string>('');
  const [ttlFile, setTtlFile] = useState<File | null>(null);
  const [omnFile, setOmnFile] = useState<File | null>(null);

  // State for fetched GitHub files
  const [githubTtlRaw, setGithubTtlRaw] = useState<string>('');
  const [githubOmnRaw, setGithubOmnRaw] = useState<string>('');
  const [githubTtlProcessed, setGithubTtlProcessed] = useState<string>('');
  const [githubOmnProcessed, setGithubOmnProcessed] = useState<string>('');
  const [isLoadingGithubFiles, setIsLoadingGithubFiles] = useState(false);
  
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (ontologyDropdownRef.current && !ontologyDropdownRef.current.contains(event.target as Node)) {
        setOntologyDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

   const handleOpenOntologyDialog = (tab: 'view' | 'import') => {
    setSelectedTab(tab);
    setOntologyDialogOpen(true);
    setOntologyDropdownOpen(false);
    
    // Only fetch from GitHub when opening view tab with a version
    if (tab === 'view' && ontology?.version) {
      fetchGithubOntologyFiles(ontology.version);
    }
  };

  const handleCloseOntologyDialog = () => {
    setOntologyDialogOpen(false);
    setSelectedTab('view');
    // Clear local file contents when closing
    setTtlContent('');
    setOmnContent('');
    setTtlFile(null);
    setOmnFile(null);
    // Clear GitHub content
    setGithubTtlRaw('');
    setGithubOmnRaw('');
    setGithubTtlProcessed('');
    setGithubOmnProcessed('');
  };

  const fetchGithubOntologyFiles = async (version: string) => {
    setIsLoadingGithubFiles(true);
    try {
      const response = await fetch(`${API_BASE}/api/github_ontology/files/v${version}`);
      const data = await response.json();
      
      if (data.success && data.files) {
        setGithubTtlRaw(data.files.ttl_raw?.content || 'Keine TTL Raw Datei verfügbar');
        setGithubOmnRaw(data.files.omn_raw?.content || 'Keine OMN Raw Datei verfügbar');
        setGithubTtlProcessed(data.files.ttl_processed?.content || 'Keine TTL Processed Datei verfügbar');
        setGithubOmnProcessed(data.files.omn_processed?.content || 'Keine OMN Processed Datei verfügbar');
      } else {
        throw new Error(data.error || 'Failed to fetch ontology files');
      }
    } catch (error) {
      console.error('Error fetching GitHub ontology files:', error);
      setGithubTtlRaw('Error loading TTL Raw file');
      setGithubOmnRaw('Error loading OMN Raw file');
      setGithubTtlProcessed('Error loading TTL Processed file');
      setGithubOmnProcessed('Error loading OMN Processed file');
    } finally {
      setIsLoadingGithubFiles(false);
    }
  };

  const handleUploadToGithub = async () => {
    if (!ttlFile || !omnFile) {
      console.error('Both files are required');
      return;
    }

    try {
      // TODO: Add version bump dialog similar to annotation guidelines
      const version = "0.1.0"; // Placeholder - should come from version bump dialog
      const changelogEntry = "Initial upload"; // Placeholder - should come from dialog

      const response = await fetch(`${API_BASE}/api/github_ontology/upload`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ttl_content: ttlContent,
          omn_content: omnContent,
          version: version,
          changelog_entry: changelogEntry,
        }),
      });

      const result = await response.json();
      
      if (result.success) {
        console.log('Files uploaded successfully:', result);
        // Clear local files after successful upload
        setTtlFile(null);
        setOmnFile(null);
        setTtlContent('');
        setOmnContent('');
        // TODO: Show success message to user
      } else {
        throw new Error(result.error || 'Upload failed');
      }
    } catch (error) {
      console.error('Error uploading to GitHub:', error);
      // TODO: Show error message to user
    }
  };

  const handleOmnFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setOmnFile(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        const content = e.target?.result as string;
        setOmnContent(content);
      };
      reader.readAsText(file);
    }
  };

  const handleTtlFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setTtlFile(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        const content = e.target?.result as string;
        setTtlContent(content);
      };
      reader.readAsText(file);
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  };

  const handleTtlDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    
    const file = e.dataTransfer.files?.[0];
    if (file && file.name.endsWith('.ttl')) {
      setTtlFile(file);
      const reader = new FileReader();
      reader.onload = (evt) => {
        const content = evt.target?.result as string;
        setTtlContent(content);
      };
      reader.readAsText(file);
    }
  };

  const handleOmnDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    
    const file = e.dataTransfer.files?.[0];
    if (file && (file.name.endsWith('.omn') || file.name.endsWith('.owl'))) {
      setOmnFile(file);
      const reader = new FileReader();
      reader.onload = (evt) => {
        const content = evt.target?.result as string;
        setOmnContent(content);
      };
      reader.readAsText(file);
    }
  };

  return (
    <div>
      <div className="px-4 sm:px-0 flex justify-between items-center">
        <h3 className="text-base font-semibold text-gray-900">
          Ontologie
          {ontology?.version && (
            <span className="ml-2 text-sm text-gray-500 font-normal">
              v{ontology.version}
            </span>
          )}
        </h3>
        
        {/* Creation Date */}
        {ontology?.date && (
          <span className="text-sm text-gray-500">
            Erstellt am: {new Date(ontology.date).toLocaleDateString('de-DE')}
          </span>
        )}
        
        {/* Action Bar */}
        <div className="flex space-x-2">
          {/* Ontology Button/Dropdown */}
          <div className="relative" ref={ontologyDropdownRef}>
            <button
              type="button"
              onClick={() => setOntologyDropdownOpen(!ontologyDropdownOpen)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              Ontologie
              <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${ontologyDropdownOpen ? 'rotate-180' : ''}`} />
            </button>
            
            {ontologyDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  <p className="text-sm font-medium text-gray-900 border-b border-gray-100 pb-2">
                    Ontologie {ontology?.version ? `v${ontology.version}` : ''}
                  </p>
                  <div className="mt-2 space-y-2">
                    {ontology?.version && (
                      <button
                        type="button"
                        onClick={() => handleOpenOntologyDialog('view')}
                        className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                      >
                        Vollansicht
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleOpenOntologyDialog('import')}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-green-300 text-sm font-medium rounded-md shadow-sm text-green-700 bg-green-50 hover:bg-green-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500"
                    >
                      Import
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Show TBOX/ABOX only if ontology exists */}
      {ontology && ontology.tbox && ontology.tbox.length > 1 && (
        <div className="mt-6 border-t border-gray-100">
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
        </div>
      )}

      {/* Ontology Dialog */}
      {ontologyDialogOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-full max-w-4xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
            {/* Dialog Header */}
            <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
              <h2 className="text-lg font-semibold text-gray-800">
                {selectedTab === 'view' ? 'Ontologie Dateien' : 'Ontologie Import'}
                {selectedTab === 'view' && ontology?.version && (
                  <span className="ml-2 text-sm text-gray-500 font-normal">
                    v{ontology.version}
                  </span>
                )}
              </h2>
              <button
                onClick={handleCloseOntologyDialog}
                className="rounded-md p-2 text-gray-400 hover:text-gray-500"
              >
                <XMarkIcon className="h-6 w-6" />
              </button>
            </div>

            {/* Tabs */}
            <div className="border-b border-gray-200">
              <nav className="flex -mb-px">
                <button
                  onClick={() => setSelectedTab('view')}
                  className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
                    selectedTab === 'view'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                  disabled={!ontology?.version}
                >
                  Ansicht
                </button>
                <button
                  onClick={() => setSelectedTab('import')}
                  className={`px-6 py-3 text-sm font-medium border-b-2 transition-colors ${
                    selectedTab === 'import'
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                >
                  Import
                </button>
              </nav>
            </div>

            {/* Dialog Content */}
            <div className="flex-1 overflow-y-auto px-6 py-4">
              {selectedTab === 'view' && ontology?.version ? (
                <div className="space-y-6">
                  {isLoadingGithubFiles ? (
                    <div className="text-center py-12">
                      <p className="text-gray-500">Lade Ontologie-Dateien von GitHub...</p>
                    </div>
                  ) : (
                    <>
                      {/* Raw TTL File Content */}
                      <div>
                        <h3 className="text-sm font-semibold text-gray-900 mb-2">TTL Raw (von GitHub)</h3>
                        <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-4 rounded border border-gray-200 max-h-96 overflow-y-auto">
                          {githubTtlRaw}
                        </div>
                      </div>
                      
                      {/* Raw OMN File Content */}
                      <div>
                        <h3 className="text-sm font-semibold text-gray-900 mb-2">OMN Raw (von GitHub)</h3>
                        <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-4 rounded border border-gray-200 max-h-96 overflow-y-auto">
                          {githubOmnRaw}
                        </div>
                      </div>

                      {/* Processed TTL File Content */}
                      <div>
                        <h3 className="text-sm font-semibold text-gray-900 mb-2">TTL Processed (von GitHub)</h3>
                        <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-4 rounded border border-gray-200 max-h-96 overflow-y-auto">
                          {githubTtlProcessed}
                        </div>
                      </div>
                      
                      {/* Processed OMN File Content */}
                      <div>
                        <h3 className="text-sm font-semibold text-gray-900 mb-2">OMN Processed (von GitHub)</h3>
                        <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-4 rounded border border-gray-200 max-h-96 overflow-y-auto">
                          {githubOmnProcessed}
                        </div>
                      </div>
                    </>
                  )}
                </div>
              ) : selectedTab === 'view' && !ontology?.version ? (
                <div className="text-center py-12">
                  <p className="text-gray-500">Keine Ontologie-Version verfügbar. Verwenden Sie den Import-Tab, um Ontologie-Dateien hochzuladen.</p>
                </div>
              ) : (
                /* Import Tab - Local Files */
                <div className="space-y-6">
                  {/* TTL File Upload */}
                  <div>
                    <label className="block text-sm font-medium text-gray-900 mb-2">
                      TTL Datei {ttlFile && <span className="text-green-600">✓ {ttlFile.name}</span>}
                    </label>
                    <div 
                      className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-gray-400 transition-colors cursor-pointer"
                      onDragOver={handleDragOver}
                      onDrop={handleTtlDrop}
                      onClick={() => document.getElementById('ttl-file-input')?.click()}
                    >
                      <input
                        id="ttl-file-input"
                        type="file"
                        accept=".ttl"
                        onChange={handleTtlFileChange}
                        className="hidden"
                      />
                      <p className="text-sm text-gray-600">
                        Klicken oder TTL-Datei hier ablegen
                      </p>
                      <p className="text-xs text-gray-500 mt-1">
                        .ttl Format
                      </p>
                    </div>
                    {ttlContent && (
                      <div className="mt-3">
                        <p className="text-xs font-medium text-gray-700 mb-1">Vorschau:</p>
                        <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-40 overflow-y-auto">
                          {ttlContent}
                        </div>
                      </div>
                    )}
                  </div>
                  
                  {/* OMN File Upload */}
                  <div>
                    <label className="block text-sm font-medium text-gray-900 mb-2">
                      OMN Datei {omnFile && <span className="text-green-600">✓ {omnFile.name}</span>}
                    </label>
                    <div 
                      className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-gray-400 transition-colors cursor-pointer"
                      onDragOver={handleDragOver}
                      onDrop={handleOmnDrop}
                      onClick={() => document.getElementById('omn-file-input')?.click()}
                    >
                      <input
                        id="omn-file-input"
                        type="file"
                        accept=".omn,.owl"
                        onChange={handleOmnFileChange}
                        className="hidden"
                      />
                      <p className="text-sm text-gray-600">
                        Klicken oder OMN-Datei hier ablegen
                      </p>
                      <p className="text-xs text-gray-500 mt-1">
                        .omn oder .owl Format
                      </p>
                    </div>
                    {omnContent && (
                      <div className="mt-3">
                        <p className="text-xs font-medium text-gray-700 mb-1">Vorschau:</p>
                        <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-40 overflow-y-auto">
                          {omnContent}
                        </div>
                      </div>
                    )}
                  </div>
                  
                  <div className="pt-4">
                    <p className="text-xs text-gray-500">
                      Hinweis: Die Dateien werden verarbeitet und im GitHub Repository gespeichert.
                    </p>
                  </div>
                </div>
              )}
            </div>

            {/* Dialog Footer */}
            <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
              <button
                onClick={handleCloseOntologyDialog}
                className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Schließen
              </button>
              {selectedTab === 'import' && ttlFile && omnFile && (
                <button
                  className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                  onClick={handleUploadToGithub}
                >
                  Zu GitHub Pushen
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default OntologyField;