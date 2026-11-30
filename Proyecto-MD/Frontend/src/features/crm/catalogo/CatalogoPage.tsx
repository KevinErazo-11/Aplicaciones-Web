import SortControl, { orderParam, SortHeader } from "@/components/SortControl";
import { useState } from "react";
import { Archive, Pencil, Plus, Search } from "lucide-react";
import ConfirmModal from "@/components/ConfirmModal";
import { ErrorNotice, Field, Pager } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import { useDebounce } from "@/hooks/useDebounce";
import { formatUsd } from "@/lib-format";
import type { CatalogoItem } from "@/types/api.types";
import CatalogoModal from "./CatalogoModal";
import { useCatalogo } from "./useCatalogo";
import { useDeleteCatalogo } from "./useDeleteCatalogo";

export default function CatalogoPage() {
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const ordering = orderParam(sort, desc);
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<CatalogoItem | null>(null);
  const [deactivating, setDeactivating] = useState<CatalogoItem | null>(null);
  const canAdd = usePermission("add_catalogoitem");
  const canChange = usePermission("change_catalogoitem");
  const canDelete = usePermission("delete_catalogoitem");
  const { data, isPending, error } = useCatalogo(useDebounce(search, 350), page, ordering);
  const deactivate = useDeleteCatalogo();

  function openItem(item: CatalogoItem | null) {
    setSelected(item);
    setOpen(true);
  }

  return <section className="min-w-0 space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="page-title">Catálogo</h1>
      {canAdd && <button type="button" className="action-primary" onClick={() => openItem(null)}>
        <Plus size={17} aria-hidden="true" /> Nuevo ítem
      </button>}
    </header>
    <div className="flex flex-wrap items-end gap-3">
      <div className="list-search">
      <Field label="Buscar en catálogo">
        <input type="search" className="field-control" value={search} placeholder="Código o nombre"
          onChange={(event) => { setSearch(event.target.value); setPage(1); }} />
      </Field>
      </div>
      <SortControl options={[["nombre", "Nombre"], ["codigo", "Código"], ["naturaleza", "Tipo"], ["unidad_medida", "Unidad"], ["precio_base_unitario", "Precio sin IVA", "number"], ["iva_numerico", "IVA", "number"], ["descripcion", "Descripción"], ["creado_en", "Fecha de registro", "date"], ["actualizado", "Última modificación", "date"]]} field={sort} desc={desc}
        onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }} />
    </div>
    <ErrorNotice error={error || (!deactivating && deactivate.error)} />
    <div className="list-panel" role="region" aria-label="Listado del catálogo" tabIndex={0}>
      <table className="data-table responsive-table min-w-[36rem]">
        <thead><tr>
          <SortHeader column="nombre" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Producto o servicio</SortHeader><SortHeader column="naturaleza" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Tipo</SortHeader><SortHeader column="unidad_medida" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Unidad</SortHeader>
          <SortHeader className="text-right" column="precio_base_unitario" field={sort} desc={desc} onChange={(field, descending) => { setSort(field); setDesc(descending); setPage(1); }}>Precio sin IVA</SortHeader>
          {(canChange || canDelete) && <th scope="col" className="text-right">Acciones</th>}
        </tr></thead>
        <tbody>
          {data?.results.map((item) => <tr key={item.id}>
            <td className="mobile-primary"><p className="font-semibold text-ink">{item.nombre}</p>
              <p className="mt-0.5 text-xs text-stone-600">{item.codigo}</p>
              {(sort === "creado_en" || sort === "actualizado") && item[sort] && <p className="mt-0.5 text-xs text-stone-600">{sort === "creado_en" ? "Registro" : "Actualización"}: {new Date(item[sort]!).toLocaleString("es-EC", { timeZone: "America/Guayaquil", dateStyle: "short", timeStyle: "short" })}</p>}
              {sort === "iva_numerico" && <p className="mt-0.5 text-xs text-stone-600">IVA: {Number(item.tarifa_iva)}%</p>}
            </td>
            <td data-label="Tipo">
              <span className={`inline-flex rounded px-2 py-1 text-xs font-semibold ${item.naturaleza === "SVC_DIG"
                ? "bg-[#e9effa] text-[#294d86]" : "bg-stone-100 text-stone-700"}`}>
                {item.naturaleza_display}
              </span>
            </td>
            <td data-label="Unidad" className="text-stone-700">{item.unidad_medida_display}</td>
            <td data-label="Precio sin IVA" className="whitespace-nowrap text-right font-semibold tabular-nums">{formatUsd(item.precio_base_unitario)}</td>
            {(canChange || canDelete) && <td className="mobile-actions"><div className="table-actions">
              {canChange && <button type="button" className="table-action" aria-label={`Editar ${item.nombre}`}
                title="Editar ítem" onClick={() => openItem(item)}><Pencil size={16} /></button>}
              {canDelete && <button type="button" className="table-action" aria-label={`Desactivar ${item.nombre}`}
                title="Desactivar ítem" onClick={() => { deactivate.reset(); setDeactivating(item); }}><Archive size={16} /></button>}
            </div></td>}
          </tr>)}
        </tbody>
      </table>
      {isPending && <p className="list-message" role="status">Cargando catálogo…</p>}
      {data?.results.length === 0 && <p className="list-message flex items-center gap-2"><Search size={16} aria-hidden="true" />
        {search ? "No se encontraron ítems para esta búsqueda." : "Todavía no hay productos o servicios."}</p>}
    </div>
    <Pager data={data} page={page} setPage={setPage} />
    <CatalogoModal open={open} item={selected} onClose={() => { setOpen(false); setSelected(null); }} />
    <ConfirmModal open={!!deactivating} title="Desactivar ítem"
      message={deactivate.error ? "No se pudo desactivar el ítem. Puedes volver a intentarlo."
        : `Se desactivará ${deactivating?.nombre ?? ""} para las próximas cotizaciones.`}
      loading={deactivate.isPending} onCancel={() => setDeactivating(null)}
      onConfirm={() => {
        if (deactivating) deactivate.mutate(deactivating.id, {
          onSuccess: () => { setPage(1); setDeactivating(null); },
        });
      }} />
  </section>;
}
