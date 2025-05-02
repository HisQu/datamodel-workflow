import React, { useState } from "react";
import MenuIcon from '@mui/icons-material/Menu';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import { IRegesta, IRegestaEntry } from '../types/regestTypes';
import { PlusIcon, TrashIcon, ExclamationCircleIcon } from '@heroicons/react/20/solid'


interface NavigationDrawerProps {
  regestaList: IRegestaEntry[];
  onSelectRegesta: (regestaEntry: IRegestaEntry) => void; // callback when regest is selected
  //onRegestCreate: () => void; //callback when regest is created
  children: React.ReactNode;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(' ');
}

const NavigationDrawer: React.FC<NavigationDrawerProps> = ({ regestaList, onSelectRegesta, children }) => {
  
  // State to manage the open/close state of the drawer and selected regest
  const [open, setOpen] = React.useState(false);
  const [selectedId, setSelectedId] = React.useState<string | null>(null);

  const handleDrawerOpen = () => setOpen(true);
  const handleDrawerClose = () => setOpen(false);

  const handleRegestaClick = (regestaEntry: IRegestaEntry) => {
    setSelectedId(regestaEntry.id);
    onSelectRegesta(regestaEntry);
  };

  const[createWindowOpen, setCreateWindowOpen] = useState(false);
  const toggleCreateWindow = () => setCreateWindowOpen(!createWindowOpen);

  const[inputFields, setInputFields] = useState([{value: ''}]);
  
  const handleChange = (index: number, event: React.ChangeEvent<HTMLInputElement>) => {
    const newInputFields = [...inputFields];
    newInputFields[index].value = event.target.value;
    setInputFields(newInputFields);
  }

  const handleAddField = () => {
    setInputFields([...inputFields, { value: '' }]);
  };
  const handleRemoveField = (index: number) => {
    if (inputFields.length > 0) {
      const newInputFields = [...inputFields];
      newInputFields.splice(index, 1);
      setInputFields(newInputFields);
    }
  };

  const[formData, setFormData] = useState({
    id:"",
    full_text:"",
    header:"",
  });

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    try {
      // Prepare data to send
      const dataToSend = {
        id: formData.id,
        full_text: formData.full_text,
        header: formData.header,
        subentries: inputFields.map(field => field.value).filter(value => value.trim() !== "")
      };
      
      // Send request to backend
      const response = await fetch(`/api/regests/update/${formData.id}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(dataToSend),
      });
      
      const result = await response.json();
      
      if (response.ok) {
        // Close the form and reset fields
        setCreateWindowOpen(false);
        setFormData({ id: "", full_text: "", header: "" });
        setInputFields([{value: ''}]);
        
        alert(`Regest ${dataToSend.id} erfolgreich erstellt!`);
      } else {
        alert(`Fehler: ${result.error}`);
      }
    } catch (error) {
      console.error("Error creating regest:", error);
    }
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* AppBar */}
      <header 
        className={`
          fixed top-0 z-50
          flex items-center h-16 
          bg-blue-600 text-white
          transition-all duration-300 ease-in-out
          right-0 ${open ? 'left-[200px]' : 'left-0'}
        `}
      >
        <button
          onClick={handleDrawerOpen}
          className={classNames(
            'p-2 ml-4 rounded-md',
            'hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-white',
            open ? 'hidden' : 'block'
          )}
          aria-label="open drawer"
        >
          <MenuIcon className="h-6 w-6" />
        </button>
        <h1 className="text-xl font-semibold ml-4">Regest Viewer</h1>
      </header>

      {/* Drawer */}
      <div 
        className={classNames(
          'fixed inset-y-0 left-0 z-40',
          'w-[200px] bg-white border-r border-gray-200',
          'transform transition-transform duration-300 ease-in-out',
          open ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex items-center justify-end h-16 px-4 border-b border-gray-200">
          <button 
            onClick={handleDrawerClose}
            className="p-2 rounded-md text-gray-500 hover:text-gray-900 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <ChevronLeftIcon className="h-6 w-6" />
          </button>
        </div>
        
        <nav className="flex-1 px-2 py-4">
          <ul className="space-y-1">
            {regestaList.map((regestaEntry) => (
              <li key={regestaEntry.id}>
                <button
                  onClick={() => handleRegestaClick(regestaEntry)}
                  className={classNames(
                    selectedId === regestaEntry.id 
                      ? 'bg-blue-50 text-blue-600' //selected
                      : 'text-gray-700 hover:bg-gray-50 hover:text-blue-600', //default
                    'group flex w-full items-center rounded-md px-3 py-2',
                    'text-sm font-semibold transition-colors duration-150 ease-in-out'
                  )}
                >
                  <span className="truncate">Regest {regestaEntry.id}</span>
                  {regestaEntry.hasConflicts && (
                    <div className="relative group inline-block">
                      <ExclamationCircleIcon 
                      className="ml-1 h-5 w-5 text-amber-500" 
                      aria-hidden="true"
                      //title="This regest has ontology conflicts"
                      color="gray"
                      />
                      <div className="absolute left-full top-1/2 -translate-y-1/2 ml-2 w-48 hidden group-hover:block bg-gray-800 text-white text-xs rounded px-2 py-1 shadow-lg z-10">
                      Regest steht in Konflikt mit anderen Regesten
                      </div>
                    </div>
                  )}
                </button>
              </li>
            ))}
            <li className="flex justify-center">
              <button
                type="button"
                onClick={toggleCreateWindow}
                className="rounded-full bg-indigo-600 p-2.5 text-white shadow-xs hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
              >
                <PlusIcon aria-hidden="true" className="h-5 w-5" />
              </button>
            </li>
          </ul>
        </nav>
      </div>
      {createWindowOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-40">
          <div className="w-full max-w-md max-h-[420px] rounded-lg bg-white p-6 shadow-lg overflow-scroll">
            <h2 className="mb-4 text-lg font-semibold text-gray-800">Neues Regest hinzugügen</h2>
            <form className="space-y-4" onSubmit={handleSubmit}>
              <input
                type="text"
                name="id"
                value={formData.id}
                onChange={handleInputChange}
                inputMode="numeric"
                placeholder="Regest ID"
                required
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              
              <input
                type="text"
                name="full_text"
                value={formData.full_text}
                onChange={handleInputChange}
                placeholder="Volltext"
                required
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              <input
                type="text"
                name="header"
                value={formData.header}
                onChange={handleInputChange}
                placeholder="Header (optional)"
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              
              <div className = "space-y-4">
                {inputFields.map((inputField, index) => (
                  <div key={index}
                   className="flex items-center gap-2">
                    <input
                      type="text"
                      placeholder="Subentry (optional)"
                      value={inputField.value}
                      className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                      onChange={(event) => handleChange(index, event)}
                    />
                    {inputFields.length > 0 &&(
                      <button 
                        type="button" 
                        onClick={() => handleRemoveField(index)}
                        className="p-2 text-gray-400 hover:text-gray-600 transition-colors"
                        >
                        <TrashIcon className="h-5 w-5"/>
                        </button>
                    )}
                  </div>
                ))}
                <button 
                  type="button" 
                  onClick={() => handleAddField()}
                  className="mt-2 inline-flex items-center gap-1 rounded-md bg-gray-50 px-3 py-2 text-sm font-semibold text-gray-600 shadow-sm hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2"
                  >
                  <PlusIcon className="h-5 w-5"/>
                  Neuer Subentry
                  </button>
              </div>

              <div className="flex justify-end space-x-2 pt-4">
                <button
                  type="button"
                  onClick={() => toggleCreateWindow()}
                  className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-md bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-500"
                >
                  Save
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      

      {/* Main Content */}
      <main 
        className={classNames(
          'flex-1 overflow-auto',
          'transition-all duration-300 ease-in-out',
          'pt-16 px-6',
          open ? 'ml-[240px]' : 'ml-0'
        )}
      >
        {children}
      </main>
    </div>
  );
}

export default NavigationDrawer;