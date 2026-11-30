import SortControl from "@/components/SortControl";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, CalendarDays, ExternalLink, MoreHorizontal, RefreshCw, Undo2 } from "lucide-react";
import { Link } from "react-router-dom";
import { useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { usePermission } from "@/hooks/useAuth";
import OrderTransitionDialog, { type TransitionSelection } from "../crm/ordenes/OrderTransitionDialog";
import { nextOrderAction, previousOrderAction, type OrderAction } from "../crm/ordenes/orderTransitions";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import StatusBadge from "@/components/StatusBadge";
import { ErrorNotice } from "@/components/Workflow";
import { ecuadorToday, formatDateOnly, formatUsd } from "@/lib-format";
import type { KanbanData, OrdenList, PrioridadOrden } from "@/types/api.types";
import { useKanbanSocket } from "./useKanbanSocket";

const priority: Record<PrioridadOrden, { label: string; style: string }> = {
  NORMAL: { label: "Normal", style: "bg-stone-100 text-stone-700" },
  URGENTE: { label: "Urgente", style: "bg-brand-50 text-brand-800" },
  CRITICA: { label: "Crítica", style: "bg-red-100 text-red-900" },
};

function OrderMenu({ order, action, correction, onSelect }: {
  order: OrdenList;
  action: OrderAction | undefined;
  correction: OrderAction | undefined;
  onSelect: (selection: TransitionSelection) => void;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const menuId = useId();
  const close = (restoreFocus = false) => {
    setOpen(false);
    if (restoreFocus) trigger.current?.focus();
  };

  useLayoutEffect(() => {
    if (!open || !trigger.current || !menu.current) return;
    const button = trigger.current;
    const panel = menu.current;
    const bounds = button.getBoundingClientRect();
    const width = panel.offsetWidth;
    const height = panel.offsetHeight;
    const left = Math.max(8, Math.min(bounds.right - width, window.innerWidth - width - 8));
    const top = bounds.bottom + height + 8 <= window.innerHeight
      ? bounds.bottom + 4 : Math.max(8, bounds.top - height - 4);
    panel.style.left = `${left}px`;
    panel.style.top = `${top}px`;
    panel.querySelector<HTMLElement>('[role="menuitem"]')?.focus({ preventScroll: true });
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !panel.contains(event.target) && !button.contains(event.target)) setOpen(false);
    };
    const dismiss = (event: Event) => {
      if (event.target instanceof Node && panel.contains(event.target)) return;
      if (panel.contains(document.activeElement)) button.focus({ preventScroll: true });
      setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    window.addEventListener("resize", dismiss);
    window.addEventListener("scroll", dismiss, true);
    return () => {
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("resize", dismiss);
      window.removeEventListener("scroll", dismiss, true);
    };
  }, [open]);

  const itemClass = "flex min-h-10 w-full items-center gap-2 rounded-md px-3 py-2 text-left text-xs font-medium leading-snug text-stone-700 hover:bg-stone-100 focus-visible:bg-stone-100";
  return <>
    <button ref={trigger} type="button" draggable={false}
      className="inline-flex h-7 w-8 shrink-0 items-center justify-center rounded-md text-stone-500 hover:bg-stone-100 hover:text-ink"
      aria-label={`Acciones de la orden ${order.numero_orden}`} title="Acciones de la orden"
      aria-haspopup="menu" aria-expanded={open} aria-controls={open ? menuId : undefined}
      onDragStart={(event) => { event.preventDefault(); event.stopPropagation(); }}
      onKeyDown={(event) => { if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); setOpen(true); } }}
      onClick={() => setOpen(!open)}>
      <MoreHorizontal size={18} aria-hidden="true" />
    </button>
    {open && createPortal(<div ref={menu} id={menuId} role="menu" aria-label={`Acciones de ${order.numero_orden}`}
      className="fixed z-[80] w-56 max-w-[calc(100vw_-_16px)] max-h-[calc(100vh_-_16px)] overflow-auto rounded-lg border border-line bg-white p-1 shadow-lg"
      style={{ top: 0, left: 0 }}
      onDragStart={(event) => { event.preventDefault(); event.stopPropagation(); }}
      onBlur={(event) => { if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget) && event.relatedTarget !== trigger.current) setOpen(false); }}
      onKeyDown={(event) => {
        if (event.key === "Escape") { event.preventDefault(); close(true); return; }
        if (event.key === "Tab") { close(true); return; }
        if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        const items = Array.from(event.currentTarget.querySelectorAll<HTMLElement>('[role="menuitem"]'));
        const index = items.indexOf(document.activeElement as HTMLElement);
        const next = event.key === "Home" ? 0 : event.key === "End" ? items.length - 1
          : (index + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        items[next]?.focus();
      }}>
      {action && <button type="button" role="menuitem" className={`${itemClass} !text-brand-800`} onClick={() => { close(true); onSelect({ order, action }); }}>
        <ArrowRight size={15} className="shrink-0" aria-hidden="true" /> <span>{action.label}</span>
      </button>}
      {correction && <button type="button" role="menuitem" className={itemClass} onClick={() => { close(true); onSelect({ order, action: correction }); }}>
        <Undo2 size={15} className="shrink-0" aria-hidden="true" /> <span>Corregir estado</span>
      </button>}
      {(action || correction) && <div role="separator" className="mx-2 my-1 border-t border-line" />}
      <Link role="menuitem" to={`/ordenes/${order.id}`} className={itemClass} onClick={() => close()}>
        <ExternalLink size={15} className="shrink-0" aria-hidden="true" /> <span>Ver orden</span>
      </Link>
    </div>, document.body)}
  </>;
}

function OrderCard({ order, today, canTransition, onSelect, onDrag, onDragEnd }: {
  order: OrdenList; today: string; canTransition: boolean;
  onSelect: (selection: TransitionSelection) => void;
  onDrag: (selection: TransitionSelection) => void;
  onDragEnd: () => void;
}) {
  const action = canTransition ? nextOrderAction[order.estado] : undefined;
  const correction = canTransition ? previousOrderAction[order.estado] : undefined;
  const due = order.fecha_compromiso;
  const overdue = Boolean(due && due < today);

  return <article className="board-card" draggable={Boolean(action)}
    onDragStart={(event) => {
      if (!action || (event.target instanceof Element && event.target.closest("button, [role=menu]"))) { event.preventDefault(); return; }
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", String(order.id));
      onDrag({ order, action });
    }} onDragEnd={onDragEnd}>
    <div className="flex items-center justify-between gap-1">
      <Link to={`/ordenes/${order.id}`} className="min-w-0 break-words rounded text-xs font-semibold tabular-nums text-brand-800" draggable={false}>{order.numero_orden}</Link>
      <div className="flex shrink-0 items-center gap-1">
        <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${priority[order.prioridad].style}`}>
          {priority[order.prioridad].label}
        </span>
        <OrderMenu order={order} action={action} correction={correction} onSelect={onSelect} />
      </div>
    </div>
    <Link to={`/ordenes/${order.id}`} className="block rounded" draggable={false}>
      <p className="my-2 break-words text-sm font-semibold leading-snug text-ink">{order.cliente_nombre}</p>
      <div className="flex flex-wrap items-center justify-between gap-1 text-xs text-stone-600">
        <span className="font-semibold tabular-nums text-ink">{formatUsd(order.total_orden)}</span>
        {due && <span className={`inline-flex items-center gap-1 ${overdue ? "font-medium text-red-800" : ""}`}>
          <CalendarDays size={13} aria-hidden="true" />{formatDateOnly(due)}
        </span>}
      </div>
      {overdue && <div className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-red-800">
        <AlertTriangle size={13} aria-hidden="true" /> Entrega vencida
      </div>}
      {order.dias_en_estado > 3 && <p className="mt-1 text-xs text-stone-600">{order.dias_en_estado} días en este estado</p>}
    </Link>

  </article>;
}

type BoardSort = "numero_orden" | "cliente_nombre" | "prioridad" | "total_orden" | "fecha_compromiso" | "creado_en" | "dias_en_estado";
const ranks = { NORMAL: 0, URGENTE: 1, CRITICA: 2 };
const collator = new Intl.Collator("es-EC", { numeric: true, sensitivity: "base" });
function sortedOrders(orders: OrdenList[], field: BoardSort | "", desc: boolean) {
  if (!field) return orders;
  const value = (o: OrdenList) => field === "prioridad" ? ranks[o.prioridad] : field === "total_orden" ? Number(o.total_orden) : o[field];
  return [...orders].sort((a, b) => {
    const x = value(a), y = value(b);
    if (x == null || y == null) return x == null && y == null ? a.id - b.id : x == null ? 1 : -1;
    const result = typeof x === "number" && typeof y === "number" ? x - y : collator.compare(String(x), String(y));
    return (desc ? -result : result) || a.id - b.id;
  });
}

export default function KanbanBoard() {
  useKanbanSocket();
  const canTransition = usePermission("transicionar_orden");
  const [selection, setSelection] = useState<TransitionSelection>();
  const [dragging, setDragging] = useState<TransitionSelection>();
  const [sort, setSort] = useState<BoardSort | "">("");
  const [desc, setDesc] = useState(false);
  const [notice, setNotice] = useState("");
  const [undo, setUndo] = useState<TransitionSelection>();
  const { data, error, isPending, isFetching, refetch } = useQuery<KanbanData>({
    queryKey: ["kanban"],
    queryFn: async ({ signal }) => (await api.get<KanbanData>(ENDPOINTS.PRODUCCION.KANBAN, { signal })).data,
    refetchInterval: 60_000,
  });
  const today = ecuadorToday();
  const overdue = data?.columnas.flatMap((column) => column.ordenes)
    .filter((order) => order.fecha_compromiso && order.fecha_compromiso < today).length ?? 0;

  return <section className="min-w-0 space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 className="page-title">Producción</h1>
        {data && <p className="mt-1.5 text-sm text-stone-600">
          {data.total_activas} {data.total_activas === 1 ? "orden activa" : "órdenes activas"}
          {overdue > 0 && <span className="font-semibold text-red-800"> · {overdue} {overdue === 1 ? "vencida" : "vencidas"}</span>}
        </p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <SortControl options={[["numero_orden", "Número de orden"], ["cliente_nombre", "Cliente"], ["prioridad", "Prioridad", "number"], ["total_orden", "Total", "number"], ["fecha_compromiso", "Fecha de entrega", "date"], ["creado_en", "Fecha de registro", "date"], ["dias_en_estado", "Días en estado", "number"]]} field={sort} desc={desc} onChange={(field, descending) => { setSort(field as BoardSort | ""); setDesc(descending); }} />
      <button type="button" onClick={() => void refetch()} className="action-secondary" disabled={isFetching}>
        <RefreshCw size={15} className={isFetching ? "animate-spin" : ""} aria-hidden="true" /> Actualizar
      </button>
      </div>
    </header>
    {canTransition && <p className="text-sm text-stone-600">Abre los tres puntos (···) de cada tarjeta para avanzar o corregir su estado. También puedes arrastrar los trabajos a la siguiente columna o pulsar su nombre para ver los detalles.</p>}
    {notice && <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-green-50 p-3 text-sm text-green-900">
      <p role="status">{notice}</p>
      {undo && canTransition && <button type="button" className="action-secondary !min-h-9" onClick={() => setSelection(undo)}>
        <Undo2 size={15} aria-hidden="true" /> Deshacer cambio
      </button>}
    </div>}
    <ErrorNotice error={error} />
    {isPending && <p className="workflow-panel text-sm" role="status">Cargando tablero…</p>}
    {data && <div className="board" tabIndex={0} role="region" aria-label="Tablero de estados de producción">
      {data.columnas.map((column) => <section key={column.estado} className={`board-column ${canTransition && dragging?.action.target === column.estado ? "ring-2 ring-inset ring-brand-600" : ""}`}
        aria-label={column.label}
        onDragOver={(event) => {
          if (canTransition && dragging?.action.target === column.estado) {
            event.preventDefault(); event.dataTransfer.dropEffect = "move";
          }
        }} onDrop={(event) => {
          if (!canTransition || !dragging || dragging.action.target !== column.estado) return;
          event.preventDefault();
          setNotice(""); setUndo(undefined); setSelection(dragging); setDragging(undefined);
        }}>
        <header className="board-column-header">
          <StatusBadge estado={column.estado} label={column.label} />
          <span className="rounded-md bg-white px-1.5 py-0.5 text-xs font-semibold text-stone-700">{column.total}</span>
        </header>
        <div className="space-y-2 p-2">
          {!column.ordenes.length && <p className="py-5 text-center text-xs text-stone-600">Sin órdenes</p>}
          {sortedOrders(column.ordenes, sort, desc).map((order) => <OrderCard key={order.id} order={order} today={today} canTransition={canTransition}
            onSelect={(value) => { setNotice(""); setUndo(undefined); setSelection(value); }}
            onDrag={setDragging} onDragEnd={() => setDragging(undefined)} />)}
        </div>
      </section>)}
    </div>}
    {selection && canTransition && <OrderTransitionDialog selection={selection} onClose={() => setSelection(undefined)}
      onSuccess={({ order, action }, updated) => {
        setSelection(undefined);
        setNotice(`Orden ${order.numero_orden}: ${action.correction ? "estado corregido" : "estado actualizado"} correctamente.`);
        const reverse = !action.correction && previousOrderAction[updated.estado];
        setUndo(reverse ? { order: { ...order, ...updated }, action: reverse } : undefined);
      }} />}
  </section>;
}
