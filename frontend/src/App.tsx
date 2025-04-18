/// <reference types="webpack-env" />

import React, { useState } from "react";
import { IRegesta } from "./types/regestTypes";
import MainContent from "./components/MainContent";
import NavigationDrawer from "./components/Drawer";
import "./App.css";

const mockConflicts: Record<string, string[]> = {
  "110110110": ["regest2", "regest3"],
  "regest2": ["110110110"]
};

const App: React.FC = () => {
  // Import all JSON files from the data directory
  const context = require.context('./data/regest', false, /\.json$/);
  const typedData = context.keys().reduce((acc: IRegesta[], key: string) => {
    const data = context(key) as IRegesta[];
    return [...acc, ...data];
  }, []);

  const regestaWithConflictInfo = typedData.map(regesta => ({
    ...regesta,
    hasConflicts: !!mockConflicts[regesta.id]
  }));

  const [selectedRegesta, setSelectedRegesta] = useState<IRegesta | null>(null);

  const handleSelectRegesta = (regesta: IRegesta) => {
    setSelectedRegesta(regesta);
  };

  return (
    <NavigationDrawer 
      regestaList={regestaWithConflictInfo} // hardcoded conflicts for testing. if something breaks use typedData here
      onSelectRegesta={handleSelectRegesta}
    >
      <MainContent regesta={selectedRegesta} />
    </NavigationDrawer>
  );
};

export default App;