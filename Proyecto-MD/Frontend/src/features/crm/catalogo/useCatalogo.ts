// ==============================================================================
// src/features/crm/catalogo/useCatalogo.ts
// Consulta del catálogo mediante React Query.
// ==============================================================================

import { useQuery } from "@tanstack/react-query";

import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";

import type {
  CatalogoItem,
  PaginatedResponse,
} from "@/types/api.types";

export function useCatalogo(search = "", page = 1, ordering?: string) {
  return useQuery({
    queryKey: ["catalogo", search, page, ordering],

    queryFn: async ({ signal }) => {
      const { data } = await api.get<
        PaginatedResponse<CatalogoItem>
      >(ENDPOINTS.CRM.CATALOGO, {
        signal,
        params: {
          page,
          search,
          ordering,
        },
      });

      return data;
    },
  });
}