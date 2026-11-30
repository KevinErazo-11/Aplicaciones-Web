import type { EstadoOrden } from "@/types/api.types";

const states: Record<EstadoOrden, { label: string; color: string }> = {
  COTIZADO: { label: "Cotizado", color: "bg-stone-100 text-stone-700" },
  PENDIENTE_PAGO: { label: "Pendiente de pago", color: "bg-amber-100 text-amber-900" },
  EN_DISENIO: { label: "En diseño", color: "bg-[#e9effa] text-[#294d86]" },
  EN_PRODUCCION: { label: "En producción", color: "bg-[#f8eaf4] text-[#84296a]" },
  LISTO_ENTREGA: { label: "Listo para entrega", color: "bg-teal-100 text-teal-900" },
  ENTREGADO: { label: "Entregado", color: "bg-green-100 text-green-900" },
  CANCELADO: { label: "Cancelado", color: "bg-red-100 text-red-900" },
};

export default function StatusBadge({ estado, label }: { estado: EstadoOrden; label?: string }) {
  const state = states[estado];
  return <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${state.color}`}>
    <i aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
    {label ?? state.label}
  </span>;
}
