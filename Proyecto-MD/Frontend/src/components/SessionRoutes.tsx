import type { ReactNode } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { useAuthUser, usePermission } from "@/hooks/useAuth";
import { ErrorNotice } from "@/components/Workflow";

export function SessionRoute({ guest = false, children }: { guest?: boolean; children: ReactNode }) {
  const { data: user, isPending, error } = useAuthUser();
  const [params] = useSearchParams();
  if (isPending) return <p className="m-6 text-sm">Comprobando sesión…</p>;
  if (error) return <div className="m-6"><ErrorNotice error={error} />
    <button className="action-secondary mt-3" onClick={() => window.location.reload()}>Reintentar</button>
  </div>;
  if (guest && user && params.get("acceso") !== "administracion") return <Navigate to="/" replace />;
  if (!guest && !user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function Allowed({ permission, children }: { permission: string; children: ReactNode }) {
  const allowed = usePermission(permission);
  return allowed ? <>{children}</> : <p role="alert" className="workflow-panel">No tienes acceso a esta sección.</p>;
}

export function Home() {
  const { data } = useAuthUser();
  const destinosDeTrabajo: Record<string, [string, string]> = {
    Gerencia: ["view_orden", "/ordenes"], Comercial: ["view_orden", "/ordenes"],
    Producción: ["view_orden", "/kanban"], Inventario: ["view_materiaprima", "/inventario"],
    Finanzas: ["view_transaccion", "/dashboard"],
  };
  if (data && !data.puede_administrar && data.grupos?.length === 1) {
    const destino = destinosDeTrabajo[data.grupos[0]];
    if (destino && data.permissions.includes(`crm.${destino[0]}`)) return <Navigate to={destino[1]} replace />;
  }
  const destinations = [
    ["transaccion", "/dashboard"], ["orden", "/ordenes"], ["materiaprima", "/inventario"],
    ["cliente", "/clientes"], ["catalogoitem", "/catalogo"],
  ];
  const destination = destinations.find(([model]) => data?.permissions.includes(`crm.view_${model}`));
  if (destination) return <Navigate to={destination[1]} replace />;
  return <p className="workflow-panel">Tu cuenta aún no tiene permisos. Solicita acceso al administrador.</p>;
}

