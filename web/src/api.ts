import type { Calculo, ErrorApi, Jornada, NuevaLinea, Registro } from "../../contratos/registro";

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(ruta, opciones);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new Error("No hay conexión con el servidor. Revisa que siga abierto en PowerShell.");
  }
  const datos: unknown = await r.json();
  if (!r.ok) throw new Error((datos as ErrorApi).error);
  return datos as T;
}

export const api = {
  jornada: () => pedir<Jornada>("/api/jornada"),
  registro: () => pedir<Registro>("/api/registro"),
  calculo: (l: Omit<NuevaLinea, "casa">, signal: AbortSignal) =>
    pedir<Calculo>(
      `/api/calculo?${new URLSearchParams(Object.entries(l).map(([k, v]) => [k, String(v)]))}`,
      { signal },
    ),
  guardar: (l: NuevaLinea) =>
    pedir<{ id: number }>("/api/lineas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(l),
    }),
  borrar: (id: number) => pedir<object>(`/api/lineas/${id}`, { method: "DELETE" }),
  actualizar: () => pedir<object>("/api/actualizar", { method: "POST" }),
};
