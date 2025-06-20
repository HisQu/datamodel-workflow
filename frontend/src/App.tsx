/// <reference types="webpack-env" />

import React, { useState } from "react";
import { IRegestaEntry, IBaseRegest, IAnnotatedRegest, IOntologyRegest, RegestType } from "./types/regestTypes";
import MainContent from "./components/MainContent";
import NavigationDrawer from "./components/Drawer";
import "./App.css";

const mockConflicts: Record<string, string[]> = {
  "110110110": ["regest2", "regest3"],
  "regest2": ["110110110"],
  // Added example for the new ID format if needed
  "10300057": ["some_other_id"] 
};

const App: React.FC = () => {
  const context = require.context('./data/regest', false, /\.json$/);
  const loadedData: IRegestaEntry[] = context.keys().reduce((acc: IRegestaEntry[], key: string) => {
    const fileContent = context(key) as Record<string, IBaseRegest | IAnnotatedRegest | IOntologyRegest>;
    const id = Object.keys(fileContent)[0];
    const regestaData = fileContent[id];
    
    if (id && regestaData) {
      // Determine the type based on the properties present
      let type: RegestType = 'raw';
      if ('ontology' in regestaData) {
        type = 'ontology';
      } else if ('annotation_guideline_delta' in regestaData) {
        type = 'annotated';
      }

      return [...acc, { 
        id, 
        type,
        regesta: regestaData,
        hasConflicts: false 
      }];
    }
    return acc;
  }, [] as IRegestaEntry[]);
  const regestaWithConflictInfo = loadedData.map(entry => ({
    ...entry, 
    hasConflicts: !!mockConflicts[entry.id] 
  }));

  // Update state type to hold IRegestaEntry | null
  const [selectedRegesta, setSelectedRegesta] = useState<IRegestaEntry | null>(null);

  // Update handler parameter type to IRegestaEntry
  const handleSelectRegesta = (regestaEntry: IRegestaEntry) => {
    setSelectedRegesta(regestaEntry);
  };

  return (
    <NavigationDrawer 
      regestaList={regestaWithConflictInfo} 
      onSelectRegesta={handleSelectRegesta}
    >
      {/* Pass the selected entry */}
      <MainContent regestaEntry={selectedRegesta} /> 
    </NavigationDrawer>
  );
};

export default App;