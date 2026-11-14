import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';
import { BrowserRouter } from 'react-router-dom';
import "./i18n";
import { ThemeProvider } from "./theme/ThemeContext";
import { clearLegacyApiKeyStorage } from "./utils/userSecrets";

clearLegacyApiKeyStorage();

const root = ReactDOM.createRoot(
  document.getElementById('root') as HTMLElement
);
root.render(
  <ThemeProvider>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </ThemeProvider>
);
