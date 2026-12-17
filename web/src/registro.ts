import type { LineaGuardada, Registro, Resumen } from "../../contratos/registro";
import { api } from "./api";
import { buscar, dia, el, empezo, hora, mensaje, pct, signo } from "./util";

export function pintarRegistro(r: Registro, alCambiar: () => Promise<void>): void {
  buscar("resumen").replaceChildren(...resumen(r.resumen, r.lineas.length));
  buscar("lineas").replaceChildren(
    ...(r.lineas.length ? [tabla(r.lineas, alCambiar)] : []),
  );
}

function resumen(r: Resumen, guardadas: number): HTMLElement[] {
  const avance = el(
    "div",
    { class: "avance" },
    el("progress", { max: String(r.meta), value: String(Math.min(r.cerradas, r.meta)), "aria-label": "Líneas con resultado" }),
    el("p", {}, `${r.cerradas} de ${r.meta} líneas con resultado. ` +
      (r.cerradas < r.meta ? "Antes de llegar ahí, un buen o mal resultado puede ser suerte." : "Ya son suficientes para empezar a sacar conclusiones.")),
  );
  if (!guardadas) {
    return [avance, el("p", {}, "Aún no guardas líneas. Ve a Jornada, abre un quarterback y captura lo que ofrece tu casa.")];
  }
  const dato = (titulo: string, valor: string, nota: string): HTMLElement =>
    el("div", {}, el("dt", {}, titulo), el("dd", {}, el("strong", {}, valor), el("span", {}, nota)));
  const { brierModelo: mo, brierMercado: me, simuladas: s, movimiento: mv } = r;
  return [
    avance,
    el(
      "dl",
      {},
      dato(
        "Quién atina más",
        mo === null || me === null ? "Sin resultados" : Math.abs(mo - me) < 0.0005 ? "Empate" : mo < me ? "El modelo" : "El mercado",
        mo === null || me === null
          ? "Aparece cuando termine un partido."
          : `Error del modelo ${mo.toFixed(3)}, del mercado ${me.toFixed(3)}. Menos es mejor.`,
      ),
      dato(
        "Apuestas en papel",
        s.total ? `${signo(s.unidades, 1)} unidades` : "Sin resultados",
        s.total ? `${s.ganadas} de ${s.total} ganadas, con 1 unidad cada una.` : "Simula 1 unidad al lado que prefiere el modelo.",
      ),
      dato(
        "Movimiento de la línea",
        mv.yardas === null ? "Sin datos" : `${signo(mv.yardas, 1)} yardas`,
        mv.yardas === null
          ? "Guarda la misma línea dos veces: al verla y cerca del inicio."
          : `Promedio de ${mv.total}. Positivo: el mercado se acercó al modelo.`,
      ),
    ),
  ];
}

function tabla(lineas: LineaGuardada[], alCambiar: () => Promise<void>): HTMLElement {
  const columnas = ["Quarterback", "Línea", "Momios", "Modelo", "Resultado", ""];
  return el(
    "table",
    {},
    el("thead", {}, el("tr", {}, ...columnas.map((c) => (c ? el("th", { scope: "col" }, c) : el("td"))))),
    el("tbody", {}, ...lineas.map((l) => renglon(l, alCambiar))),
  );
}

function renglon(l: LineaGuardada, alCambiar: () => Promise<void>): HTMLElement {
  const accion = el("td", {});
  if (!empezo(l.inicio)) {
    const b = el("button", { type: "button", class: "texto", "aria-label": `Borrar la línea ${l.linea} de ${l.qb}` }, "Borrar");
    b.addEventListener("click", async () => {
      b.disabled = true;
      try {
        await api.borrar(l.id);
        await alCambiar();
      } catch (e) {
        accion.replaceChildren(el("span", { class: "error", role: "alert" }, mensaje(e)));
      }
    });
    accion.append(b);
  }
  const lado = l.lado === "mas" ? `Más, ${pct(l.probMas)}` : l.lado === "menos" ? `Menos, ${pct(1 - l.probMas)}` : "Ningún lado";
  return el(
    "tr",
    {},
    el(
      "th",
      { scope: "row" },
      l.qb,
      el("small", {}, `Semana ${l.semana}, ${l.equipo} y ${l.rival}`),
    ),
    el("td", { "data-col": "Línea" }, String(l.linea), el("small", {}, l.casa)),
    el("td", { "data-col": "Momios" }, `${signo(l.momioMas)} / ${signo(l.momioMenos)}`, el("small", {}, `${dia(l.capturada)}, ${hora(l.capturada)}`)),
    el("td", { "data-col": "Modelo" }, lado, el("small", {}, l.primera ? `Esperaba ${Math.round(l.yardasEsperadas)}` : "Solo mide movimiento")),
    el("td", { "data-col": "Resultado" }, ...desenlace(l)),
    accion,
  );
}

function desenlace(l: LineaGuardada): (string | HTMLElement)[] {
  if (l.estado === "anulada") return ["Anulada", el("small", {}, "No lanzó pases")];
  if (l.yardas === null) return [empezo(l.inicio) ? "Falta actualizar" : "Pendiente"];
  const paso = l.yardas > l.linea ? "mas" : "menos";
  const nota = l.lado === null ? "Sin lado" : paso === l.lado ? "El modelo acertó" : "El modelo falló";
  return [`${l.yardas} yardas`, el("small", {}, nota)];
}
