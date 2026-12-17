import type { Pronostico } from "../../contratos/pronosticos";
import type { Calculo, Jornada, LineaGuardada, NuevaLinea } from "../../contratos/registro";
import { api } from "./api";
import { buscar, dia, el, empezo, hora, leerNumero, mensaje, pct, pct1 } from "./util";

const MAXIMO = 450; // yardas que caben en el campo
const x = (yardas: number): string => `${(Math.min(Math.max(yardas, 0), MAXIMO) / MAXIMO) * 100}%`;

let casa = "Playdoit";

export function pintarJornada(j: Jornada, lineas: LineaGuardada[], alGuardar: () => Promise<void>): void {
  buscar("titulo-jornada").textContent = `Semana ${j.semana}`;
  const orden = [...j.pronosticos].sort(
    (a, b) =>
      a.inicio.localeCompare(b.inicio) ||
      a.partidoId.localeCompare(b.partidoId) ||
      Number(a.local) - Number(b.local),
  );
  const campo = buscar("campo");
  campo.replaceChildren(escala());
  let anterior = "";
  for (const p of orden) {
    const d = dia(p.inicio);
    if (d !== anterior) campo.append(el("h3", {}, d));
    anterior = d;
    const propias = lineas.filter((l) => l.partidoId === p.partidoId && l.qbId === p.qbId);
    campo.append(fila(p, propias, alGuardar));
  }
}

function escala(): HTMLElement {
  const marcas = [];
  for (let y = 50; y < MAXIMO; y += 50) marcas.push(el("span", { style: `left:${x(y)}` }, String(y)));
  return el("div", { class: "escala", "aria-hidden": "true" }, el("div", {}, ...marcas));
}

function fila(p: Pronostico, lineas: LineaGuardada[], alGuardar: () => Promise<void>): HTMLElement {
  const [bajo, alto] = p.rango80;
  const cerrado = empezo(p.inicio);
  const franja = el(
    "span",
    { class: "yardas", "aria-hidden": "true" },
    el("span", { class: "rango", style: `left:${x(bajo)};right:calc(100% - ${x(alto)})` }),
    el("span", { class: "centro", style: `left:${x(p.yardasEsperadas)}` }, Math.round(p.yardasEsperadas).toString()),
  );
  // La lista llega de la más nueva a la más vieja: se marca la vigente.
  const vigente = lineas[0];
  if (vigente) franja.append(marca(vigente.linea));

  const panel = el("div", { class: "panel" });
  const detalle = el(
    "details",
    { class: "qb", "data-qb": p.qbId },
    el(
      "summary",
      {},
      el(
        "span",
        { class: "quien" },
        el("strong", {}, p.qb),
        el("span", {}, `${p.equipo} ${p.local ? "contra" : "en"} ${p.rival}, ${cerrado ? "ya empezó" : hora(p.inicio)}`),
      ),
      el(
        "span",
        { class: "oculto" },
        `${Math.round(p.yardasEsperadas)} yardas esperadas, rango probable de ${Math.round(bajo)} a ${Math.round(alto)}.` +
          (vigente ? ` Línea guardada: ${vigente.linea}.` : ""),
      ),
      franja,
    ),
    panel,
  );
  detalle.addEventListener("toggle", () => {
    if (detalle.open && !panel.hasChildNodes()) panel.append(...contenido(p, lineas, franja, alGuardar));
  });
  return detalle;
}

const marca = (linea: number): HTMLElement => el("span", { class: "linea", style: `left:${x(linea)}` });

function campoTexto(nombre: string, etiqueta: string, valor: string, modo: string, ejemplo = ""): HTMLLabelElement {
  return el(
    "label",
    {},
    etiqueta,
    el("input", { name: nombre, value: valor, inputmode: modo, placeholder: ejemplo, autocomplete: "off", required: "" }),
  );
}

function contenido(
  p: Pronostico,
  lineas: LineaGuardada[],
  franja: HTMLElement,
  alGuardar: () => Promise<void>,
): HTMLElement[] {
  const rango = el(
    "p",
    {},
    `El modelo espera ${Math.round(p.yardasEsperadas)} yardas. En 8 de cada 10 casos quedaría entre ` +
      `${Math.round(p.rango80[0])} y ${Math.round(p.rango80[1])}.` +
      (p.partidosPrevios < 8 ? ` Ojo: solo tiene ${p.partidosPrevios} partidos previos como titular.` : ""),
  );
  if (empezo(p.inicio)) {
    return [rango, el("p", {}, "El partido ya empezó, así que no se pueden guardar más líneas.")];
  }

  const boton = el("button", { type: "submit" }, "Guardar línea");
  const salida = el("div", { class: "calculo", "aria-live": "polite" });
  const aviso = el("p", { class: "error", role: "alert" });
  // "text" en los momios: el teclado numérico de iPhone no tiene signo menos.
  const form = el(
    "form",
    { novalidate: "" },
    campoTexto("linea", "Línea", "", "decimal", "263.5"),
    campoTexto("momioMas", "Momio de más", "", "text", "-110"),
    campoTexto("momioMenos", "Momio de menos", "", "text", "-110"),
    campoTexto("casa", "Casa", casa, "text"),
    boton,
  );

  const leer = (): Omit<NuevaLinea, "casa"> | null => {
    const d = new FormData(form);
    const [linea, momioMas, momioMenos] = ["linea", "momioMas", "momioMenos"].map((k) =>
      leerNumero(String(d.get(k))),
    );
    if (linea == null || momioMas == null || momioMenos == null) return null;
    return { partidoId: p.partidoId, qbId: p.qbId, linea, momioMas, momioMenos };
  };

  let espera: number | undefined;
  let peticion = new AbortController();
  form.addEventListener("input", () => {
    clearTimeout(espera);
    peticion.abort();
    aviso.textContent = "";
    const linea = leerNumero(String(new FormData(form).get("linea")));
    franja.querySelector(".linea.borrador")?.remove();
    if (linea !== null) {
      const m = marca(linea);
      m.classList.add("borrador");
      franja.append(m);
    }
    const l = leer();
    if (!l) return salida.replaceChildren();
    espera = window.setTimeout(async () => {
      peticion = new AbortController();
      try {
        salida.replaceChildren(...resultado(await api.calculo(l, peticion.signal), l));
      } catch (e) {
        if (e instanceof DOMException) return;
        salida.replaceChildren();
        aviso.textContent = mensaje(e);
      }
    }, 250);
  });

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const l = leer();
    if (!l) {
      aviso.textContent = "Completa la línea y los dos momios con números.";
      return;
    }
    casa = String(new FormData(form).get("casa")).trim();
    boton.disabled = true;
    try {
      await api.guardar({ ...l, casa });
      await alGuardar();
    } catch (e) {
      aviso.textContent = mensaje(e);
    } finally {
      boton.disabled = false;
    }
  });

  const previas = lineas.length > 0 &&
    el("p", {}, `Ya guardaste ${lineas.map((l) => `${l.linea} en ${l.casa} (${dia(l.capturada).toLowerCase()}, ${hora(l.capturada)})`).join("; ")}. ` +
      "Guarda otra cerca del inicio para ver si la línea se movió.");
  return previas ? [rango, previas, form, aviso, salida] : [rango, form, aviso, salida];
}

function resultado(c: Calculo, l: Omit<NuevaLinea, "casa">): HTMLElement[] {
  const renglon = (nombre: string, prob: number, tablas: number, mercado: number): HTMLElement =>
    el(
      "tr",
      {},
      el("th", { scope: "row" }, nombre),
      el("td", {}, pct1(prob)),
      el("td", {}, pct1(mercado)),
      el("td", {}, pct1(tablas)),
    );
  return [
    el(
      "table",
      {},
      el(
        "thead",
        {},
        el("tr", {}, el("td"), ...["Modelo", "Mercado", "Para salir tablas"].map((t) => el("th", { scope: "col" }, t))),
      ),
      el(
        "tbody",
        {},
        renglon(`Más de ${l.linea}`, c.probMas, c.tablasMas, c.mercadoMas),
        renglon(`Menos de ${l.linea}`, c.probMenos, c.tablasMenos, 1 - c.mercadoMas),
      ),
    ),
    el(
      "p",
      {},
      c.lado
        ? `El modelo ve mejor el lado de ${c.lado === "mas" ? "más" : "menos"}. Todavía no está probado que le gane al mercado, y no sabe de lesiones.`
        : "Ningún lado paga lo que pide el modelo.",
      ` La casa cobra ${pct(c.margen)} de margen entre los dos lados.`,
    ),
  ];
}
