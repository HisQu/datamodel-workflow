/// <reference types="webpack-env" />

import React, { useState } from "react";
import { IRegesta } from "./types/regestTypes";
import Sidebar from "./components/Sidebar";
import MainContent from "./components/MainContent";
import "./App.css";

const App: React.FC = () => {
  // Import all JSON files from the data directory
  const context = require.context('./data', false, /\.json$/);
  const typedData = context.keys().reduce((acc: IRegesta[], key: string) => {
    const data = context(key) as IRegesta[];
    return [...acc, ...data];
  }, []);

  const [selectedRegesta, setSelectedRegesta] = useState<IRegesta | null>(null);

  const handleSelectRegesta = (regesta: IRegesta) => {
    setSelectedRegesta(regesta);
  };

  return (
    <div style={{ display: "flex", height: "100vh" }}>
      <Sidebar 
        regestaList={typedData} 
        onSelectRegesta={handleSelectRegesta} 
      />
      <MainContent regesta={selectedRegesta} />
    </div>
  );
};

export default App;