import SortControl, { orderParam, SortHeader } from "@/components/SortControl";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { formatQuantity, formatUnitCost, formatUsd } from "@/lib-format";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import { ErrorNotice, Field, Pager, RecordSelect } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import type { MateriaPrima, OrdenList, PaginatedResponse } from "@/types/api.types";

type StockChange = { id: number; cantidad: string; saldo_nuevo: string; motivo: string; registrado_en: string };
type Consumption = {
  id: number; materia_prima_nombre: string; orden_numero: string; cantidad: string; costo_total: string; registrado_en: string;
};
const units = { UND: "Unidad", MIL: "Millar", M2: "Metro cuadrado", ML: "Metro lineal", HR: "Hora", MES: "Mes", GLOB: "Global" };

function unitLabel(unidad: keyof typeof units) {
  return { UND: "ud.", MIL: "millar", M2: "m²", ML: "m", HR: "h", MES: "mes", GLOB: "lote" }[unidad];
}

export default function InventarioPage() {
  const canAdd = usePermission("add_materiaprima");
  const canEdit = usePermission("change_materiaprima");
  const canSeeUsage = usePermission("view_consumomateriaprima");
  const canAddUsage = usePermission("add_consumomateriaprima");
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"stock" | "usage">("stock");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const ordering = orderParam(sort, desc);
  const [usageSort, setUsageSort] = useState("");
  const [usageDesc, setUsageDesc] = useState(false);
  const usageOrdering = orderParam(usageSort, usageDesc);
  const [historySort, setHistorySort] = useState("");
  const [historyDesc, setHistoryDesc] = useState(false);
  const historyOrdering = orderParam(historySort, historyDesc);
  const [mode, setMode] = useState<"new" | "edit" | "adjust" | "use" | "history">();
  const [selected, setSelected] = useState<MateriaPrima>();
  const { MATERIAS_PRIMAS, MATERIA_PRIMA, CONSUMOS } = ENDPOINTS.INVENTARIO;
  const adjustmentsPath = selected ? `${MATERIA_PRIMA(selected.id)}ajustes/` : "";
  const list = useQuery({
    queryKey: ["inventario", search, page, ordering],
    queryFn: async ({ signal }) => (await api.get<PaginatedResponse<MateriaPrima>>(MATERIAS_PRIMAS,
      { signal, params: { search, page, todos: true, ordering } })).data,
    enabled: tab === "stock",
  });
  const usage = useQuery({
    queryKey: ["consumos", page, usageOrdering],
    queryFn: async ({ signal }) => (await api.get<PaginatedResponse<Consumption>>(CONSUMOS, { signal, params: { page, ordering: usageOrdering } })).data,
    enabled: tab === "usage" && canSeeUsage,
  });
  const [historyPage, setHistoryPage] = useState(1);
  const adjustments = useQuery({
    queryKey: ["ajustes", selected?.id, historyPage, historyOrdering],
    queryFn: async ({ signal }) => (await api.get<PaginatedResponse<StockChange>>(adjustmentsPath,
      { signal, params: { page: historyPage, todos: true, ordering: historyOrdering } })).data,
    enabled: mode === "history" && !!selected,
  });
  const save = useMutation<unknown, Error, FormData>({
    mutationFn: (form: FormData) => {
      const payload = Object.fromEntries(form);
      if (mode === "new") return api.post(MATERIAS_PRIMAS, payload);
      if (mode === "use") return api.post(CONSUMOS, payload);
      const path = MATERIA_PRIMA(selected!.id);
      return mode === "edit"
        ? api.patch(path, { ...payload, activo: form.has("activo") })
        : api.post(`${path}ajustar-stock/`, payload);
    },
    onSuccess: () => {
      setMode(undefined);
      for (const key of ["inventario", "consumos", "ajustes", "record-select"]) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
    },
  });
  function open(next: typeof mode, item?: MateriaPrima) {
    setMode(next); setSelected(item); setHistoryPage(1); save.reset();
  }

  return <section className="space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="page-title">Inventario</h1>
      <div className="flex flex-wrap gap-2">
        {canAdd && tab === "stock" && <button className="action-primary" onClick={() => open("new")}>Nuevo insumo</button>}
        {canAddUsage && <button className="action-primary" onClick={() => open("use")}>Registrar consumo</button>}
      </div>
    </header>
    <div className="flex gap-2" aria-label="Vistas de inventario">
      <button className={tab === "stock" ? "action-primary" : "action-secondary"}
        onClick={() => { setTab("stock"); setPage(1); open(undefined); }}>Existencias</button>
      {canSeeUsage && <button className={tab === "usage" ? "action-primary" : "action-secondary"}
        onClick={() => { setTab("usage"); setPage(1); open(undefined); }}>Consumos</button>}
    </div>
    {mode && mode !== "history" && <form key={`${mode}-${selected?.id ?? ""}`} className="workflow-panel max-w-3xl space-y-4" onSubmit={(event) => {
      event.preventDefault();
      save.mutate(new FormData(event.currentTarget));
    }}>
      <h2 className="font-semibold">{mode === "new" ? "Nuevo insumo" : mode === "use" ? "Registrar consumo" : selected?.nombre}</h2>
      {(mode === "new" || mode === "edit") && <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Código"><input className="field-control" name="codigo" required maxLength={30} defaultValue={selected?.codigo} /></Field>
        <Field label="Nombre"><input className="field-control" name="nombre" required maxLength={150} defaultValue={selected?.nombre} /></Field>
        <Field label="Unidad"><select className="field-control" name="unidad_medida" defaultValue={selected?.unidad_medida ?? "UND"}>
          {Object.entries(units).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></Field>
        <Field label="Proveedor"><input className="field-control" name="proveedor" maxLength={150} defaultValue={selected?.proveedor} /></Field>
        <Field label="Stock mínimo"><input className="field-control" name="stock_minimo" type="number" min="0" step="0.0001" defaultValue={Number(selected?.stock_minimo ?? 0)} required /></Field>
        <Field label="Costo unitario (USD)"><input className="field-control" name="costo_unitario" type="number" min="0" step="0.0001" defaultValue={selected ? Number(selected.costo_unitario) : undefined} required /></Field>
        {mode === "new" ? <Field label="Stock inicial"><input className="field-control" name="stock_actual" type="number" min="0" step="0.0001" defaultValue="0" required /></Field>
          : <label className="self-end py-2 text-sm"><input name="activo" type="checkbox" defaultChecked={selected?.activo} /> Activo</label>}
      </div>}
      {mode === "adjust" && <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Cantidad del ajuste (+ o −)"><input className="field-control" name="cantidad" type="number" step="0.0001" required /></Field>
        <Field label="Motivo"><input className="field-control" name="motivo" maxLength={240} required /></Field>
      </div>}
      {mode === "use" && <div className="grid gap-3 sm:grid-cols-2">
        <RecordSelect<OrdenList> endpoint={ENDPOINTS.PRODUCCION.ORDENES} params={{ estado: "EN_PRODUCCION" }}
          label="Orden en producción" name="orden" getLabel={(order) => `${order.numero_orden} · ${order.cliente_nombre}`} />
        <RecordSelect<MateriaPrima> endpoint={MATERIAS_PRIMAS} label="Insumo" name="materia_prima"
          getLabel={(item) => `${item.nombre} · ${formatQuantity(item.stock_actual)} ${unitLabel(item.unidad_medida)}`} />
        <Field label="Cantidad"><input className="field-control" name="cantidad" type="number" min="0.0001" step="0.0001" required /></Field>
      </div>}
      <ErrorNotice error={save.error} />
      <div className="flex gap-2">
        <button className="action-primary" disabled={save.isPending}>Guardar</button>
        <button className="action-secondary" type="button" onClick={() => open(undefined)}>Cerrar</button>
      </div>
    </form>}
    {mode === "history" && <div className="workflow-panel space-y-3">
      <div className="flex items-center justify-between"><h2 className="font-semibold">Ajustes · {selected?.nombre}</h2>
        <button className="action-secondary" onClick={() => open(undefined)}>Cerrar</button></div>
      <SortControl options={[["motivo", "Motivo"], ["cantidad", "Cantidad", "number"], ["saldo_nuevo", "Saldo nuevo", "number"], ["saldo_anterior", "Saldo anterior", "number"], ["registrado_en", "Fecha de registro", "date"], ["registrado_por__username", "Registrado por"]]} field={historySort} desc={historyDesc}
        onChange={(field, descending) => { setHistorySort(field); setHistoryDesc(descending); setHistoryPage(1); }} />
      <ErrorNotice error={adjustments.error} />
      {adjustments.isPending && <p className="text-sm">Cargando ajustes…</p>}
      {adjustments.data?.results.length === 0 && <p className="text-sm text-gray-600">No se han registrado ajustes.</p>}
      <ul className="divide-y text-sm">{adjustments.data?.results.map((item) => <li className="py-2" key={item.id}>
        {item.motivo} · {formatQuantity(item.cantidad)} · Saldo {formatQuantity(item.saldo_nuevo)} · {item.registrado_en}
      </li>)}</ul>
      <Pager data={adjustments.data} page={historyPage} setPage={setHistoryPage} />
    </div>}
    {tab === "stock" ? <>
      <div className="flex flex-wrap items-end gap-3"><div className="w-full sm:max-w-md"><Field label="Buscar insumos">
        <input className="field-control" type="search" value={search}
          onChange={(event) => { setSearch(event.target.value); setPage(1); }} />
      </Field></div>
      <SortControl options={[["nombre", "Insumo"], ["codigo", "Código"], ["unidad_medida", "Unidad"], ["stock_actual", "Existencia", "number"], ["stock_minimo", "Stock mínimo", "number"], ["costo_unitario", "Costo unitario", "number"], ["proveedor", "Proveedor"], ["activo", "Estado", "number"]]} field={sort} desc={desc}
        onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }} />
      </div>
      <ErrorNotice error={list.error} />
      <div className="list-panel" role="region" aria-label="Listado de inventario" tabIndex={0}>
        <table className="data-table responsive-table min-w-[36rem] text-left text-sm">
          <thead><tr><SortHeader className="p-2" column="nombre" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Insumo</SortHeader><SortHeader className="p-2" column="stock_actual" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Existencia</SortHeader><SortHeader className="p-2" column="stock_minimo" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Mínimo</SortHeader><SortHeader className="p-2" column="costo_unitario" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Costo unitario (USD)</SortHeader><th className="p-2">Acciones</th></tr></thead>
          <tbody className="divide-y">{list.data?.results.map((item) => <tr key={item.id}>
            <td className="mobile-primary font-semibold">{item.nombre}<span className="block text-xs text-gray-500">{item.codigo}{!item.activo && " · Inactivo"}</span></td>
            <td data-label="Existencia" className={`p-2 ${item.activo && item.alerta_stock ? "font-semibold text-amber-800" : ""}`}>
              {formatQuantity(item.stock_actual)} {unitLabel(item.unidad_medida)}
              {item.activo && item.alerta_stock && <span className="block text-xs">Stock bajo</span>}
            </td>
            <td data-label="Mínimo" className="p-2">{formatQuantity(item.stock_minimo)}</td><td data-label="Costo" className="p-2">{formatUnitCost(item.costo_unitario)}</td>
            <td className="mobile-actions space-x-2 p-2">
              {canEdit && <button className="text-brand-700 hover:underline" onClick={() => open("edit", item)}>Editar</button>}
              {canEdit && item.activo && <button className="text-brand-700 hover:underline" onClick={() => open("adjust", item)}>Ajustar</button>}
              <button className="text-brand-700 hover:underline" onClick={() => open("history", item)}>Historial</button>
            </td>
          </tr>)}</tbody>
        </table>
        {list.isPending && <p className="p-2 text-sm">Cargando existencias…</p>}
        {list.data?.results.length === 0 && <p className="p-2 text-sm text-gray-600">No hay insumos para esta búsqueda.</p>}
      </div>
      <Pager data={list.data} page={page} setPage={setPage} />
    </> : <>
      <SortControl options={[["orden__numero_orden", "Orden"], ["materia_prima__nombre", "Insumo"], ["cantidad", "Cantidad", "number"], ["costo_total", "Costo total", "number"], ["costo_unitario_momento", "Costo unitario", "number"], ["registrado_en", "Fecha de registro", "date"], ["registrado_por__username", "Registrado por"]]} field={usageSort} desc={usageDesc}
        onChange={(field, descending) => { setUsageSort(field); setUsageDesc(descending); setPage(1); }} />
      <ErrorNotice error={usage.error} />
      <div className="list-panel" role="region" aria-label="Listado de inventario" tabIndex={0}>
        <table className="data-table responsive-table min-w-[34rem] text-left text-sm">
          <thead><tr><SortHeader className="p-2" column="orden__numero_orden" field={usageSort} desc={usageDesc} onChange={(field, descending) => { setUsageSort(field); setUsageDesc(descending); setPage(1); }}>Orden</SortHeader><SortHeader className="p-2" column="materia_prima__nombre" field={usageSort} desc={usageDesc} onChange={(field, descending) => { setUsageSort(field); setUsageDesc(descending); setPage(1); }}>Insumo</SortHeader><SortHeader className="p-2" column="cantidad" field={usageSort} desc={usageDesc} onChange={(field, descending) => { setUsageSort(field); setUsageDesc(descending); setPage(1); }}>Cantidad</SortHeader><SortHeader className="p-2" column="costo_total" field={usageSort} desc={usageDesc} onChange={(field, descending) => { setUsageSort(field); setUsageDesc(descending); setPage(1); }}>Costo</SortHeader><SortHeader className="p-2" column="registrado_en" field={usageSort} desc={usageDesc} onChange={(field, descending) => { setUsageSort(field); setUsageDesc(descending); setPage(1); }}>Fecha</SortHeader></tr></thead>
          <tbody className="divide-y">{usage.data?.results.map((item) => <tr key={item.id}>
            <td data-label="Orden" className="p-2">{item.orden_numero}</td><td data-label="Insumo" className="p-2">{item.materia_prima_nombre}</td>
            <td data-label="Cantidad" className="p-2">{formatQuantity(item.cantidad)}</td><td data-label="Costo" className="p-2">{formatUsd(item.costo_total)}</td><td data-label="Fecha" className="p-2">{item.registrado_en}</td>
          </tr>)}</tbody>
        </table>
        {usage.isPending && <p className="p-2 text-sm">Cargando consumos…</p>}
        {usage.data?.results.length === 0 && <p className="p-2 text-sm text-gray-600">No hay consumos registrados.</p>}
      </div>
      <Pager data={usage.data} page={page} setPage={setPage} />
    </>}
  </section>;
}
