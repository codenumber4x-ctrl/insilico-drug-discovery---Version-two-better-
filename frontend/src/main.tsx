import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ReactDOM from "react-dom/client";
import { RouterProvider, createBrowserRouter, Navigate } from "react-router-dom";

import App from "./App";
import "./index.css";
import DesignWorkspace from "./pages/DesignWorkspace";
import HitTriage from "./pages/HitTriage";
import PipelineRunner from "./pages/PipelineRunner";
import TargetStudio from "./pages/TargetStudio";

const queryClient = new QueryClient();

const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/target-studio" replace /> },
      { path: "target-studio", element: <TargetStudio /> },
      { path: "design", element: <DesignWorkspace /> },
      { path: "triage", element: <HitTriage /> },
      { path: "pipelines", element: <PipelineRunner /> },
    ],
  },
]);

// Note: React.StrictMode is intentionally omitted — Ketcher's editor does not
// support StrictMode's double-mount in dev and throws eventBus errors under it.
ReactDOM.createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={queryClient}>
    <RouterProvider router={router} />
  </QueryClientProvider>,
);
