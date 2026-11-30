import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { Link } from "react-router-dom";
import api from "@/api/axios";
import { SortHeader } from "@/components/SortControl";
import { ErrorNotice } from "@/components/Workflow";
import { formatUsd, formatDateOnly } from "@/lib-format";
import { useAuthUser } from "@/hooks/useAuth";
import type { ExecutiveData } from "./ExecutiveAnalysis";
import type { ReportPeriod } from "./useReportes";

export type WorkGroup = "" | "positiva" | "negativa" | "neutra" | "sin_consumo";
export type WorkRow = { id: number; numero: string; cliente: string; cobros: string; materiales: string; diferencia: string; consumo_registrado: boolean; grupo: Exclude<WorkGroup, ""> };
export type WorkSummary = { total: number; cobros: string; materiales: string; diferencia: string; positiva: number; negativa: number; neutra: number; sin_consumo: number };
const groups = [
  { id: "positiva", label: "Cobros superan materiales", color: "#558269" },
  { id: "negativa", label: "Cobros inferiores a materiales", color: "#b95848" },
  { id: "neutra", label: "Cobros iguales a materiales", color: "#b5a179" },
  { id: "sin_consumo", label: "Sin consumo registrado", color: "#d6d3ce" },
] as const;

function OrderCell({ row }: { row: WorkRow }) {
  const { data: user } = useAuthUser();
  return <>{user?.permissions.includes("crm.view_orden") ? <Link className="dashboard-link" to={`/ordenes/${row.id}`}>{row.numero}</Link> : <span className="font-medium">{row.numero}</span>}<p className="text-xs text-stone-600">{row.cliente}</p></>;
}

export function WorkOverview({ a, onExplore }: { a: ExecutiveData; onExplore: (group: WorkGroup) => void }) {
  const r = a.resumen_trabajos;
  return <section className="workflow-panel space-y-4">
    <div className="flex flex-wrap items-start justify-between gap-2"><div><h2 className="section-title">Cobertura de materiales por trabajo</h2><p className="mt-1 text-xs text-stone-600">{r.total.toLocaleString("es-EC")} órdenes con cobros o consumos en el período</p></div><button type="button" className="dashboard-link" onClick={()=>onExplore("")}>Explorar resultados <ArrowRight size={14}/></button></div>
    {!r.total ? <p className="text-sm text-stone-600">No hay órdenes con cobros vinculados o consumos registrados en este período.</p> : <>
      <div className="grid grid-cols-2 gap-3 border-b border-line pb-3 sm:grid-cols-3">
        {[['Cobros vinculados',r.cobros],['Materiales registrados',r.materiales],['Excedente parcial',r.diferencia]].map(([label,value])=><div key={label}><p className="text-xs text-stone-600">{label}</p><p className="mt-1 text-xl font-semibold tabular-nums break-words">{formatUsd(value)}</p></div>)}
      </div>
      <div className="flex h-2.5 overflow-hidden rounded-full" aria-hidden="true">{groups.map(g=><div key={g.id} style={{width:`${r[g.id]/r.total*100}%`,backgroundColor:g.color}}/>)}</div>
      <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2">{groups.map(g=><button key={g.id} type="button" onClick={()=>onExplore(g.id)} className="flex min-h-9 items-center gap-2 rounded text-left text-sm hover:bg-stone-50"><span className="h-2 w-2 shrink-0 rounded-sm" style={{backgroundColor:g.color}}/><span className="flex-1">{g.label}</span><strong className="tabular-nums">{r[g.id]}</strong><span className="w-12 text-right text-xs text-stone-600">{(100*r[g.id]/r.total).toLocaleString("es-EC",{maximumFractionDigits:1})}%</span></button>)}</div>
      <p className="text-xs text-stone-600">No incluye mano de obra ni gastos indirectos; no equivale a rentabilidad.</p><p className="text-sm leading-relaxed">{r.sin_consumo===r.total ? "No hay consumos registrados para evaluar la cobertura de materiales." : r.negativa ? `${r.negativa} trabajos con materiales registrados tienen cobros inferiores a esos costos. Revisa los pagos y las fechas de registro antes de concluir que existe una pérdida.` : "No se detectaron cobros inferiores a los materiales entre los trabajos con consumos registrados."} {r.sin_consumo>0 && `${r.sin_consumo} no tienen consumos en este intervalo; pueden ser servicios o tener costos de otro período.`}</p>
      {a.trabajos.length>0 && <div className="border-t border-line pt-3"><div className="flex items-center justify-between gap-2"><h3 className="text-sm font-semibold">Trabajos por revisar</h3><button className="dashboard-link" type="button" onClick={()=>onExplore("negativa")}>Ver {r.negativa} <ArrowRight size={13}/></button></div><p className="mt-1 text-xs text-stone-600">Mayores diferencias negativas, hasta cinco.</p><div className="mt-2 overflow-x-auto"><table className="data-table"><thead><tr><th>Orden / cliente</th><th className="text-right">Diferencia</th></tr></thead><tbody>{a.trabajos.map(t=><tr key={t.id}><td><OrderCell row={t}/></td><td className="text-right font-medium tabular-nums text-red-800">{formatUsd(t.diferencia)}</td></tr>)}</tbody></table></div></div>}
    </>}
    <details className="text-xs text-stone-600"><summary className="cursor-pointer font-medium">Cómo interpretar este indicador</summary><p className="mt-2 leading-relaxed">Cobros vinculados menos consumos registrados en el mismo período. Incluye contra-asientos por fecha de emisión. No incluye mano de obra, gastos indirectos ni costos fuera del período. No es utilidad por orden. Los cuatro grupos son excluyentes; sin consumo registrado no significa costo cero.</p></details>
  </section>;
}

export function WorkDetails({ period, initialGroup, onBack }: { period: ReportPeriod; initialGroup: WorkGroup; onBack: () => void }) {
  const [group,setGroup]=useState(initialGroup), [draft,setDraft]=useState(""), [search,setSearch]=useState(""), [page,setPage]=useState(1), [size,setSize]=useState(10);
  const [field,setField]=useState(""), [desc,setDesc]=useState(false);
  const { data: user } = useAuthUser();
  const { data: result,error,isPending }=useQuery({queryKey:["executive-work-detail",user?.id,period,group,search,page,size,field,desc],queryFn:async({signal})=>(await api.get<{count:number;page:number;pages:number;results:WorkRow[]}>("/finanzas/reportes/trabajos/",{signal,params:{fecha_inicio:period.inicio,fecha_fin:period.fin,grupo:group,search,page,page_size:size,ordering:field?`${desc?"-":""}${field}`:""}})).data,enabled:!!user,retry:false});
  const data=error?undefined:result;
  const sort={field,desc,onChange:(f:string,d:boolean)=>{setField(f);setDesc(d);setPage(1);}};
  return <section className="workflow-panel space-y-4">
    <button type="button" className="dashboard-link" onClick={onBack}><ArrowLeft size={15}/> Volver al análisis</button>
    <div><h2 className="text-xl font-semibold">Resultados por trabajo</h2><p className="mt-1 text-xs text-stone-600">{formatDateOnly(period.inicio)} – {formatDateOnly(period.fin)} · No equivale a utilidad por orden.</p></div>
    <div className="flex flex-wrap items-end gap-3"><form className="flex flex-1 min-w-[200px] items-end gap-2" onSubmit={e=>{e.preventDefault();setSearch(draft.trim());setPage(1);}}><label className="flex-1 text-xs text-stone-600">Buscar orden o cliente<input className="field-control mt-1" value={draft} onChange={e=>{setDraft(e.target.value);if(!e.target.value){setSearch("");setPage(1);}}} type="search" maxLength={200}/></label><button className="action-secondary" aria-label="Buscar" type="submit"><Search size={16}/></button></form><label className="text-xs text-stone-600">Resultado<select className="field-control mt-1" value={group} onChange={e=>{setGroup(e.target.value as WorkGroup);setPage(1);}}><option value="">Todos</option>{groups.map(g=><option key={g.id} value={g.id}>{g.label}</option>)}</select></label></div>
    <ErrorNotice error={error}/>{isPending && <p role="status" className="text-sm text-stone-600">Cargando resultados…</p>}
    {data && <><div className="flex items-center justify-between gap-2 text-xs text-stone-600"><span>{data.count.toLocaleString("es-EC")} resultados</span>{field && <button type="button" className="dashboard-link" onClick={()=>sort.onChange("",false)}>Restablecer orden</button>}</div><div className="overflow-x-auto"><table className="data-table"><thead><tr><SortHeader column="numero" {...sort}>Orden</SortHeader><SortHeader column="cliente" {...sort}>Cliente</SortHeader><SortHeader column="cobros" {...sort}>Cobros</SortHeader><SortHeader column="materiales" {...sort}>Materiales</SortHeader><SortHeader column="diferencia" {...sort}>Diferencia</SortHeader></tr></thead><tbody>{data.results.map(t=><tr key={t.id}><td>{user?.permissions.includes("crm.view_orden")?<Link className="dashboard-link" to={`/ordenes/${t.id}`}>{t.numero}</Link>:t.numero}</td><td>{t.cliente}</td><td className="tabular-nums">{formatUsd(t.cobros)}</td><td className="tabular-nums">{t.consumo_registrado?formatUsd(t.materiales):"Sin registro"}</td><td className={`tabular-nums ${t.grupo==="negativa"?"text-red-800":""}`}>{formatUsd(t.diferencia)}</td></tr>)}</tbody></table></div>{!data.count && <p className="text-sm text-stone-600">No hay resultados para estos criterios.</p>}
    <nav className="flex flex-wrap items-center justify-between gap-3 text-sm" aria-label="Paginación de resultados"><label className="flex items-center gap-2 text-xs text-stone-600">Por página<select className="field-control" value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,25,50].map(n=><option key={n}>{n}</option>)}</select></label><div className="flex items-center gap-2"><button type="button" className="action-secondary" aria-label="Anterior" disabled={data.page<=1} onClick={()=>setPage(data.page-1)}><ChevronLeft size={16}/></button><span>Página {data.page} de {data.pages}</span><button type="button" className="action-secondary" aria-label="Siguiente" disabled={data.page>=data.pages} onClick={()=>setPage(data.page+1)}><ChevronRight size={16}/></button></div></nav></>}
  </section>;
}
