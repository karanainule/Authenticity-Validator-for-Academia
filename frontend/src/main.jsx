import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

// In development, StrictMode also exercises cleanup for effects such as session restoration.
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
