import { useEffect, useId, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight } from "lucide-react";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import StatusBadge from "@/components/StatusBadge";
import { ErrorNotice, Field } from "@/components/Workflow";
import type { Orden, OrdenList } from "@/types/api.types";
import type { OrderAction } from "./orderTransitions";

export type TransitionSelection = { order: OrdenList; action: OrderAction };

export default function OrderTransitionDialog({ selection, onClose, onSuccess }: {
  selection: TransitionSelection;
  onClose: () => void;
  onSuccess: (selection: TransitionSelection, updated: Orden) => void;
}) {
  const { order, action } = selection;
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  const [notes, setNotes] = useState("");
  const queryClient = useQueryClient();
  const transition = useMutation({
    mutationFn: async () => (await api.post<Orden>(ENDPOINTS.PRODUCCION.TRANSICION(order.id), {
      accion: action.accion, notas: notes, ...(action.correction ? { revision_estado: order.revision_estado } : {}),
    })).data,
    onSuccess: async (updated) => {
      await Promise.all(["orden", "ordenes", "kanban", "dashboard"].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] })));
      onSuccess(selection, updated);
    },
    onError: () => {
      void queryClient.invalidateQueries({ queryKey: ["kanban"] });
      void queryClient.invalidateQueries({ queryKey: ["orden", order.id] });
    },
  });
  useEffect(() => {
    const modal = dialog.current;
    modal?.showModal();
    return () => { if (modal?.open) modal.close(); };
  }, []);

  return <dialog ref={dialog} className="confirm-dialog" aria-labelledby={titleId} aria-describedby={descriptionId}
    onCancel={(event) => { event.preventDefault(); if (!transition.isPending) onClose(); }}>
    <h2 id={titleId} className="text-lg font-bold text-ink">{action.label}</h2>
    <p className="mt-1 break-words text-sm text-stone-600">{order.numero_orden} · {order.cliente_nombre}</p>
    <div className="my-4 flex flex-wrap items-center gap-2" aria-label="Cambio de estado">
      <StatusBadge estado={order.estado} /> <ArrowRight size={16} aria-hidden="true" /> <StatusBadge estado={action.target} />
    </div>
    <p id={descriptionId} className="mb-4 text-sm leading-relaxed text-stone-700">{action.explanation}</p>
    <form onSubmit={(event) => { event.preventDefault(); if (!transition.isPending && (!action.correction || notes.trim())) transition.mutate(); }} className="space-y-3">
      <Field label={action.correction ? "Motivo de la corrección (obligatorio)" : "Nota (opcional)"}><textarea className="field-control" rows={2} maxLength={action.correction ? 1950 : 2000} required={action.correction} placeholder={action.correction ? "Ej.: Seleccioné la orden equivocada" : undefined}
        value={notes} onChange={(event) => setNotes(event.target.value)} disabled={transition.isPending} /></Field>
      <ErrorNotice error={transition.error} />
      <div className="flex flex-wrap justify-end gap-2">
        <button type="button" className="action-secondary" onClick={onClose} disabled={transition.isPending} autoFocus>Volver</button>
        <button type="submit" className="action-primary" disabled={transition.isPending || Boolean(action.correction && !notes.trim())}>{transition.isPending ? "Guardando…" : action.correction ? "Confirmar corrección" : "Confirmar cambio"}</button>
      </div>
    </form>
  </dialog>;
}
