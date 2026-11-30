// ==============================================================================
// MD Marketing & Diseño — src/features/crm/clientes/ClienteModal.tsx
//
// Modal reutilizable para creación y edición de clientes.
//
// Responsabilidades:
// - Mostrar formulario de cliente.
// - Crear nuevos clientes.
// - Editar clientes existentes.
// - Mostrar errores devueltos por la API.
// - Gestionar estados de carga.
//
// Flujo:
//
// ClientesPage
//      │
//      ▼
// ClienteModal
//      │
//      ▼
// ClienteForm
//      │
//      ▼
// useCreateCliente / useUpdateCliente
//      │
//      ▼
// Django REST API
//
// Notas:
// - Si recibe un cliente, entra en modo edición.
// - Si no recibe cliente, entra en modo creación.
// - Los errores del backend se muestran dentro del formulario.
// ==============================================================================


import { useQuery } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import api from "@/api/axios";
import { ENDPOINTS } from "@/api/endpoints";
import { ErrorNotice } from "@/components/Workflow";
import ClienteForm from "./ClienteForm";
import { useEffect, useState } from "react";
import { useCreateCliente } from "./useCreateCliente";
import { useUpdateCliente } from "./useUpdateCliente";

import type {
  Cliente, ClienteList,
  ClienteForm as ClienteFormData,
} from "@/types/api.types";

interface ClienteModalProps {
  open: boolean;
  onClose: () => void;
  cliente?: ClienteList | null;
}

export default function ClienteModal({
  open,
  onClose,
  cliente = null,
}: ClienteModalProps) {
  const createMutation = useCreateCliente();
  const updateMutation = useUpdateCliente();

  const [error, setError] = useState<string | null>(null);

  const detail = useQuery({
    queryKey: ["cliente", cliente?.id],
    queryFn: async ({ signal }) => (await api.get<Cliente>(ENDPOINTS.CRM.CLIENTE(cliente!.id), { signal })).data,
    enabled: open && Boolean(cliente),
  });

  useEffect(() => {
    if (!open) setError(null);
  }, [open]);

  if (!open) return null;

  const isEditing = !!cliente;

  const handleSubmit = async (
    data: ClienteFormData
  ) => {
    setError(null);
    try {
      if (isEditing && cliente) {
        await updateMutation.mutateAsync({
          id: cliente.id,
          data,
        });
      } else {
        await createMutation.mutateAsync(data);
      }

      onClose();
    } catch (err: unknown) {
      const body: unknown = isAxiosError(err) ? err.response?.data : null;
      const first = body && typeof body === "object"
        ? Object.values(body).flat().find((value): value is string => typeof value === "string")
        : undefined;
      setError(first || "No se pudo guardar el cliente.");
    }
  };

  const loading =
    createMutation.isPending ||
    updateMutation.isPending;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-3xl p-6 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold">
            {isEditing
              ? "Editar Cliente"
              : "Nuevo Cliente"}
          </h2>

          <button
            onClick={onClose}
            className="text-gray-500 hover:text-gray-800"
          >
            ✕
          </button>
        </div>

        <ErrorNotice error={detail.error} />
        {cliente && detail.isPending && <p className="text-sm">Cargando cliente…</p>}
        {(!cliente || detail.data) && <ClienteForm
            initialData={detail.data}
            loading={loading}
            error={error}
            onSubmit={handleSubmit}
        />}
      </div>
    </div>
  );
}