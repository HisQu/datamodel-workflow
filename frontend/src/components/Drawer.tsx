import * as React from 'react';
import MenuIcon from '@mui/icons-material/Menu';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import { IRegesta } from '../types/regestTypes';
import { PlusIcon } from '@heroicons/react/20/solid'

const drawerWidth = 240;

interface NavigationDrawerProps {
  regestaList: IRegesta[];
  onSelectRegesta: (regesta: IRegesta) => void; // callback when regest is selected
  children: React.ReactNode;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(' ');
}

export default function NavigationDrawer({ regestaList, onSelectRegesta, children }: NavigationDrawerProps) {
  
  // State to manage the open/close state of the drawer and selected regest
  const [open, setOpen] = React.useState(false);
  const [selectedId, setSelectedId] = React.useState<string | null>(null);

  const handleDrawerOpen = () => setOpen(true);
  const handleDrawerClose = () => setOpen(false);

  const handleRegestaClick = (regesta: IRegesta) => {
    setSelectedId(regesta.id);
    onSelectRegesta(regesta);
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
          right-0 ${open ? 'left-[240px]' : 'left-0'}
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
          'w-[240px] bg-white border-r border-gray-200',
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
            {regestaList.map((regesta) => (
              <li key={regesta.id}>
                <button
                  onClick={() => handleRegestaClick(regesta)}
                  className={classNames(
                    selectedId === regesta.id 
                      ? 'bg-blue-50 text-blue-600' //selected
                      : 'text-gray-700 hover:bg-gray-50 hover:text-blue-600', //default
                    'group flex w-full items-center rounded-md px-3 py-2',
                    'text-sm font-semibold transition-colors duration-150 ease-in-out'
                  )}
                >
                  <span className="truncate">Regest {regesta.id}</span>
                </button>
              </li>
            ))}
            <div className="flex justify-center">
              <button
                type="button"
                className="rounded-full bg-indigo-600 p-2.5 text-white shadow-xs hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
              >
                <PlusIcon aria-hidden="true" className="h-5 w-5" />
              </button>
            </div>
          </ul>
        </nav>
      </div>
      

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