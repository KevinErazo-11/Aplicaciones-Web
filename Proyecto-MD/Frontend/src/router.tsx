import { createBrowserRouter, Navigate } from "react-router-dom";
import { Allowed, Home, SessionRoute } from "@/components/SessionRoutes";
import Layout from "@/components/Layout";
import LoginPage from "@/features/auth/LoginPage";
import DashboardPage from "@/features/finanzas/DashboardPage";
import KanbanBoard from "@/features/kanban/KanbanBoard";
import ClientesPage from "@/features/crm/clientes/ClientesPage";
import CatalogoPage from "@/features/crm/catalogo/CatalogoPage";
import OrdenDetailPage from "@/features/crm/ordenes/OrdenDetailPage";
import OrdenesPage from "@/features/crm/ordenes/OrdenesPage";
import TransaccionesPage from "@/features/finanzas/TransaccionesPage";
import InventarioPage from "@/features/inventario/InventarioPage";

export const router = createBrowserRouter([
  { path: "/login", element: <SessionRoute guest><LoginPage /></SessionRoute> },
  {
    path: "/",
    element: <SessionRoute><Layout /></SessionRoute>,
    children: [
      { index: true, element: <Home /> },
      { path: "dashboard", element: <Allowed permission="view_transaccion"><DashboardPage /></Allowed> },
      { path: "kanban", element: <Allowed permission="view_orden"><KanbanBoard /></Allowed> },
      { path: "clientes", element: <Allowed permission="view_cliente"><ClientesPage /></Allowed> },
      { path: "catalogo", element: <Allowed permission="view_catalogoitem"><CatalogoPage /></Allowed> },
      { path: "ordenes", element: <Allowed permission="view_orden"><OrdenesPage /></Allowed> },
      { path: "ordenes/:id", element: <Allowed permission="view_orden"><OrdenDetailPage /></Allowed> },
      { path: "transacciones", element: <Allowed permission="view_transaccion"><TransaccionesPage /></Allowed> },
      { path: "inventario", element: <Allowed permission="view_materiaprima"><InventarioPage /></Allowed> },
    ],
  },
  { path: "*", element: <Navigate to="/" replace /> },
]);
