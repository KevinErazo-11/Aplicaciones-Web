import { isAxiosError } from "axios";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import api from "@/api/axios";
import type { LoginForm } from "@/types/api.types";

interface User {
  id: number;
  username: string;
  permissions: string[];
  puede_administrar: boolean;
  grupos?: string[];
}

const authKey = ["session"];

export function useAuthUser() {
  return useQuery({
    queryKey: authKey,
    queryFn: async () => {
      try {
        return (await api.get<User>("/auth/me/")).data;
      } catch (error) {
        if (isAxiosError(error) && error.response?.status === 401) return null;
        throw error;
      }
    },
    retry: false,
    refetchOnWindowFocus: true,
  });
}

export function usePermission(permission: string) {
  const { data } = useAuthUser();
  return data?.permissions.includes(`crm.${permission}`) ?? false;
}

export function useAuth() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  async function login(credentials: LoginForm, destinoAdministracion = false) {
    await api.get("/auth/csrf/");
    const { data } = await api.post<User>("/auth/session/login/", credentials);
    queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== authKey[0] });
    queryClient.setQueryData(authKey, data);
    if (destinoAdministracion && data.puede_administrar) {
      window.location.replace("/admin/");
    } else {
      navigate("/", { replace: true });
    }
  }

  async function logout() {
    await api.post("/auth/session/logout/");
    await queryClient.cancelQueries();
    queryClient.setQueryData(authKey, null);
    queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== authKey[0] });
    navigate("/login", { replace: true });
  }

  return { login, logout };
}
