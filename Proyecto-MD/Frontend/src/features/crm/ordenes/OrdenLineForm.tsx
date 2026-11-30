import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import { ErrorNotice, Field, RecordSelect } from "@/components/Workflow";
import type { CatalogoItem, OrdenItem } from "@/types/api.types";

export default function OrdenLineForm({ order, nextLine, onSaved, current }: {
  order: number; nextLine: number; onSaved: () => void; current?: OrdenItem;
}) {
  const [product, setProduct] = useState<CatalogoItem>();
  const [price, setPrice] = useState(current?.precio_unitario_neto ?? "");
  const [tax, setTax] = useState<string>(current?.tarifa_iva ?? "0.00");
  const save = useMutation<unknown, Error, FormData>({
    mutationFn: (form: FormData) => {
      const payload = {
        ...Object.fromEntries(form),
        ancho_m: form.get("ancho_m") || null,
        alto_m: form.get("alto_m") || null,
      };
      return current
        ? api.patch(ENDPOINTS.PRODUCCION.ITEM(current.id), payload)
        : api.post(ENDPOINTS.PRODUCCION.ITEMS, {
          ...payload, orden: order, orden_linea: nextLine, catalogo_item: product?.id,
        });
    },
    onSuccess: onSaved,
  });
  const dimensions = product?.requiere_dimensiones || Boolean(current?.ancho_m || current?.alto_m);

  return <form className="space-y-4 border-t border-gray-200 p-4" onSubmit={(event) => {
    event.preventDefault();
    save.mutate(new FormData(event.currentTarget));
  }}>
    {current
      ? <h3 className="text-sm font-semibold">Editar {current.catalogo_item_nombre}</h3>
      : <RecordSelect<CatalogoItem> endpoint={ENDPOINTS.CRM.CATALOGO} name="catalogo_item" label="Producto o servicio"
        getLabel={(item) => `${item.codigo} · ${item.nombre}`} onSelect={(item) => {
          setProduct(item); setPrice(item?.precio_base_unitario ?? ""); setTax(item?.tarifa_iva ?? "0.00");
        }} />}
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <Field label="Cantidad"><input className="field-control" name="cantidad" type="number" required
        min="0.0001" step="0.0001" defaultValue={current?.cantidad ?? "1"} /></Field>
      <Field label="Precio unitario sin IVA"><input className="field-control" name="precio_unitario_neto" type="number"
        min="0" step="0.0001" required value={price} onChange={(event) => setPrice(event.target.value)} /></Field>
      <Field label="Descuento (%)"><input className="field-control" name="descuento_porcentaje" type="number"
        min="0" max="100" step="0.01" defaultValue={current?.descuento_porcentaje ?? "0"} /></Field>
      <Field label="IVA"><select className="field-control" name="tarifa_iva" value={tax} onChange={(event) => setTax(event.target.value)}>
        <option value="0.00">0 %</option><option value="5.00">5 %</option><option value="15.00">15 %</option>
      </select></Field>
      {dimensions && <>
        <Field label="Ancho (m)"><input className="field-control" name="ancho_m" type="number" min="0.0001" step="0.0001" required defaultValue={current?.ancho_m ?? ""} /></Field>
        <Field label="Alto (m)"><input className="field-control" name="alto_m" type="number" min="0.0001" step="0.0001" required defaultValue={current?.alto_m ?? ""} /></Field>
      </>}
    </div>
    <Field label="Descripción de la línea"><input className="field-control" name="descripcion_personalizada" maxLength={300}
      defaultValue={current?.descripcion_personalizada} /></Field>
    <ErrorNotice error={save.error} />
    <button className="action-primary" disabled={save.isPending}>{current ? "Guardar cambios" : "Agregar línea"}</button>
  </form>;
}
