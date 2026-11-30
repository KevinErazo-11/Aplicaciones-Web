import { isAxiosError } from "axios";
import type { ReactElement } from "react";
import { cloneElement, useId, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import api from "@/api/axios";
import type { PaginatedResponse } from "@/types/api.types";

export function ErrorNotice({ error }: { error: unknown }) {
  if (!error) return null;
  const response = isAxiosError(error) ? error.response : undefined;
  const body: unknown = response?.data;
  let message = "No se pudo completar la solicitud. Intenta de nuevo.";
  if (response?.status === 403) {
    message = "No tienes permiso para realizar esta acción.";
  } else if (isAxiosError(error) && error.response?.status === 429) {
    message = "Demasiadas solicitudes. Intenta de nuevo más tarde.";
  } else if (body && typeof body === "object") {
    const errors = Object.values(body).flat().filter((item): item is string => typeof item === "string");
    if (errors.length) message = errors.join(" ");
  }
  return <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{message}</p>;
}

export function Field({ label, children }: { label: string; children: ReactElement<{ id?: string }> }) {
  const generatedId = useId();
  const id = children.props.id || generatedId;
  return <div className="min-w-0">
    <label htmlFor={id} className="mb-1 block text-sm font-medium text-gray-700">{label}</label>
    {cloneElement(children, { id })}
  </div>;
}

export function Pager({ page, setPage, data }: {
  page: number;
  setPage: (page: number) => void;
  data?: { previous: string | null; next: string | null; count: number };
}) {
  if (!data || (!data.previous && !data.next && page === 1)) return null;
  return <nav aria-label="Paginación" className="flex flex-wrap items-center gap-3 text-sm">
    <button type="button" className="action-secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Anterior</button>
    <span>Página {page} · {data.count} registros</span>
    <button type="button" className="action-secondary" disabled={!data.next} onClick={() => setPage(page + 1)}>Siguiente</button>
  </nav>;
}

export function RecordSelect<T extends { id: number }>({
  endpoint, label, name, getLabel, onSelect, optional = false, params, searchable = true,
}: {
  endpoint: string;
  label: string;
  name: string;
  getLabel: (record: T) => string;
  onSelect?: (record: T | undefined) => void;
  optional?: boolean;
  params?: Record<string, string>;
  searchable?: boolean;
}) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<T>();
  const { data, error, isFetching } = useQuery({
    queryKey: ["record-select", endpoint, search, page, params],
    queryFn: async ({ signal }) => (await api.get<PaginatedResponse<T>>(endpoint, {
      signal, params: { ...params, search: search || undefined, page },
    })).data,
  });
  const results = data?.results ?? [];
  const options = selected && !results.some((record) => record.id === selected.id)
    ? [selected, ...results] : results;
  return <div className="space-y-2">
    {searchable && <Field label={`Buscar ${label.toLowerCase()}`}>
      <input className="field-control" type="search" value={search}
        onChange={(event) => { setSearch(event.target.value); setPage(1); }} />
    </Field>}
    <Field label={label}>
      <select className="field-control" name={name} required={!optional} value={selected?.id ?? ""}
        onChange={(event) => {
          const record = options.find((item) => item.id === Number(event.target.value));
          setSelected(record);
          onSelect?.(record);
        }}>
        <option value="">{isFetching ? "Cargando…" : optional ? "Sin seleccionar" : "Seleccionar…"}</option>
        {options.map((record) => <option value={record.id} key={record.id}>{getLabel(record)}</option>)}
      </select>
    </Field>
    <ErrorNotice error={error} />
    <Pager data={data} page={page} setPage={setPage} />
  </div>;
}
