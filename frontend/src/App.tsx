/// <reference types="webpack-env" />

import React, { useState } from "react";
// Updated import to include IRegestaEntry
import { IRegesta, IRegestaEntry } from "./types/regestTypes";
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
    // context(key) returns the content of the JSON file, e.g., { "10300057": { ... } }
    const fileContent = context(key) as Record<string, IRegesta>;
    const id = Object.keys(fileContent)[0]; 
    const regestaData = fileContent[id];
    if (id && regestaData) {
        return [...acc, { id: id, regesta: regestaData }];
    }
    return acc; 
  }, []);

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