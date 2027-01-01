import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App from "./App";
import "./index.css";

const root = document.getElementById("root");
if (!root) {
  throw new Error("The #root element is missing from index.html.");
}

if (import.meta.env.MODE === "app") {
  document.documentElement.classList.add("app");
  void import("./native").then(({ handleBackButton }) => handleBackButton());
}

createRoot(root).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
