import React, { useState, useEffect } from "react";
import { IRegestaEntry, IRegest, RegestType } from "./types/regestTypes";
import MainContent from "./components/MainContent";
import NavigationDrawer from "./components/Drawer";
import "./App.css";

const mockConflicts: Record<string, string[]> = {
  // "110110110": ["regest2", "regest3"],
  // "regest2": ["110110110"],
  // "10300057": ["some_other_id"] 
};

const App: React.FC = () => {
  const [regests, setRegests] = useState<IRegestaEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedRegesta, setSelectedRegesta] = useState<IRegestaEntry | null>(null);

  useEffect(() => {
    const fetchRegests = async () => {
      try {
        const response = await fetch('http://localhost:8000/api/regests');
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();
        
        if (data.success) {
          // Transform the combined_regests into our IRegestaEntry format
          const transformedRegests: IRegestaEntry[] = Object.entries(data.data.combined_regests)
            .map(([key, value]: [string, any]) => ({
              id: value.id,
              type: value.type as RegestType,
              regesta: {
                ...value.regesta,
                regest_type: value.type,
                competency_questions: value.regesta.competency_questions || []
              },
              hasConflicts: !!mockConflicts[value.id]
            }));

          setRegests(transformedRegests);
        } else {
          throw new Error('Failed to fetch regests');
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'An error occurred');
        console.error('Error fetching regests:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchRegests();
  }, []); // Empty dependency array means this runs once on mount

  const handleSelectRegesta = (regestaEntry: IRegestaEntry) => {
    setSelectedRegesta(regestaEntry);
  };

  if (loading) {
    return <div className="flex h-screen items-center justify-center">
      <div className="text-lg text-gray-600">Loading regests...</div>
    </div>;
  }

  if (error) {
    return <div className="flex h-screen items-center justify-center">
      <div className="text-lg text-red-600">Error: {error}</div>
    </div>;
  }

  return (
    <NavigationDrawer 
      regestaList={regests}
      onSelectRegesta={handleSelectRegesta}
    >
      <MainContent regestaEntry={selectedRegesta} />
    </NavigationDrawer>
  );
};

export default App;