import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Boxes, CalendarDays, ChevronRight, ClipboardList, Columns3, Home, LayoutDashboard, LogOut, Menu, Package, Receipt, Users, X,
} from "lucide-react";
import { useAuth, useAuthUser } from "@/hooks/useAuth";
import BrandMark from "@/components/BrandMark";

const NAV_ITEMS = [
  { to: "/dashboard", icon: LayoutDashboard, label: "Panel de control", model: "transaccion" },
  { to: "/ordenes", icon: ClipboardList, label: "Órdenes", model: "orden" },
  { to: "/kanban", icon: Columns3, label: "Producción", model: "orden" },
  { to: "/clientes", icon: Users, label: "Clientes", model: "cliente" },
  { to: "/catalogo", icon: Package, label: "Catálogo", model: "catalogoitem" },
  { to: "/inventario", icon: Boxes, label: "Inventario", model: "materiaprima" },
  { to: "/transacciones", icon: Receipt, label: "Finanzas", model: "transaccion" },
] as const;

const displayDate = new Intl.DateTimeFormat("es-EC", {
  day: "numeric", month: "short", year: "numeric", timeZone: "America/Guayaquil",
});

function Sidebar({ permissions, onNavigate, mobile = false }: {
  permissions: string[];
  onNavigate?: () => void;
  mobile?: boolean;
}) {
  const { logout } = useAuth();
  const [logoutError, setLogoutError] = useState(false);
  const [leaving, setLeaving] = useState(false);

  async function handleLogout() {
    setLeaving(true);
    setLogoutError(false);
    try {
      await logout();
    } catch {
      setLogoutError(true);
    } finally {
      setLeaving(false);
    }
  }

  return <>
    <div className="sidebar-brand">
      <Link to="/" onClick={onNavigate} className="sidebar-brand-link">
        <BrandMark />
        <span>Marketing & Diseño</span>
      </Link>
      {mobile && <button className="sidebar-close" aria-label="Cerrar menú" onClick={onNavigate}><X size={21} /></button>}
    </div>
    <nav aria-label="Navegación principal" className="sidebar-nav">
      {NAV_ITEMS.filter(({ model }) => permissions.includes(`crm.view_${model}`)).map(({ to, icon: Icon, label }) => (
        <NavLink key={to} to={to} onClick={onNavigate}
          className={({ isActive }) => `sidebar-link${isActive ? " sidebar-link-active" : ""}`}>
          <Icon size={18} aria-hidden="true" strokeWidth={1.8} />
          {label}
        </NavLink>
      ))}
    </nav>
    <div className="sidebar-footer">
      <button className="sidebar-link w-full" type="button" disabled={leaving} onClick={handleLogout}>
        <LogOut size={17} aria-hidden="true" />
        {leaving ? "Cerrando sesión…" : "Cerrar sesión"}
      </button>
      {logoutError && <p role="alert" className="px-2 pt-2 text-sm text-red-200">No se pudo cerrar la sesión. Reintenta.</p>}
    </div>
  </>;
}

export default function Layout() {
  const { data: user } = useAuthUser();
  const { pathname } = useLocation();
  const drawer = useRef<HTMLDialogElement>(null);
  const main = useRef<HTMLElement>(null);
  const part = NAV_ITEMS.find(({ to }) => pathname === to || pathname.startsWith(`${to}/`));
  const permissions = user?.permissions ?? [];
  const initial = user?.username.trim().charAt(0).toUpperCase();

  useEffect(() => {
    main.current?.scrollTo({ top: 0 });
  }, [pathname]);

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 1024px)");
    const closeOnDesktop = () => { if (desktop.matches) drawer.current?.close(); };
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);

  return <div className="workspace-shell">
    <a className="skip-link" href="#contenido">Ir al contenido</a>
    <aside className="workspace-sidebar">
      <Sidebar permissions={permissions} />
    </aside>
    <dialog ref={drawer} className="workspace-drawer" aria-label="Menú principal"
      onClick={(event) => { if (event.target === event.currentTarget) drawer.current?.close(); }}>
      <div className="workspace-drawer-inner">
        <Sidebar permissions={permissions} mobile onNavigate={() => drawer.current?.close()} />
      </div>
    </dialog>

    <div className="workspace-main">
      <header className="workspace-topbar">
        <div className="flex min-w-0 items-center gap-2.5">
          <button type="button" className="action-secondary lg:hidden" aria-label="Abrir menú" aria-haspopup="dialog"
            onClick={() => drawer.current?.showModal()}><Menu size={19} /></button>
          <nav aria-label="Ubicación" className="flex min-w-0 items-center gap-2 text-sm">
            <Link to="/" className="topbar-home"><Home size={15} aria-hidden="true" /><span className="hidden sm:inline">Inicio</span><span className="sr-only sm:hidden">Inicio</span></Link>
            {part && <>
              <ChevronRight size={13} aria-hidden="true" className="shrink-0 text-stone-400" />
              {pathname === part.to
                ? <span aria-current="page" className="truncate font-medium text-ink">{part.label}</span>
                : <Link to={part.to} className="truncate font-medium text-ink hover:text-brand-700">{part.label}</Link>}
            </>}
          </nav>
        </div>
        <div className="flex shrink-0 items-center gap-4">
          <span className="hidden items-center gap-2 border-r border-line pr-4 text-xs font-medium text-stone-600 sm:flex">
            <CalendarDays size={15} aria-hidden="true" /> {displayDate.format(new Date())}
          </span>
          {user?.puede_administrar && <a href="/admin/" className="dashboard-link">Administración</a>}
          {user && <div className="flex items-center gap-2" title={user.username}>
            <span className="account-avatar" aria-hidden="true">{initial}</span>
            <span className="hidden max-w-36 truncate text-sm font-semibold text-ink md:inline">{user.username}{!!user.grupos?.length && <small className="block truncate font-normal text-stone-600">{user.grupos.join(" · ")}</small>}</span>
            <span className="sr-only md:hidden">{user.username}</span>
          </div>}
        </div>
      </header>
      <main className="workspace-content" id="contenido" ref={main} tabIndex={-1}>
        <div className="content-inner"><Outlet /></div>
      </main>
    </div>
  </div>;
}
