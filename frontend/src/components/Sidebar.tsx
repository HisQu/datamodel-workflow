import React from "react";
import { IRegesta } from "../types/regestTypes";

interface SidebarProps {
  regestaList: IRegesta[];
  onSelectRegesta: (regesta: IRegesta) => void;
}

const Sidebar: React.FC<SidebarProps> = ({ regestaList, onSelectRegesta }) => {
  return (
    <div className="flex flex-col h-full bg-gray-800 text-gray-200">
      <div className="p-4 text-xl font-semibold border-b border-gray-700">
        Regesta Liste
      </div>
      <ul className="flex-1 overflow-y-auto">
        {regestaList.map((reg) => (
          <li key={reg.id}>
            <button
              onClick={() => onSelectRegesta(reg)}
              className="
                w-full text-left py-2 px-4
                hover:bg-gray-700
                focus:outline-none focus:bg-gray-700
              "
            >
              Regesta {reg.id}
            </button>
          </li>
        ))}
      </ul>
      {/* ggf. Footer-Bereich oder weitere Buttons */}
      <div className="p-4 border-t border-gray-700">
        <p className="text-sm">v1.0.0 (Dummy Footer)</p>
      </div>
    </div>
  );
};


export default Sidebar;
