import type { EstadoOrden } from "@/types/api.types";

export type OrderAction = {
  accion: string;
  label: string;
  target: EstadoOrden;
  explanation: string;
  correction?: boolean;
};

export const nextOrderAction: Partial<Record<EstadoOrden, OrderAction>> = {
  COTIZADO: { accion: "confirmar_pedido", label: "Confirmar pedido", target: "PENDIENTE_PAGO", explanation: "El cliente aceptó la cotización. La orden quedará pendiente de pago o anticipo." },
  PENDIENTE_PAGO: { accion: "iniciar_disenio", label: "Confirmar pago e iniciar diseño", target: "EN_DISENIO", explanation: "Confirma que se recibió el pago o anticipo acordado. Esta acción cambia el estado; no registra un movimiento financiero." },
  EN_DISENIO: { accion: "pasar_a_produccion", label: "Aprobar diseño", target: "EN_PRODUCCION", explanation: "El cliente aprobó el diseño y el trabajo puede entrar a producción." },
  EN_PRODUCCION: { accion: "marcar_listo", label: "Marcar como listo", target: "LISTO_ENTREGA", explanation: "El trabajo está terminado y listo para entregar o enviar." },
  LISTO_ENTREGA: { accion: "registrar_entrega", label: "Confirmar entrega", target: "ENTREGADO", explanation: "El cliente recibió el trabajo. La orden saldrá del tablero de órdenes activas." },
};

export const cancelOrderAction: OrderAction = {
  accion: "cancelar", label: "Cancelar orden", target: "CANCELADO", explanation: "La orden se cancelará y saldrá del tablero de órdenes activas.",
};

export const previousOrderAction: Partial<Record<EstadoOrden, OrderAction>> = {
  PENDIENTE_PAGO: { accion: "volver_a_cotizado", label: "Volver a cotizado", target: "COTIZADO", correction: true, explanation: "Corrige un pedido confirmado por error. No se eliminarán registros ni se anularán pagos." },
  EN_DISENIO: { accion: "volver_a_pendiente", label: "Volver a pendiente de pago", target: "PENDIENTE_PAGO", correction: true, explanation: "Corrige el inicio de diseño. No se devolverá ni anulará dinero automáticamente." },
  EN_PRODUCCION: { accion: "volver_a_disenio", label: "Volver a diseño", target: "EN_DISENIO", correction: true, explanation: "Corrige el inicio de producción. Si ya hay consumos de materiales, se requiere revisión de inventario." },
  LISTO_ENTREGA: { accion: "volver_a_produccion", label: "Volver a producción", target: "EN_PRODUCCION", correction: true, explanation: "El trabajo todavía requiere producción. Se conservan sus consumos, pagos e historial." },
  ENTREGADO: { accion: "volver_a_listo", label: "Volver a listo para entrega", target: "LISTO_ENTREGA", correction: true, explanation: "Corrige una entrega confirmada por error. No se anulan pagos ni consumos." },
};
