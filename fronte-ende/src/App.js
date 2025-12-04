import React from "react";
import FileUpload from "./FileUpload";

function App() {
  return (
    <div className="App">
      <h1 style={{ textAlign: 'center', marginTop: '30px', color: '#004080' }}>
        🛫 Générateur de Planning de Vol
      </h1>
      <FileUpload />
    </div>
  );
}

export default App;
