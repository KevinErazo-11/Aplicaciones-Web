import { useEffect, useId, useRef } from "react";
import { AlertTriangle } from "lucide-react";

interface ConfirmModalProps {
  open: boolean;
  title: string;
  message: string;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export default function ConfirmModal({ open, title, message, loading, onConfirm, onCancel }: ConfirmModalProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const label = useId();
  const description = useId();

  useEffect(() => {
    const modal = dialog.current;
    if (open && !modal?.open) modal?.showModal();
    if (!open && modal?.open) modal.close();
    return () => { if (modal?.open) modal.close(); };
  }, [open]);

  return <dialog ref={dialog} className="confirm-dialog" aria-labelledby={label} aria-describedby={description}
    onCancel={(event) => { event.preventDefault(); if (!loading) onCancel(); }}>
    <span className="metric-icon tone-brand"><AlertTriangle size={19} aria-hidden="true" /></span>
    <h2 id={label} className="mt-3 text-lg font-bold text-ink">{title}</h2>
    <p id={description} className="mt-2 break-words text-sm leading-relaxed text-stone-600">{message}</p>
    <div className="mt-5 flex flex-wrap justify-end gap-2">
      <button type="button" className="action-secondary" onClick={onCancel} disabled={loading} autoFocus>Cancelar</button>
      <button type="button" className="action-primary" onClick={onConfirm} disabled={loading}>
        {loading ? "Desactivando…" : "Desactivar"}
      </button>
    </div>
  </dialog>;
}
