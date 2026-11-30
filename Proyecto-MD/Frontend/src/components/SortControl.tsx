import { useEffect, useRef, type ReactNode } from "react";
import { ArrowDown, ArrowDownUp, ArrowUp, ChevronsUpDown, RotateCcw } from "lucide-react";

export type SortOption = readonly [field: string, label: string, kind?: "number" | "date"];
type SortState = { field: string; desc: boolean; onChange: (field: string, desc: boolean) => void };
export function orderParam(field: string, desc: boolean) {
  return field ? `${desc ? "-" : ""}${field},id` : undefined;
}
export function nextSort(current: string, desc: boolean, target: string): [string, boolean] {
  return current !== target ? [target, false] : desc ? ["", false] : [target, true];
}
function SortIcon({ active, desc }: { active: boolean; desc: boolean }) {
  const Icon = active ? (desc ? ArrowDown : ArrowUp) : ChevronsUpDown;
  return <Icon size={13} className={`shrink-0 ${active ? "text-brand-800" : "text-stone-500"}`} aria-hidden="true" />;
}
export function SortHeader({ column, field, desc, onChange, children, className = "" }: SortState & {
  column: string; children: ReactNode; className?: string;
}) {
  const active = field === column;
  const next = !active ? "ascendente" : !desc ? "descendente" : "predeterminado";
  return <th scope="col" className={className} aria-sort={active ? (desc ? "descending" : "ascending") : undefined}>
    <button type="button" className={`inline-flex min-h-7 items-center gap-1 rounded text-left font-semibold hover:text-brand-800 ${active ? "text-brand-800" : ""}`}
      title={`Cambiar a orden ${next}`} onClick={() => onChange(...nextSort(field, desc, column))}>
      {children}<SortIcon active={active} desc={desc} /><span className="sr-only">. Cambiar a orden {next}</span>
    </button>
  </th>;
}
export default function SortControl({ options, field, desc, onChange, children, extraActive = false }: SortState & {
  options: readonly SortOption[]; children?: ReactNode; extraActive?: boolean;
}) {
  const root = useRef<HTMLDetailsElement>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const selected = options.find(option => option[0] === field);
  useEffect(() => {
    function outside(event: PointerEvent) {
      if (root.current && event.target instanceof Node && !root.current.contains(event.target)) root.current.open = false;
    }
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, []);
  return <details ref={root} className="relative ml-auto w-fit max-w-full" onKeyDown={event => {
    if (event.key === "Escape" && root.current?.open) { event.preventDefault(); root.current.open = false; trigger.current?.focus(); }
  }}>
    <summary ref={node => { trigger.current = node; }} className={`flex min-h-10 cursor-pointer list-none items-center gap-2 rounded-lg px-2.5 text-xs font-semibold hover:bg-stone-100 [&::-webkit-details-marker]:hidden ${field || extraActive ? "text-brand-800" : "text-stone-600"}`}>
      <ArrowDownUp size={15} aria-hidden="true" /><span>{selected ? selected[1] : "Ordenar"}{extraActive ? " · Ciudad primero" : ""}</span>
      {selected && <SortIcon active desc={desc} />}
    </summary>
    <div className="absolute right-0 top-full z-30 mt-1 w-64 max-w-[calc(100vw-3rem)] rounded-xl border border-line bg-white p-2 shadow-lg">
      <p className="px-2 pb-1 text-xs font-semibold text-stone-500">Ordenar por</p>
      <div className="max-h-[min(38vh,18rem)] overflow-y-auto">
        {options.map(([value, label]) => <button key={value} type="button" className={`flex min-h-9 w-full items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-stone-100 ${field === value ? "bg-brand-50 font-semibold text-brand-800" : "text-stone-700"}`}
          onClick={() => onChange(...nextSort(field, desc, value))}>
          <span>{label}</span><SortIcon active={field === value} desc={desc} />
        </button>)}
      </div>
      {children && <div className="mt-1 border-t border-line px-2 py-2">{children}</div>}
      <button type="button" className="mt-1 flex min-h-9 w-full items-center gap-2 rounded-md border-t border-line px-2 py-2 text-left text-sm text-stone-700 hover:bg-stone-100 disabled:opacity-50" disabled={!field && !extraActive}
        onClick={() => { onChange("", false); if (root.current) root.current.open = false; trigger.current?.focus(); }}><RotateCcw size={14} aria-hidden="true" /> Restablecer orden</button>
    </div>
  </details>;
}
