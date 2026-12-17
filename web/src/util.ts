type Hijo = Node | string | null | false;

/** Crea un elemento. El texto siempre entra como texto, nunca como HTML. */
export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  atributos: Record<string, string> = {},
  ...hijos: Hijo[]
): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  e.append(...hijos.filter((h): h is Node | string => h !== null && h !== false));
  return e;
}

export const buscar = (id: string): HTMLElement => {
  const e = document.getElementById(id);
  if (!e) throw new Error(`Falta #${id}`);
  return e;
};

const fmtDia = new Intl.DateTimeFormat("es-MX", { weekday: "long", day: "numeric", month: "long" });
const fmtHora = new Intl.DateTimeFormat("es-MX", { hour: "2-digit", minute: "2-digit", hour12: false });

export const dia = (iso: string): string => {
  const s = fmtDia.format(new Date(iso));
  return s.charAt(0).toUpperCase() + s.slice(1);
};
export const hora = (iso: string): string => fmtHora.format(new Date(iso));
export const pct = (p: number): string => `${Math.round(p * 100)}%`;
export const pct1 = (p: number): string => `${(p * 100).toFixed(1)}%`;
export const signo = (n: number, dec = 0): string =>
  `${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n).toFixed(dec)}`;
export const empezo = (iso: string): boolean => Date.now() >= Date.parse(iso);
export const mensaje = (e: unknown): string => (e instanceof Error ? e.message : String(e));

/** Acepta "−112", "+104" y coma decimal; devuelve null si está vacío o no es número. */
export function leerNumero(texto: string): number | null {
  const limpio = texto.trim().replace(/[−–]/g, "-").replace(",", ".");
  return /^[+-]?\d+(\.\d+)?$/.test(limpio) ? Number(limpio) : null;
}
