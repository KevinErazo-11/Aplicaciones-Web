import SortControl, { orderParam, SortHeader } from "@/components/SortControl";
import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";
import api from "@/api/axios";
import { ErrorNotice, Field, Pager } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import { ecuadorToday, formatDateOnly, formatUsd } from "@/lib-format";

type Registro = {
  cantidad: number;
  count: number;
  next: string | null;
  previous: string | null;
  resumen: { sentido: string; importe: string; iva_total: string }[];
  recientes: { id: number; serie: string; razon_contraparte: string; sentido: string; emision: string; total: string }[];
};
const ruta = "/finanzas/facturas-xml/";

export default function FacturasXml() {
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const ordering = orderParam(sort, desc);
  const [mes, setMes] = useState(ecuadorToday().slice(0, 7));
  const [ambiente, setAmbiente] = useState("2");
  const [aviso, setAviso] = useState("");
  const archivo = useRef<HTMLInputElement>(null);
  const cache = useQueryClient();
  const puedeCargar = usePermission("add_transaccion");
  const registro = useQuery({
    queryKey: ["facturas-xml", mes, ambiente, page, ordering],
    queryFn: async ({ signal }) => (await api.get<Registro>(ruta, { params: { mes, ambiente, page, ordering }, signal })).data,
    enabled: !!mes,
  });
  const carga = useMutation({
    mutationFn: async (form: FormData) => (await api.post<{ creada: boolean; serie: string; mes: string; ambiente: string }>(ruta, form)).data,
    onSuccess: (r) => {
      setMes(r.mes); setAmbiente(r.ambiente); setPage(1); setAviso(r.creada ? `Factura ${r.serie} registrada.` : `La factura ${r.serie} ya estaba registrada.`);
      if (archivo.current) archivo.current.value = "";
      void cache.invalidateQueries({ queryKey: ["facturas-xml"] });
    },
  });
  return <section className="workflow-panel space-y-4" aria-label="Registro de facturas XML">
    <div className="dashboard-panel-heading flex-wrap gap-3">
      <div><h2 className="section-title flex items-center gap-2"><FileText size={18} /> Facturas XML</h2>
        <p className="mt-1 text-sm text-stone-600">Compras y ventas según la fecha de emisión del comprobante.</p></div>
      {mes && <a className="action-secondary" href={`${api.defaults.baseURL}${ruta}?mes=${mes}&ambiente=${ambiente}&formato=csv${ordering ? `&ordering=${encodeURIComponent(ordering)}` : ""}`}>
        <Download size={15} /> Descargar registro CSV</a>}
    </div>
    <div className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <Field label="Mes de emisión"><input type="month" className="field-control" value={mes} onChange={e => { setMes(e.target.value); setPage(1); }} /></Field>
      <Field label="Ambiente del comprobante"><select className="field-control" value={ambiente} onChange={e => { setAmbiente(e.target.value); setPage(1); }}>
        <option value="2">Producción</option><option value="1">Pruebas</option></select></Field>
      <SortControl options={[["serie", "Serie"], ["razon_contraparte", "Contraparte"], ["sentido", "Compra o venta"], ["emision", "Fecha de emisión", "date"], ["registrado_en", "Fecha de registro", "date"], ["total", "Total", "number"], ["subtotal", "Subtotal", "number"], ["iva", "IVA", "number"], ["ruc_emisor", "RUC emisor"], ["identificacion_comprador", "Identificación comprador"]]} field={sort} desc={desc}
        onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }} />
    </div>
    {puedeCargar && <form className="xml-import" onSubmit={e => {
      e.preventDefault(); setAviso(""); carga.mutate(new FormData(e.currentTarget));
    }}>
      <Field label="Archivo XML con autorización"><input className="field-control" name="archivo" type="file" required accept=".xml,application/xml,text/xml" ref={archivo} /></Field>
      <button type="submit" disabled={carga.isPending} className="action-primary">{carga.isPending ? "Importando…" : "Importar factura"}</button>
    </form>}
    <p className="text-xs text-stone-600">El registro lee el estado indicado en el XML. Comprueba su vigencia en el portal oficial.{" "}<a className="dashboard-link" target="_blank" rel="noreferrer" href="https://srienlinea.sri.gob.ec/comprobantes-electronicos-internet/publico/validezComprobantes.jsf">Consultar en el SRI</a></p>
    {aviso && <p role="status">{aviso}</p>}<ErrorNotice error={carga.error || registro.error} />
    {mes && registro.isPending && <p role="status">Consultando facturas…</p>}
    {registro.data && <><div className="flex flex-wrap gap-x-6 gap-y-2 border-y py-3 text-sm">
      <strong>{registro.data.cantidad} facturas</strong>
      {["VENTA", "COMPRA"].map(sentido => <span key={sentido}>IVA en {sentido === "VENTA" ? "ventas" : "compras"} <b>{formatUsd(registro.data.resumen.find(r => r.sentido === sentido)?.iva_total ?? 0)}</b></span>)}
    </div>
    {registro.data.cantidad === 0 ? <p className="text-sm text-stone-600">Aún no hay facturas importadas para este mes y ambiente.</p> :
      <div className="list-panel"><table className="data-table responsive-table min-w-[36rem]"><thead><tr><SortHeader column="serie" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Serie</SortHeader><SortHeader column="razon_contraparte" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Contraparte</SortHeader><SortHeader column="sentido" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Tipo</SortHeader><SortHeader column="emision" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Emisión</SortHeader><SortHeader column="total" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Total</SortHeader><th scope="col">Archivo</th></tr></thead><tbody>{registro.data.recientes.map(f => <tr key={f.id}>
        <td className="mobile-primary font-semibold">{f.serie}</td><td data-label="Contraparte">{f.razon_contraparte}</td><td data-label="Tipo">{f.sentido}</td><td data-label="Emisión">{formatDateOnly(f.emision)}</td><td data-label="Total">{formatUsd(f.total)}</td>
        <td className="mobile-actions"><a className="dashboard-link" href={`${api.defaults.baseURL}${ruta}${f.id}/original/`}>XML original</a></td>
      </tr>)}</tbody></table></div>}<Pager data={registro.data} page={page} setPage={setPage} /></>}
  </section>;
}
