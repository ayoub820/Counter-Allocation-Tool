import React, { useState } from 'react';
import axios from 'axios';
import './FileUpload.css';

const FileUpload = () => {
  const [file, setFile] = useState(null);
  const [response, setResponse] = useState(null);
  const [error, setError] = useState("");
  const [method, setMethod] = useState("1");
  const [isLoading, setIsLoading] = useState(false);

  const handleFileChange = (e) => {
    setFile(e.target.files[0]);
  };

  const handleMethodChange = (e) => {
    setMethod(e.target.value);
  };

  const handleUpload = async () => {
    if (!file) {
      setError("Veuillez sélectionner un fichier d'abord.");
      return;
    }

    setIsLoading(true);
    setError("");
    setResponse(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await axios.post(
        `http://localhost:5000/upload?method=${method}`, 
        formData, 
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        }
      );
      
      setResponse(res.data);
    } catch (err) {
      setError(err.response?.data?.error || "Une erreur s'est produite.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="upload-container">
      <div className="upload-card">
        <h2 className="upload-heading">🛫 Traitement de Planning de Vol</h2>

        <label className="upload-label">
          Sélectionnez un fichier Excel :
        </label>
        <input 
          type="file" 
          onChange={handleFileChange} 
          className="upload-file-input" 
          accept=".xlsx,.xls"
        />

        <label className="upload-label">Choisissez la méthode :</label>
        <select 
          value={method} 
          onChange={handleMethodChange} 
          className="upload-file-input"
          disabled={isLoading}
        >
          <option value="1">Méthode 1 - Simple Allocation</option>
          <option value="2">Méthode 2 - Allocation avec Chevauchement</option>
          <option value="3">Méthode 3 - Modèle Pearson Type III</option>
        </select>

        <button 
          onClick={handleUpload} 
          className="upload-button"
          disabled={isLoading}
        >
          {isLoading ? '⏳ Traitement en cours...' : '📤 Upload'}
        </button>

        {error && <p className="upload-error">{error}</p>}

        {response && (
          <div className="upload-response">
            <h4 className="upload-response-heading">
              {response.message || '✅ Fichier Final Généré :'}
            </h4>
            <p>
              <strong>Fichier final :</strong>{" "}
              <a
                href={`http://localhost:5000/download/${response.allocation_file}`}
                target="_blank"
                rel="noopener noreferrer"
                download
              >
                {response.allocation_file}
              </a>
            </p>
            <p className="upload-method-used">
              Méthode utilisée: {method === '1' ? 'Méthode 1' : method === '2' ? 'Méthode 2' : 'Méthode 3'}
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default FileUpload;