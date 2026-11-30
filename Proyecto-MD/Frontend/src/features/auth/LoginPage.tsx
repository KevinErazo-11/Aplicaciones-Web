import { isAxiosError } from "axios";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowRight, Eye, EyeOff, LockKeyhole, UserRound } from "lucide-react";
import { useAuth, useAuthUser } from "@/hooks/useAuth";
import BrandMark from "@/components/BrandMark";

export default function LoginPage() {
  const { login } = useAuth();
  const { data: sesion } = useAuthUser();
  const [params] = useSearchParams();
  const destinoAdministracion = params.get("acceso") === "administracion";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login({ username, password }, destinoAdministracion);
    } catch (requestError) {
      const code = isAxiosError(requestError) ? requestError.response?.status : undefined;
      const errors: Record<number, string> = {
        401: "Usuario o contraseña incorrectos.",
        403: "Acceso denegado. Recarga la página e intenta de nuevo.",
        429: "Demasiados intentos. Intenta de nuevo en un minuto.",
      };
      setError((code && errors[code]) || "El servicio no está disponible. Intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }

  return <main className="login-shell">
    <div className="login-brand">
      <div className="login-brand-content">
        <BrandMark />
        <div>
          <p className="login-wordmark">Marketing & Diseño</p>
          <p className="login-city">Ibarra, Ecuador</p>
        </div>
        <div className="brand-swatches" aria-hidden="true"><i /><i /><i /><i /></div>
      </div>
    </div>
    <section className="login-access" aria-labelledby="login-title">
      <div className="login-form-wrap">
        <span className="login-lock"><LockKeyhole size={23} aria-hidden="true" strokeWidth={1.8} /></span>
        <h1 id="login-title" className="login-title">Iniciar sesión</h1>

        <form onSubmit={handleSubmit} className="login-form">
          <div>
            <label htmlFor="username">Usuario</label>
            <div className="login-field">
              <UserRound size={17} aria-hidden="true" />
              <input id="username" autoComplete="username" value={username}
                onChange={(event) => setUsername(event.target.value)} required />
            </div>
          </div>
          <div>
            <label htmlFor="password">Contraseña</label>
            <div className="login-field">
              <LockKeyhole size={17} aria-hidden="true" />
              <input id="password" type={visible ? "text" : "password"} autoComplete="current-password"
                value={password} onChange={(event) => setPassword(event.target.value)} required />
              <button type="button" aria-label="Mostrar contraseña" aria-pressed={visible}
                onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={18} /> : <Eye size={18} />}</button>
            </div>
          </div>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
          <button type="submit" disabled={loading} className="action-primary login-submit">
            {loading ? "Ingresando…" : "Iniciar sesión"}<ArrowRight size={17} aria-hidden="true" />
          </button>
        </form>
        {sesion && <Link to="/" className="dashboard-link mt-4">Volver a mi sesión de trabajo</Link>}
      </div>
    </section>
  </main>;
}
