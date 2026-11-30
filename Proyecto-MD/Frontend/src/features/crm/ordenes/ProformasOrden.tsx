import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";

import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import { ErrorNotice, Field, Pager } from "@/components/Workflow";
import { ecuadorToday, formatDateOnly } from "@/lib-format";
import type { PaginatedResponse } from "@/types/api.types";

type Proforma = {
  id: number;
  version: number;
  emitida_en: string;
  valida_hasta: string;
  condiciones: {
    disenos?: string;
    forma_pago: string;
    plazo_entrega: string;
    instalacion: string;
    observaciones: string;
  };
};

type OrdenParaProforma = {
  id: number;
  estado: string;
  fecha_compromiso: string | null;
  items: readonly unknown[];
};

function vigenciaInicial(hoy: string) {
  const fecha = new Date(`${hoy}T12:00:00Z`);
  fecha.setUTCDate(fecha.getUTCDate() + 15);
  return fecha.toISOString().slice(0, 10);
}

function fechaDelPlazo(plazo: string) {
  const escrita = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(plazo);
  const iso = escrita ? `${escrita[3]}-${escrita[2]}-${escrita[1]}` : plazo;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "";
  const fecha = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(fecha.getTime()) || fecha.toISOString().slice(0, 10) !== iso ? "" : iso;
}

function EntregaProforma({ plazoGuardado, fechaOrden }: { plazoGuardado: string; fechaOrden: string | null }) {
  const fechaGuardada = fechaDelPlazo(plazoGuardado);
  const [porEscrito, setPorEscrito] = useState(Boolean(plazoGuardado && !fechaGuardada));
  const [fecha, setFecha] = useState(fechaGuardada || fechaOrden || "");
  const [plazo, setPlazo] = useState(fechaGuardada ? "" : plazoGuardado);

  return <div className="relative min-w-0">
    {porEscrito ? (
      <Field label="Plazo de entrega">
        <input className="field-control" name="plazo_entrega" maxLength={180}
          placeholder="Ej. Cinco días hábiles" value={plazo} onChange={(event) => setPlazo(event.target.value)} />
      </Field>
    ) : (
      <Field label="Fecha de entrega">
        <input className="field-control" type="date" name="fecha_entrega"
          value={fecha} onChange={(event) => setFecha(event.target.value)} />
      </Field>
    )}
    <button type="button" className="absolute right-0 top-0 text-sm font-medium text-brand-700 hover:underline"
      onClick={() => setPorEscrito(!porEscrito)}>
      {porEscrito ? "Elegir fecha" : "Escribir un plazo"}
    </button>
  </div>;
}

export default function ProformasOrden({ orden }: { orden: OrdenParaProforma }) {
  const [page, setPage] = useState(1);
  const [abierto, setAbierto] = useState(false);
  const queryClient = useQueryClient();
  const endpoint = ENDPOINTS.PRODUCCION.PROFORMAS(orden.id);
  const hoy = ecuadorToday();
  const proformas = useQuery({
    queryKey: ["proformas", orden.id, page],
    queryFn: async ({ signal }) =>
      (await api.get<PaginatedResponse<Proforma>>(endpoint, { params: { page }, signal })).data,
  });
  const ultima = page === 1 ? proformas.data?.results[0] : undefined;
  const plazoGuardado = ultima?.condiciones.plazo_entrega ?? "";
  const emitir = useMutation({
    mutationFn: async (form: FormData) => {
      const fecha = form.get("fecha_entrega");
      form.delete("fecha_entrega");
      if (typeof fecha === "string" && fecha && (fecha !== orden.fecha_compromiso || plazoGuardado)) {
        const [anio, mes, dia] = fecha.split("-");
        form.set("plazo_entrega", `${dia}/${mes}/${anio}`);
      }
      return (await api.post<Proforma>(endpoint, Object.fromEntries(form))).data;
    },
    onSuccess: async () => {
      setAbierto(false);
      setPage(1);
      await queryClient.invalidateQueries({ queryKey: ["proformas", orden.id] });
    },
  });
  const puedeEmitir = orden.estado === "COTIZADO";

  return (
    <section className="workflow-panel space-y-4 p-5" aria-labelledby="proformas-orden">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="proformas-orden" className="flex items-center gap-2 font-semibold text-gray-800">
          <FileText size={17} aria-hidden="true" /> Proformas
        </h2>
        {puedeEmitir && orden.items.length > 0 && (
          <button type="button" className="action-secondary" onClick={() => {
            emitir.reset(); setPage(1); setAbierto(!abierto);
          }}>
            {abierto ? "Cerrar formulario" : "Generar proforma"}
          </button>
        )}
      </div>
      {puedeEmitir && orden.items.length === 0 &&
        <p className="text-sm text-gray-600">Agrega un ítem para poder generar la proforma.</p>}

      {abierto && puedeEmitir && orden.items.length > 0 && proformas.data && page === 1 && (
        <form className="space-y-3 border-t border-stone-200 pt-4" onSubmit={(event) => {
          event.preventDefault();
          emitir.mutate(new FormData(event.currentTarget));
        }}>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Válida hasta">
              <input className="field-control" type="date" name="valida_hasta" required min={hoy}
                defaultValue={ultima && ultima.valida_hasta >= hoy ? ultima.valida_hasta : vigenciaInicial(hoy)} />
            </Field>
            <EntregaProforma plazoGuardado={plazoGuardado} fechaOrden={orden.fecha_compromiso} />
            <Field label="Forma de pago">
              <input className="field-control" name="forma_pago" maxLength={300}
                placeholder="Describe el acuerdo con el cliente" defaultValue={ultima?.condiciones.forma_pago} />
            </Field>
            <Field label="Instalación">
              <input className="field-control" name="instalacion" maxLength={180}
                placeholder="Si aplica" defaultValue={ultima?.condiciones.instalacion} />
            </Field>
          </div>
          <Field label="Diseños">
            <input className="field-control" name="disenos" maxLength={180} defaultValue={ultima?.condiciones.disenos} />
          </Field>
          <Field label="Observaciones para el cliente">
            <textarea className="field-control" name="observaciones" rows={2} maxLength={800}
              defaultValue={ultima?.condiciones.observaciones} />
          </Field>
          <ErrorNotice error={emitir.error} />
          <button className="action-primary" disabled={emitir.isPending}>
            {emitir.isPending ? "Guardando…" : "Guardar proforma"}
          </button>
        </form>
      )}

      <ErrorNotice error={proformas.error} />
      {proformas.isPending && <p className="text-sm text-gray-600" role="status">Cargando proformas…</p>}
      {emitir.isSuccess && <p className="text-sm text-green-800" role="status">La proforma está lista para descargar.</p>}
      {proformas.data?.results.length === 0 && !abierto &&
        <p className="text-sm text-gray-600">Aún no hay proformas para esta orden.</p>}
      {proformas.data && proformas.data.results.length > 0 && (
        <ul className="divide-y divide-stone-200 border-t border-stone-200">
          {proformas.data.results.map((proforma) => (
            <li key={proforma.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div>
                <p className="text-sm font-semibold text-gray-800">Versión {proforma.version}</p>
                <p className="text-xs text-gray-600">
                  Emitida {formatDateOnly(proforma.emitida_en)} · {proforma.valida_hasta < hoy ? "Venció el" : "Válida hasta"} {formatDateOnly(proforma.valida_hasta)}
                </p>
              </div>
              <a className="action-secondary"
                href={`${api.defaults.baseURL}${ENDPOINTS.PRODUCCION.PROFORMA_PDF(orden.id, proforma.id)}`}>
                <Download size={15} aria-hidden="true" /> Descargar PDF
              </a>
            </li>
          ))}
        </ul>
      )}
      {!abierto && <Pager page={page} setPage={setPage} data={proformas.data} />}
    </section>
  );
}
