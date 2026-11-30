import SortControl, { orderParam, SortHeader } from "@/components/SortControl";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import { ErrorNotice, Field, Pager, RecordSelect } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import type { CategoriaFinanciera, ClienteList, OrdenList, PaginatedResponse, TipoMovimiento, Transaccion } from "@/types/api.types";

import FacturasXml from "./FacturasXml";

const paymentMethods = { EFEC: "Efectivo", TRANSF: "Transferencia", T_DEB: "Tarjeta de débito", T_CRED: "Tarjeta de crédito", CHQ: "Cheque", OTRO: "Otro" };
const moneyFields = [
  ["monto_neto", "Monto neto", ""],
  ["base_iva", "Base gravada", "0"],
  ["tarifa_iva_aplicada", "Tarifa IVA (%)", "0"],
  ["retencion_fuente", "Retención en la fuente", "0"],
  ["retencion_iva", "Retención de IVA", "0"],
];

export default function TransaccionesPage() {
  const [vista, setVista] = useState<"caja" | "fiscal">("caja");
  const canAdd = usePermission("add_transaccion");
  const canReverse = usePermission("change_transaccion");
  const canAddCategory = usePermission("add_categoriafinanciera");
  const canSeeOrders = usePermission("view_orden");
  const canSeeClients = usePermission("view_cliente");
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const ordering = orderParam(sort, desc);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [formMode, setFormMode] = useState<"new" | "category">();
  const [type, setType] = useState<TipoMovimiento>("ING");
  const [expanded, setExpanded] = useState<number>();
  const { TRANSACCIONES, TRANSACCION, CATEGORIAS } = ENDPOINTS.FINANZAS;

  const list = useQuery({
    queryKey: ["transacciones", page, search, filter, ordering],
    queryFn: async ({ signal }) => (await api.get<PaginatedResponse<Transaccion>>(TRANSACCIONES,
      { signal, params: { page, search, tipo: filter || undefined, ordering } })).data,
  });

  function refresh() {
    for (const key of ["transacciones", "dashboard", "reportes", "record-select"]) {
      void queryClient.invalidateQueries({ queryKey: [key] });
    }
  }

  const save = useMutation<unknown, Error, FormData>({
    mutationFn: (form: FormData) => formMode === "category"
      ? api.post(CATEGORIAS, Object.fromEntries(form))
      : api.post(TRANSACCIONES, {
        ...Object.fromEntries(form), orden: form.get("orden") || null, cliente: form.get("cliente") || null,
      }),
    onSuccess: () => { setFormMode(undefined); setPage(1); refresh(); },
  });
  const reverse = useMutation({
    mutationFn: (id: number) => api.delete(TRANSACCION(id)),
    onSuccess: refresh,
  });
  function open(next?: typeof formMode) {
    save.reset(); setFormMode(next); setType("ING");
  }

  return <section className="space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="page-title">Finanzas</h1>
      <div className="flex flex-wrap gap-2">
        {vista === "caja" && canAddCategory && <button className="action-secondary" onClick={() => open("category")}>Nueva categoría</button>}
        {vista === "caja" && canAdd && <button className="action-primary" onClick={() => open("new")}>Nueva transacción</button>}
      </div>
    </header>
    <div className="view-switch" aria-label="Vistas de finanzas">
      <button aria-pressed={vista === "caja"} onClick={() => setVista("caja")}>Movimientos de caja</button>
      <button aria-pressed={vista === "fiscal"} onClick={() => setVista("fiscal")}>Facturas XML</button>
    </div>
    {vista === "fiscal" ? <FacturasXml /> : <>
    {formMode && <form key={formMode} className="workflow-panel space-y-4" onSubmit={(event) => {
      event.preventDefault(); save.mutate(new FormData(event.currentTarget));
    }}>
      <h2 className="font-semibold">{formMode === "category" ? "Nueva categoría" : "Nueva transacción"}</h2>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Tipo"><select className="field-control" name="tipo" value={type}
          onChange={(event) => setType(event.target.value === "ING" ? "ING" : "EGR")}>
          <option value="ING">Ingreso</option><option value="EGR">Egreso</option>
        </select></Field>
        {formMode === "category" ? <>
          <Field label="Código"><input className="field-control" name="codigo" required maxLength={20} /></Field>
          <Field label="Nombre"><input className="field-control" name="nombre" required maxLength={100} /></Field>
        </> : <>
          <Field label="Referencia"><input className="field-control" name="referencia" required maxLength={50} /></Field>
          <Field label="Fecha de emisión"><input className="field-control" name="fecha_emision" type="date" required
            defaultValue={new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Guayaquil" }).format(new Date())} /></Field>
          <RecordSelect<CategoriaFinanciera> key={type} endpoint={CATEGORIAS} name="categoria" label="Categoría"
            getLabel={(category) => `${category.codigo} · ${category.nombre}`} params={{ tipo: type, activa: "true" }} />
          <Field label="Método de pago"><select className="field-control" name="metodo_pago">
            {Object.entries(paymentMethods).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></Field>
        </>}
      </div>
      <Field label="Descripción"><textarea className="field-control" name="descripcion" rows={2} required={formMode === "new"} /></Field>
      {formMode === "new" && <>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{moneyFields.map(([name, label, value]) =>
          <Field key={name} label={label}><input className="field-control" name={name} type="number"
            min={name === "monto_neto" ? "0.01" : "0"} max={name === "tarifa_iva_aplicada" ? "100" : undefined}
            step="0.01" required defaultValue={value} /></Field>)}</div>
        {(canSeeOrders || canSeeClients) && <details>
          <summary className="cursor-pointer text-sm font-medium text-brand-700">Vincular con una orden o un cliente</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {canSeeOrders && <RecordSelect<OrdenList> endpoint={ENDPOINTS.PRODUCCION.ORDENES} name="orden" label="Orden"
              getLabel={(order) => `${order.numero_orden} · ${order.cliente_nombre}`} optional />}
            {canSeeClients && <RecordSelect<ClienteList> endpoint={ENDPOINTS.CRM.CLIENTES} name="cliente" label="Cliente"
              getLabel={(client) => client.razon_social} optional />}
          </div>
        </details>}
      </>}
      <ErrorNotice error={save.error} />
      <div className="flex gap-2">
        <button className="action-primary" disabled={save.isPending}>Guardar</button>
        <button className="action-secondary" type="button" onClick={() => open()}>Cerrar</button>
      </div>
    </form>}
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <Field label="Buscar por referencia o cliente"><input className="field-control" type="search" value={search}
        onChange={(event) => { setSearch(event.target.value); setPage(1); }} /></Field>
      <Field label="Tipo de movimiento"><select className="field-control" value={filter}
        onChange={(event) => { setFilter(event.target.value); setPage(1); }}>
        <option value="">Todos</option><option value="ING">Ingreso</option><option value="EGR">Egreso</option>
      </select></Field>
      <SortControl options={[["referencia", "Referencia"], ["tipo", "Tipo"], ["categoria__nombre", "Categoría"], ["monto_flujo_caja", "Flujo de caja", "number"], ["fecha_emision", "Fecha de emisión", "date"], ["fecha_registro", "Fecha de registro", "date"], ["metodo_pago", "Método de pago"], ["cliente__razon_social", "Cliente"], ["orden__numero_orden", "Orden"], ["monto_neto", "Monto neto", "number"], ["monto_iva", "IVA", "number"], ["base_iva", "Base gravada", "number"], ["tarifa_iva_aplicada", "Tarifa IVA", "number"], ["retencion_fuente", "Retención fuente", "number"], ["retencion_iva", "Retención IVA", "number"], ["anulada", "Anulada", "number"], ["registrado_por__username", "Registrado por"], ["descripcion", "Descripción"]]} field={sort} desc={desc}
        onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }} />
    </div>
    <ErrorNotice error={list.error || reverse.error} />
    <div className="list-panel" role="region" aria-label="Listado de transacciones" tabIndex={0}>
      <table className="data-table responsive-table min-w-[36rem] text-left text-sm">
        <thead className="text-gray-600"><tr>
          <SortHeader className="p-2" column="referencia" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Referencia</SortHeader><SortHeader className="p-2" column="tipo" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Tipo</SortHeader><SortHeader className="p-2" column="categoria__nombre" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Categoría</SortHeader>
          <SortHeader className="p-2 text-right" column="monto_flujo_caja" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Flujo de caja</SortHeader><SortHeader className="p-2" column="fecha_emision" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Fecha</SortHeader><th className="p-2">Acciones</th>
        </tr></thead>
        {list.data?.results.map((tx) => <tbody key={tx.id} className="border-t">
          <tr>
            <td className="mobile-primary"><button className="font-semibold text-brand-700 hover:underline"
              aria-expanded={expanded === tx.id} onClick={() => setExpanded(expanded === tx.id ? undefined : tx.id)}>
              {tx.referencia}</button>
              {tx.anulada && <span className="block text-xs text-red-700">Anulada</span>}
              {!!tx.transaccion_origen && <span className="block text-xs text-gray-600">Contra-asiento</span>}
            </td>
            <td data-label="Tipo" className="p-2">{tx.tipo_display}</td><td data-label="Categoría" className="p-2">{tx.categoria_nombre}</td>
            <td data-label="Flujo de caja" className="p-2 text-right font-semibold tabular-nums">${Number(tx.monto_flujo_caja).toFixed(2)}</td>
            <td data-label="Fecha" className="p-2">{tx.fecha_emision}</td>
            <td className="mobile-actions p-2">{canReverse && !tx.anulada && !tx.transaccion_origen &&
              <button className="text-red-700 hover:underline" disabled={reverse.isPending} onClick={() => {
                if (window.confirm(`¿Anular ${tx.referencia} mediante un contra-asiento?`)) reverse.mutate(tx.id);
              }}>Anular</button>}
            </td>
          </tr>
          {expanded === tx.id && <tr><td colSpan={6} className="space-y-1 bg-gray-50 p-3 text-sm">
            <p>{tx.descripcion}</p>
            <p>Neto ${tx.monto_neto} · IVA ${tx.monto_iva} · Ret. fuente ${tx.retencion_fuente} · Ret. IVA ${tx.retencion_iva}</p>
            <p>{[tx.metodo_pago_display, tx.orden_numero, tx.cliente_nombre].filter(Boolean).join(" · ")}</p>
          </td></tr>}
        </tbody>)}
      </table>
      {list.isPending && <p className="p-3 text-sm">Cargando transacciones…</p>}
      {list.data?.results.length === 0 && <p className="p-3 text-sm text-gray-600">No hay transacciones para esta búsqueda.</p>}
    </div>
    <Pager data={list.data} page={page} setPage={setPage} />
    </>}
  </section>;
}
