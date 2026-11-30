import { useQuery } from "@tanstack/react-query";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import type { DashboardData } from "@/types/api.types";

export type ReportPeriod = { inicio: string; fin: string };
export type MonthlyFlow = { mes: string; ingresos: string; egresos: string; utilidad: string };

export function useDashboard(period?: ReportPeriod) {
  return useQuery({
    queryKey: ["dashboard", period],
    queryFn: async ({ signal }) => (await api.get<DashboardData>(ENDPOINTS.FINANZAS.DASHBOARD, {
      signal, params: period ? { fecha_inicio: period.inicio, fecha_fin: period.fin } : undefined,
    })).data,
    refetchInterval: 60_000,
  });
}

export function useMonthlyFlow(year: number) {
  return useQuery({
    queryKey: ["reportes", "tendencia", year],
    queryFn: async ({ signal }) => (await api.get<{ anio: number; meses: MonthlyFlow[] }>(
      ENDPOINTS.FINANZAS.REPORTE_TENDENCIA, { signal, params: { anio: year } },
    )).data.meses,
  });
}
