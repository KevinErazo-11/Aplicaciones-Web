import { Link, useParams } from "react-router-dom";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import { ErrorNotice, Field } from "@/components/Workflow";
import { usePermission } from "@/hooks/useAuth";
import type { OrdenItem } from "@/types/api.types";
import OrdenLineForm from "./OrdenLineForm";
import ProformasOrden from "./ProformasOrden";
import { Calendar, DollarSign, User } from "lucide-react";

import { useOrden } from "./useOrdenes";
import StatusBadge from "@/components/StatusBadge";
import OrderTransitionDialog, { type TransitionSelection } from "./OrderTransitionDialog";
import { cancelOrderAction, nextOrderAction, previousOrderAction } from "./orderTransitions";
import { ArrowRight } from "lucide-react";

export default function OrdenDetailPage() {
  const { id } = useParams();

  const ordenId = id ? Number(id) : undefined;
  const canAdd = usePermission("add_ordenitem");
  const canEdit = usePermission("change_ordenitem");
  const canDelete = usePermission("delete_ordenitem");
  const canEditOrder = usePermission("change_orden");
  const canTransition = usePermission("transicionar_orden");
  const queryClient = useQueryClient();
  const [newLine, setNewLine] = useState(false);
  const [currentLine, setCurrentLine] = useState<OrdenItem>();
  const [editing, setEditing] = useState(false);
  const [selection, setSelection] = useState<TransitionSelection>();
  const [notice, setNotice] = useState("");

  function refresh() {
    for (const key of ["orden", "ordenes", "kanban", "dashboard"]) {
      void queryClient.invalidateQueries({ queryKey: [key] });
    }
  }

  const edit = useMutation({
    mutationFn: (form: FormData) => api.patch(ENDPOINTS.PRODUCCION.ORDEN(ordenId!), {
      ...Object.fromEntries(form), fecha_compromiso: form.get("fecha_compromiso") || null,
    }),
    onSuccess: () => { setEditing(false); refresh(); },
  });
  const remove = useMutation({
    mutationFn: (line: number) => api.delete(ENDPOINTS.PRODUCCION.ITEM(line)),
    onSuccess: refresh,
  });

  const {
    data: orden,
    isLoading,
    error,
  } = useOrden(ordenId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand-600" />
      </div>
    );
  }

  if (error || !orden) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-red-700 text-sm">
        Error cargando la orden.
      </div>
    );
  }

  const nextAction = nextOrderAction[orden.estado];
  const available = orden.transiciones_disponibles;
  const canAdvance = canTransition && nextAction && available.some((t) => t.accion === nextAction.accion);
  const correction = previousOrderAction[orden.estado];
  const canCorrect = canTransition && correction && available.some((t) => t.accion === correction.accion);
  const canCancel = canTransition && available.some((t) => t.accion === "cancelar");
  const cotizando = orden.estado === "COTIZADO";
  const nextLine = Math.max(0, ...orden.items.map((item) => item.orden_linea)) + 1;

  return (
    <div className="space-y-6">
      <Link className="text-sm font-medium text-brand-700 hover:underline" to="/ordenes">Volver a órdenes</Link>
      {/* Header */}
      <div className="workflow-panel p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <h1 className="page-title">
              {orden.numero_orden}
            </h1>

            <div className="flex items-center gap-2 mt-2 text-sm text-gray-600">
              <User size={14} />
              {orden.cliente_nombre}
            </div>

            <div className="flex items-center gap-2 mt-1 text-sm text-gray-500">
              <Calendar size={14} />
              Creado: {orden.creado_en}
            </div>
          </div>

          <div className="flex flex-col items-start md:items-end gap-2">
            <StatusBadge
              estado={orden.estado}
              label={orden.estado_display}
            />

            <span
              className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                orden.prioridad === "CRITICA"
                  ? "bg-red-100 text-red-700"
                  : orden.prioridad === "URGENTE"
                  ? "bg-orange-100 text-orange-700"
                  : "bg-gray-100 text-gray-700"
              }`}
            >
              {orden.prioridad}
            </span>
          </div>
        </div>
      </div>

      {notice && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-900">{notice}</p>}
      {(canAdvance || canCancel || canCorrect) && <section className="workflow-panel p-5" aria-label="Siguiente paso de la orden">
        <h2 className="font-semibold text-ink">¿Qué sigue?</h2>
        {canAdvance && <p className="mt-2 text-sm text-stone-600">{nextAction.explanation}</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          {canAdvance && <button type="button" className="action-primary" onClick={() => { setNotice(""); setSelection({ order: orden, action: nextAction }); }}>
            {nextAction.label}<ArrowRight size={16} aria-hidden="true" />
          </button>}
          {canCorrect && <button type="button" className="action-secondary" onClick={() => { setNotice(""); setSelection({ order: orden, action: correction }); }}>Corregir estado</button>}
          {canCancel && <button type="button" className="action-secondary text-red-700" onClick={() => { setNotice(""); setSelection({ order: orden, action: cancelOrderAction }); }}>Cancelar orden</button>}
        </div>
      </section>}

      {/* Resumen financiero */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="workflow-panel">
          <p className="text-xs font-medium text-gray-500">
            Subtotal
          </p>

          <p className="text-xl font-bold mt-2">
            ${Number(orden.subtotal_neto).toFixed(2)}
          </p>
        </div>

        <div className="workflow-panel">
          <p className="text-xs font-medium text-gray-500">
            IVA
          </p>

          <p className="text-xl font-bold mt-2">
            ${Number(orden.total_iva).toFixed(2)}
          </p>
        </div>

        <div className="workflow-panel">
          <p className="text-xs font-medium text-gray-500">
            Total
          </p>

          <p className="text-xl font-bold mt-2 flex items-center gap-1">
            <DollarSign size={18} />
            {Number(orden.total_orden).toFixed(2)}
          </p>
        </div>
      </div>

      {canEditOrder && <ProformasOrden key={orden.id} orden={orden} />}

      {/* Descripción */}
      <div className="workflow-panel p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold text-gray-800">Descripción y entrega</h2>
          {cotizando && canEditOrder && <button className="action-secondary" onClick={() => {
            edit.reset(); setEditing(!editing);
          }}>{editing ? "Cerrar formulario" : "Editar orden"}</button>}
        </div>
        {editing && cotizando ? <form className="space-y-3" onSubmit={(event) => {
          event.preventDefault(); edit.mutate(new FormData(event.currentTarget));
        }}>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Prioridad"><select className="field-control" name="prioridad" defaultValue={orden.prioridad}>
              <option value="NORMAL">Normal</option><option value="URGENTE">Urgente</option><option value="CRITICA">Crítica</option>
            </select></Field>
            <Field label="Fecha de entrega"><input className="field-control" type="date" name="fecha_compromiso"
              defaultValue={orden.fecha_compromiso ?? ""} /></Field>
          </div>
          <Field label="Descripción"><textarea className="field-control" name="descripcion_general"
            rows={3} defaultValue={orden.descripcion_general} /></Field>
          <ErrorNotice error={edit.error} />
          <button className="action-primary" disabled={edit.isPending}>Guardar orden</button>
        </form> : <>
          <p className="mb-2 text-sm text-gray-600">Entrega prevista: {orden.fecha_compromiso || "Sin fecha"}</p>
          <p className="whitespace-pre-wrap text-sm text-gray-600">{orden.descripcion_general || "Sin descripción"}</p>
        </>}
      </div>

      {/* Items */}
      <div className="list-panel">
        <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-gray-100">
          <h2 className="font-semibold text-gray-800">
            Líneas de la orden
          </h2>
          {cotizando && canAdd && <button className="action-secondary"
            onClick={() => { setCurrentLine(undefined); setNewLine(!newLine); }}>
            {newLine ? "Cerrar formulario" : "Nueva línea"}
          </button>}
        </div>

        <div className="overflow-x-auto">
          <table className="data-table min-w-[35rem] text-sm">
            <thead className="bg-gray-50 border-b border-gray-100">
              <tr>
                <th className="text-left px-4 py-3">Código</th>
                <th className="text-left px-4 py-3">Descripción</th>
                <th className="text-right px-4 py-3">Cant.</th>
                <th className="text-right px-4 py-3">Precio</th>
                <th className="text-right px-4 py-3">Total</th>
                {cotizando && (canEdit || canDelete) && <th className="px-4 py-3 text-right">Acciones</th>}
              </tr>
            </thead>

            <tbody className="divide-y divide-gray-50">
              {orden.items.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-3 font-mono text-xs">
                    {item.catalogo_item_codigo}
                  </td>

                  <td className="px-4 py-3">
                    {item.descripcion_personalizada || item.catalogo_item_nombre}
                  </td>

                  <td className="px-4 py-3 text-right">
                    {item.cantidad}
                  </td>

                  <td className="px-4 py-3 text-right">
                    ${Number(item.precio_unitario_neto).toFixed(2)}
                  </td>

                  <td className="px-4 py-3 text-right font-semibold">
                    ${Number(item.monto_total).toFixed(2)}
                  </td>
                  {cotizando && (canEdit || canDelete) && <td className="space-x-3 px-4 py-3 text-right">
                    {canEdit && <button className="text-brand-700 hover:underline"
                      onClick={() => { setNewLine(false); setCurrentLine(item); }}>Editar</button>}
                    {canDelete && <button className="text-red-700 hover:underline" disabled={remove.isPending}
                      onClick={() => { if (window.confirm("¿Eliminar esta línea de la cotización?")) remove.mutate(item.id); }}>
                      Eliminar
                    </button>}
                  </td>}
                </tr>
              ))}
            </tbody>
          </table>
          {!orden.items.length && <p className="p-4 text-sm text-gray-600">La orden aún no tiene líneas.</p>}
        </div>
        <ErrorNotice error={remove.error} />
        {cotizando && (newLine || currentLine) && <OrdenLineForm key={currentLine?.id ?? "new"} order={orden.id}
          nextLine={nextLine} current={currentLine} onSaved={() => { setNewLine(false); setCurrentLine(undefined); refresh(); }} />}
      </div>

      {/* Historial */}
      <div className="workflow-panel p-5">
        <h2 className="font-semibold text-gray-800 mb-4">
          Historial de Estados
        </h2>

        <div className="space-y-3">
          {!orden.historial_estados.length && <p className="text-sm text-gray-600">Aún no hay cambios de estado.</p>}
          {orden.historial_estados.map((evento) => (
            <div
              key={evento.id}
              className="border border-gray-100 rounded-lg p-3"
            >
              <div className="font-medium text-sm">
                {evento.estado_anterior || "INICIO"}
                {" → "}
                {evento.estado_nuevo}
              </div>

              <div className="text-xs text-gray-500 mt-1">
                {evento.timestamp}
              </div>

              <div className="text-xs text-gray-600 mt-1">
                {evento.cambiado_por_nombre}
              </div>

              {evento.notas && (
                <div className="text-sm text-gray-700 mt-2">
                  {evento.notas}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {selection && canTransition && <OrderTransitionDialog selection={selection} onClose={() => setSelection(undefined)}
        onSuccess={({ action }) => { setSelection(undefined); setNotice(action.correction ? "Estado corregido correctamente." : "Estado actualizado correctamente."); setCurrentLine(undefined); setNewLine(false); setEditing(false); }} />}
    </div>
  );
}
