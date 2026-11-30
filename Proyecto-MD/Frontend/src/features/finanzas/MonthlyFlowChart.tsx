import { useState } from "react";
import { BarChart3 } from "lucide-react";
import { ErrorNotice } from "@/components/Workflow";
import { formatUsd } from "@/lib-format";
import { useMonthlyFlow, type MonthlyFlow } from "./useReportes";

const monthLabel = new Intl.DateTimeFormat("es-EC", { month: "short", timeZone: "UTC" });
const monthFull = new Intl.DateTimeFormat("es-EC", { month: "long", timeZone: "UTC" });
const series = ["ingresos", "egresos"] as const;

function Chart({ year, movements }: { year: number; movements: MonthlyFlow[] }) {
  const [selected, setSelected] = useState<string>();
  const months = Array.from({ length: 12 }, (_, index) => {
    const month = `${year}-${String(index + 1).padStart(2, "0")}`;
    const data = movements.find((movement) => movement.mes === month);
    return {
      id: month,
      date: new Date(`${month}-01T00:00:00Z`),
      ingresos: Number(data?.ingresos ?? 0),
      egresos: Number(data?.egresos ?? 0),
    };
  });
  const active = months.find((month) => month.id === (selected ?? movements.at(-1)?.mes));
  const values = months.flatMap((month) => [month.ingresos, month.egresos]);
  const maximum = Math.max(0, ...values);
  const minimum = Math.min(0, ...values);
  const range = maximum - minimum || 1;
  const baseline = maximum / range * 100;

  if (!movements.length) return <div className="flow-empty">
    <BarChart3 size={24} strokeWidth={1.5} aria-hidden="true" />
    <p>Sin movimientos registrados en {year}.</p>
  </div>;

  return <>
    <div className="flow-legend">
      <span><i className="flow-key flow-ingresos" />Ingresos</span>
      <span><i className="flow-key flow-egresos" />Egresos</span>
    </div>
    <div className="flow-scroll" tabIndex={0} role="region" aria-label="Flujo mensual. Desplazable en pantalla estrecha.">
      <div className="flow-grid">
        {months.map((month) => (
          <button type="button" className="flow-month" key={month.id}
            aria-label={`${monthFull.format(month.date)}, ingresos ${formatUsd(month.ingresos)}, egresos ${formatUsd(month.egresos)}`}
            aria-pressed={active?.id === month.id} onClick={() => setSelected(month.id)}>
            <span className="flow-plot" aria-hidden="true">
              <i className="flow-baseline" style={{ top: `${baseline}%` }} />
              {series.map((field) => {
                const value = month[field];
                const top = value >= 0 ? (maximum - value) / range * 100 : baseline;
                return <i key={field} className={`flow-bar flow-${field}`} style={{
                  top: `${top}%`, height: `${Math.abs(value) / range * 100}%`,
                }} />;
              })}
            </span>
            <span className="flow-label">{monthLabel.format(month.date).replace(".", "")}</span>
          </button>
        ))}
      </div>
    </div>
    {active && <div className="flow-values" aria-live="polite">
      <span className="capitalize">{monthFull.format(active.date)}</span>
      <span>Ingresos <strong>{formatUsd(active.ingresos)}</strong></span>
      <span>Egresos <strong>{formatUsd(active.egresos)}</strong></span>
    </div>}
  </>;
}

export default function MonthlyFlowChart({ year }: { year: number }) {
  const { data, isPending, error } = useMonthlyFlow(year);
  return <section className="workflow-panel dashboard-panel" aria-labelledby="flow-title">
    <div className="dashboard-panel-heading">
      <h2 className="section-title" id="flow-title">Flujo mensual</h2>
      <span className="text-sm font-medium text-stone-600">{year}</span>
    </div>
    <ErrorNotice error={error} />
    {isPending && <p className="my-4 text-sm text-stone-600" role="status">Cargando movimientos…</p>}
    {data && <Chart key={year} year={year} movements={data} />}
  </section>;
}
