import { createRoot } from "react-dom/client";
import { HashRouter } from "react-router-dom";
import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/onest";
import App from "./App.jsx";
import { LanguageProvider } from "./language.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <HashRouter>
    <LanguageProvider>
      <App />
    </LanguageProvider>
  </HashRouter>
);
