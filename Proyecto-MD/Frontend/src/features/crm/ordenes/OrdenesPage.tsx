import SortControl, { orderParam, SortHeader } from "@/components/SortControl";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import StatusBadge from "@/components/StatusBadge";
import { ErrorNotice, Field, Pager, RecordSelect } from "@/components/Workflow";
import { formatDateOnly, formatUsd } from "@/lib-format";
import { usePermission } from "@/hooks/useAuth";
import type { ClienteList, Orden, OrdenList, PaginatedResponse } from "@/types/api.types";

export default function OrdenesPage() {
  const canAdd = usePermission("add_orden");
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const ordering = orderParam(sort, desc);
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);

  const orders = useQuery({
    queryKey: ["ordenes", search, page, ordering],
    queryFn: async ({ signal }) => (await api.get<PaginatedResponse<OrdenList>>(ENDPOINTS.PRODUCCION.ORDENES,
      { signal, params: { search, page, ordering } })).data,
  });
  const create = useMutation({
    mutationFn: async (form: FormData) => (await api.post<Orden>(ENDPOINTS.PRODUCCION.ORDENES, {
      ...Object.fromEntries(form), cliente: Number(form.get("cliente")), fecha_compromiso: form.get("fecha_compromiso") || null,
    })).data,
    onSuccess: (order) => {
      void queryClient.invalidateQueries({ queryKey: ["ordenes"] });
      void queryClient.invalidateQueries({ queryKey: ["kanban"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      navigate(`/ordenes/${order.id}`);
    },
  });

  return <section className="space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="page-title">Órdenes de trabajo</h1>
      {canAdd && <button className="action-primary" onClick={() => {
        create.reset();
        setCreating(!creating);
      }}>{creating ? "Cerrar formulario" : "Nueva orden"}</button>}
    </header>
    {creating && canAdd && <form className="workflow-panel max-w-2xl space-y-4" onSubmit={(event) => {
      event.preventDefault();
      create.mutate(new FormData(event.currentTarget));
    }}>
      <RecordSelect<ClienteList> endpoint={ENDPOINTS.CRM.CLIENTES} name="cliente" label="Cliente"
        getLabel={(cliente) => `${cliente.razon_social} · ${cliente.numero_identificacion}`} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Prioridad"><select className="field-control" name="prioridad">
          <option value="NORMAL">Normal</option><option value="URGENTE">Urgente</option><option value="CRITICA">Crítica</option>
        </select></Field>
        <Field label="Fecha de entrega"><input className="field-control" type="date" name="fecha_compromiso" /></Field>
      </div>
      <Field label="Descripción"><textarea className="field-control" name="descripcion_general" rows={3} /></Field>
      <ErrorNotice error={create.error} />
      <button className="action-primary" disabled={create.isPending}>Crear orden</button>
    </form>}
    <div className="flex flex-wrap items-end gap-3">
      <div className="w-full sm:max-w-md">
      <Field label="Buscar por orden o cliente"><input type="search" className="field-control" value={search}
        onChange={(event) => { setSearch(event.target.value); setPage(1); }} /></Field>
      </div>
      <SortControl options={[["numero_orden", "Número de orden"], ["cliente__razon_social", "Cliente"], ["cliente__ciudad", "Ciudad del cliente"], ["estado", "Estado"], ["rango_prioridad", "Prioridad", "number"], ["fecha_compromiso", "Fecha de entrega", "date"], ["creado_en", "Fecha de registro", "date"], ["actualizado", "Última modificación", "date"], ["total_orden", "Total", "number"], ["subtotal_neto", "Subtotal", "number"], ["total_iva", "IVA", "number"], ["asignado_a__username", "Responsable"], ["creado_por__username", "Creado por"]]} field={sort} desc={desc}
        onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }} />
    </div>
    <ErrorNotice error={orders.error} />
    <div className="list-panel" role="region" aria-label="Listado de órdenes" tabIndex={0}>
      <table className="data-table responsive-table min-w-[35rem]">
        <thead className="text-gray-600"><tr>
          <SortHeader className="p-2" column="numero_orden" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Orden</SortHeader><SortHeader className="p-2" column="cliente__razon_social" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Cliente</SortHeader><SortHeader className="p-2" column="estado" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Estado</SortHeader>
          <SortHeader className="p-2" column="fecha_compromiso" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Entrega</SortHeader><SortHeader className="p-2 text-right" column="total_orden" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Total</SortHeader>
        </tr></thead>
        <tbody className="divide-y divide-gray-100">
          {orders.data?.results.map((order) => <tr key={order.id}>
            <td className="mobile-primary"><Link to={`/ordenes/${order.id}`} className="font-semibold text-brand-700 hover:underline">{order.numero_orden}</Link>
              {sort === "creado_en" && <p className="mt-0.5 text-xs text-stone-600">Registro: {new Date(order.creado_en).toLocaleString("es-EC", { timeZone: "America/Guayaquil", dateStyle: "short", timeStyle: "short" })}</p>}
              {sort === "rango_prioridad" && <p className="mt-0.5 text-xs text-stone-600">{({ NORMAL: "Normal", URGENTE: "Urgente", CRITICA: "Crítica" })[order.prioridad]}</p>}
            </td>
            <td data-label="Cliente">{order.cliente_nombre}</td>
            <td data-label="Estado"><StatusBadge estado={order.estado} label={order.estado_display} /></td>
            <td data-label="Entrega">{order.fecha_compromiso ? formatDateOnly(order.fecha_compromiso) : "Sin fecha"}</td>
            <td data-label="Total" className="text-right font-semibold tabular-nums">{formatUsd(order.total_orden)}</td>
          </tr>)}
        </tbody>
      </table>
      {orders.isPending && <p className="p-3 text-sm">Cargando órdenes…</p>}
      {orders.data?.results.length === 0 && <p className="p-3 text-sm text-gray-600">No hay órdenes para esta búsqueda.</p>}
    </div>
    <Pager data={orders.data} page={page} setPage={setPage} />
  </section>;
}
