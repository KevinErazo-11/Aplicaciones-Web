import SortControl, { orderParam, SortHeader } from "@/components/SortControl";
import { useState } from "react";
import { Pencil, Search, UserPlus, UserRoundX } from "lucide-react";
import ConfirmModal from "@/components/ConfirmModal";
import { ErrorNotice, Field, Pager } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import { useDebounce } from "@/hooks/useDebounce";
import type { ClienteList } from "@/types/api.types";
import ClienteModal from "./ClienteModal";
import { useClientes } from "./useClientes";
import { useDeleteCliente } from "./useDeleteCliente";

export default function ClientesPage() {
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const ordering = orderParam(sort, desc);
  const [cityFirst, setCityFirst] = useState("");
  const preferredCity = useDebounce(cityFirst.trim(), 350);
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<ClienteList | null>(null);
  const [deactivating, setDeactivating] = useState<ClienteList | null>(null);
  const canAdd = usePermission("add_cliente");
  const canChange = usePermission("change_cliente");
  const canDelete = usePermission("delete_cliente");
  const { data, isPending, error } = useClientes(useDebounce(search, 350), page, sort === "ciudad" && preferredCity ? `ciudad_preferida,${ordering}` : ordering, sort === "ciudad" ? preferredCity : undefined);
  const deactivate = useDeleteCliente();

  function openClient(client: ClienteList | null) {
    setSelected(client);
    setOpen(true);
  }

  return <section className="min-w-0 space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="page-title">Clientes</h1>
      {canAdd && <button type="button" className="action-primary" onClick={() => openClient(null)}>
        <UserPlus size={17} aria-hidden="true" /> Nuevo cliente
      </button>}
    </header>
    <div className="flex flex-wrap items-end gap-3">
      <div className="list-search">
      <Field label="Buscar clientes">
        <input type="search" className="field-control" value={search} placeholder="Nombre, identificación o ciudad"
          onChange={(event) => { setSearch(event.target.value); setPage(1); }} />
      </Field>
      </div>
      <SortControl options={[["razon_social", "Nombre / razón social"], ["nombre_comercial", "Nombre comercial"], ["ciudad", "Ciudad"], ["tipo_identificacion", "Tipo de identificación"], ["numero_identificacion", "Número de identificación"], ["telefono_principal", "Teléfono"], ["correo_electronico", "Correo electrónico"], ["direccion", "Dirección"], ["creado_en", "Fecha de registro", "date"], ["actualizado", "Última modificación", "date"], ["porcentaje_retencion_fuente", "Retención en la fuente", "number"]]} field={sort} desc={desc}
        extraActive={sort === "ciudad" && !!cityFirst.trim()}
        onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); if (field !== "ciudad") setCityFirst(""); }}>
        <Field label="Ciudad primero (opcional)"><input className="field-control" value={cityFirst} placeholder="Ej.: Ibarra" maxLength={100} onChange={event => { setCityFirst(event.target.value); setPage(1); if (sort !== "ciudad") { setSort("ciudad"); setDesc(false); } }} /></Field>
        <p className="mt-1 text-xs text-stone-600">Prioriza esa ciudad sin ocultar las demás.</p>
      </SortControl>
    </div>
    <ErrorNotice error={error || (!deactivating && deactivate.error)} />
    <div className="list-panel" role="region" aria-label="Listado de clientes" tabIndex={0}>
      <table className="data-table responsive-table min-w-[35rem]">
        <thead><tr>
          <SortHeader column="razon_social" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); if (field !== "ciudad") setCityFirst(""); }}>Cliente</SortHeader><SortHeader column="numero_identificacion" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); if (field !== "ciudad") setCityFirst(""); }}>Identificación</SortHeader><SortHeader column="telefono_principal" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); if (field !== "ciudad") setCityFirst(""); }}>Teléfono</SortHeader><SortHeader column="ciudad" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); if (field !== "ciudad") setCityFirst(""); }}>Ciudad</SortHeader>
          {(canChange || canDelete) && <th scope="col" className="text-right">Acciones</th>}
        </tr></thead>
        <tbody>
          {data?.results.map((client) => <tr key={client.id}>
            <td className="mobile-primary">
              <p className="font-semibold text-ink">{client.razon_social}</p>
              {client.nombre_comercial && client.nombre_comercial !== client.razon_social
                && <p className="mt-0.5 text-xs text-stone-600">{client.nombre_comercial}</p>}
              {(sort === "creado_en" || sort === "actualizado") && client[sort] && <p className="mt-0.5 text-xs text-stone-600">{sort === "creado_en" ? "Registro" : "Actualización"}: {new Date(client[sort]!).toLocaleString("es-EC", { timeZone: "America/Guayaquil", dateStyle: "short", timeStyle: "short" })}</p>}
            </td>
            <td data-label="Identificación" className="tabular-nums text-stone-700">{client.tipo_identificacion} · {client.numero_identificacion}</td>
            <td data-label="Teléfono" className="text-stone-700">{client.telefono_principal || "—"}</td>
            <td data-label="Ciudad" className="text-stone-700">{client.ciudad || "—"}</td>
            {(canChange || canDelete) && <td className="mobile-actions"><div className="table-actions">
              {canChange && <button type="button" className="table-action" aria-label={`Editar ${client.razon_social}`}
                title="Editar cliente" onClick={() => openClient(client)}><Pencil size={16} /></button>}
              {canDelete && <button type="button" className="table-action" aria-label={`Desactivar ${client.razon_social}`}
                title="Desactivar cliente" onClick={() => { deactivate.reset(); setDeactivating(client); }}><UserRoundX size={16} /></button>}
            </div></td>}
          </tr>)}
        </tbody>
      </table>
      {isPending && <p className="list-message" role="status">Cargando clientes…</p>}
      {data?.results.length === 0 && <p className="list-message flex items-center gap-2"><Search size={16} aria-hidden="true" />
        {search ? "No se encontraron clientes para esta búsqueda." : "Todavía no hay clientes registrados."}</p>}
    </div>
    <Pager data={data} page={page} setPage={setPage} />
    <ClienteModal open={open} cliente={selected} onClose={() => { setOpen(false); setSelected(null); }} />
    <ConfirmModal open={!!deactivating} title="Desactivar cliente"
      message={deactivate.error ? "No se pudo desactivar el cliente. Puedes volver a intentarlo."
        : `Se desactivará ${deactivating?.razon_social ?? ""} y se conservarán sus registros vinculados.`}
      loading={deactivate.isPending} onCancel={() => setDeactivating(null)}
      onConfirm={() => {
        if (deactivating) deactivate.mutate(deactivating.id, {
          onSuccess: () => { setPage(1); setDeactivating(null); },
        });
      }} />
  </section>;
}
