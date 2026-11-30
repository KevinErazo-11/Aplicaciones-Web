import { useRef, useState } from "react";
import {
  ArrowRight, CalendarDays, ChevronDown, Download, MoreHorizontal,
} from "lucide-react";
import { Link } from "react-router-dom";
import { ErrorNotice, Field } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import { ecuadorToday, formatDateOnly } from "@/lib-format";
import type { DashboardData, EstadoOrden } from "@/types/api.types";
import ExecutiveAnalysis from "./ExecutiveAnalysis";
import { useDashboard, type ReportPeriod } from "./useReportes";

const orderStates: { key: EstadoOrden; label: string; color: string }[] = [
  { key: "COTIZADO", label: "Cotizado", color: "#807a72" },
  { key: "PENDIENTE_PAGO", label: "Pendiente de pago", color: "#ab8418" },
  { key: "EN_DISENIO", label: "En diseño", color: "#315a9b" },
  { key: "EN_PRODUCCION", label: "En producción", color: "#9b327c" },
  { key: "LISTO_ENTREGA", label: "Listo para entrega", color: "#42765e" },
  { key: "ENTREGADO", label: "Entregado", color: "#669476" },
  { key: "CANCELADO", label: "Cancelado", color: "#a64a3b" },
];

function saveSummary(data: DashboardData) {
  const { inicio, fin } = data.periodo;
  const { finanzas, analisis } = data;
  const rows = [
    ["Inicio", "Fin", "Cobros registrados USD", "Egresos USD", "Flujo neto registrado USD", "Flujo como % de los cobros", "Saldo IVA USD"],
    [inicio, fin, finanzas.ingresos_brutos, finanzas.egresos_totales, finanzas.utilidad_neta,
      analisis?.margen ?? "", finanzas.saldo_iva],
  ];
  const file = new Blob(["\uFEFF", rows.map((row) => row.join(",")).join("\r\n"), "\r\n"], {
    type: "text/csv;charset=utf-8",
  });
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = `md-resumen-financiero-${inicio}-${fin}.csv`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function PeriodPicker({ displayed, onApply }: {
  displayed: ReportPeriod;
  onApply: (period?: ReportPeriod) => void;
}) {
  const picker = useRef<HTMLDetailsElement>(null);
  const currentLabel = `${formatDateOnly(displayed.inicio)} – ${formatDateOnly(displayed.fin)}`;

  return <details ref={picker} className="period-picker">
    <summary className="action-secondary" aria-label={`Período: ${currentLabel}`}>
      <CalendarDays size={15} aria-hidden="true" />
      <span>{currentLabel}</span>
      <ChevronDown size={14} aria-hidden="true" />
    </summary>
    <form className="period-form" key={currentLabel} onSubmit={(event) => {
      event.preventDefault();
      const values = new FormData(event.currentTarget);
      const inicio = String(values.get("inicio"));
      const fin = String(values.get("fin"));
      if (inicio > fin) {
        const end = event.currentTarget.elements.namedItem("fin") as HTMLInputElement;
        end.setCustomValidity("La fecha final debe ser igual o posterior a la inicial.");
        end.reportValidity();
        return;
      }
      onApply({ inicio, fin });
      if (picker.current) picker.current.open = false;
    }}>
      <div className="grid grid-cols-2 gap-2">
        <Field label="Desde"><input className="field-control" name="inicio" type="date" required defaultValue={displayed.inicio}
          onChange={(event) => (event.currentTarget.form?.elements.namedItem("fin") as HTMLInputElement | null)?.setCustomValidity("")} /></Field>
        <Field label="Hasta"><input className="field-control" name="fin" type="date" required defaultValue={displayed.fin}
          onChange={(event) => event.currentTarget.setCustomValidity("")} /></Field>
      </div>
      <div className="mt-3 flex flex-wrap justify-between gap-2">
        <button type="button" className="action-secondary" onClick={(event) => {
          event.currentTarget.form?.reset();
          (event.currentTarget.form?.elements.namedItem("fin") as HTMLInputElement | null)?.setCustomValidity("");
          onApply();
          if (picker.current) picker.current.open = false;
        }}>Mes actual</button>
        <button type="submit" className="action-primary">Aplicar período</button>
      </div>
    </form>
  </details>;
}

function OrderSummary({ counts }: { counts: DashboardData["produccion"] }) {
  const visible = orderStates.slice(1, 5);
  const total = visible.reduce((sum, {key}) => sum + (counts[key] ?? 0), 0);
  return <section className="workflow-panel dashboard-panel" aria-labelledby="states-title">
    <div className="dashboard-panel-heading">
      <h2 className="section-title" id="states-title">Carga de órdenes activas</h2>
      <Link to="/ordenes" className="dashboard-link">Ver órdenes <ArrowRight size={14} aria-hidden="true" /></Link>
    </div>
    <ul className="order-summary">
      {visible.map(({ key, label, color }) => {
        const value = counts[key] ?? 0;
        return <li key={key}>
          <span className="order-state-label"><i style={{ backgroundColor: color }} />{label}</span>
          <span className="order-state-track" aria-hidden="true"><i style={{
            width: `${total ? value / total * 100 : 0}%`, backgroundColor: color,
          }} /></span>
          <span className="order-state-value">{value}</span>
        </li>;
      })}
    </ul>
    <p className="mt-3 text-xs text-stone-600">Estado actual · no incluye cotizaciones, entregadas ni canceladas.</p>
  </section>;
}

export default function DashboardPage() {
  const [period, setPeriod] = useState<ReportPeriod>();
  const { data: result, isPending, error } = useDashboard(period);
  // No conservar el resumen visible ante un rechazo de acceso o error de actualización.
  const data = error ? undefined : result;
  const canSeeOrders = usePermission("view_orden");
  const today = ecuadorToday();
  const displayed = period ?? data?.periodo ?? { inicio: `${today.slice(0, 7)}-01`, fin: today };
  const counts = data?.produccion ?? {};
  const active = orderStates.slice(1, 5).reduce((sum, { key }) => sum + (counts[key] ?? 0), 0);

  return <div className="dashboard">
    <header className="dashboard-header">
      <div>
        <h1 className="page-title">Panel de control</h1>
        <p className="mt-1.5 text-sm text-stone-600">Inteligencia empresarial</p>
      </div>
      <div className="dashboard-actions">
        <PeriodPicker displayed={displayed} onApply={setPeriod} />
        {data && <details className="period-picker"><summary className="action-secondary" aria-label="Opciones del panel"><MoreHorizontal size={18}/></summary><div className="period-form" style={{left:"auto",right:0,width:"min(220px, calc(100vw - 38px))"}}><button type="button" className="action-secondary w-full" onClick={event=>{saveSummary(data);event.currentTarget.closest("details")?.removeAttribute("open");}}><Download size={16}/> Exportar CSV</button></div></details>}
      </div>
    </header>

    <ErrorNotice error={error} />
    {isPending && <p className="workflow-panel text-sm text-stone-600" role="status">Cargando resumen…</p>}

    {data && <ExecutiveAnalysis data={data}
      operationsPanel={canSeeOrders && <><div className="work-desk"><section className="production-hero">
      <div className="production-hero-content">
        <div>
          <h2>Mesa de producción</h2>
          <p className="production-count"><strong>{active}</strong> <span>{active === 1 ? "orden activa" : "órdenes activas"}</span></p>
        </div>
        <Link to="/kanban" className="production-cta">Ver tablero <ArrowRight size={16} aria-hidden="true" /></Link>
      </div>
      <div className="hero-art" aria-hidden="true"><i /><i /><i /></div>
    </section>
    <section className="agenda" aria-labelledby="entregas-titulo">
      <div className="dashboard-panel-heading"><h2 id="entregas-titulo" className="section-title">Próximas entregas</h2>
        <CalendarDays size={17} aria-hidden="true" /></div>
      {data.entregas.length === 0 ? <p className="p-4 text-sm">No hay pedidos confirmados con fecha de entrega.</p> :
        <ul>{data.entregas.slice(0,4).map(o => <li key={o.id}><Link to={`/ordenes/${o.id}`}>
          <span className="agenda-date"><b>{o.fecha_compromiso.slice(8)}</b>{new Intl.DateTimeFormat("es-EC", { month: "short", timeZone: "UTC" }).format(new Date(o.fecha_compromiso))}</span>
          <span className="agenda-client"><b>{o.cliente__razon_social}</b><small>{o.numero_orden} · {orderStates.find(s => s.key === o.estado)?.label}</small></span>
          <span className={o.fecha_compromiso < today ? "agenda-late" : ""}>{o.fecha_compromiso < today ? "Vencida" : o.fecha_compromiso === today ? "Hoy" : ""}</span>
          <ArrowRight size={15} /></Link></li>)}</ul>}
    </section></div>
      <OrderSummary counts={counts} /></>} />}
  </div>;
}
