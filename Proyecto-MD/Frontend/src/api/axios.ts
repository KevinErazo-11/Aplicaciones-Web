import axios from "axios";

const api = axios.create({
  baseURL: "/api/v1",
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
  timeout: 15000,
});

api.interceptors.response.use(undefined, (error) => {
  const url = error.config?.url;
  if (error.response?.status === 401 && !url?.startsWith("/auth/")) {
    window.location.assign("/login");
  }
  return Promise.reject(error);
});

export default api;
