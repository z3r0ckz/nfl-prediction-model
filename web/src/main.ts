import type { Jornada } from "../../contratos/registro";
import { api } from "./api";
import { pintarJornada } from "./jornada";
import { pintarRegistro } from "./registro";
import { buscar, dia, hora, mensaje } from "./util";

const VISTAS = ["jornada", "registro"] as const;
let jornada: Jornada | null = null;

function avisar(texto: string, error = false): void {
  const a = buscar("aviso");
  a.textContent = texto;
  a.classList.toggle("error", error);
}

function mostrarVista(): void {
  const actual = location.hash === "#registro" ? "registro" : "jornada";
  for (const v of VISTAS) {
    buscar(`vista-${v}`).hidden = v !== actual;
    const enlace = buscar(`ir-${v}`);
    if (v === actual) enlace.setAttribute("aria-current", "page");
    else enlace.removeAttribute("aria-current");
  }
}

/** Vuelve a pedir el registro y repinta, sin perder el quarterback abierto. */
async function refrescar(): Promise<void> {
  const r = await api.registro();
  pintarRegistro(r, async () => {
    await refrescar();
    avisar("Línea borrada.");
  });
  if (!jornada) return;
  const abiertos = [...document.querySelectorAll<HTMLDetailsElement>("details[open]")].map((d) => d.dataset.qb);
  pintarJornada(jornada, r.lineas, async () => {
    await refrescar();
    avisar("Línea guardada.");
  });
  for (const d of document.querySelectorAll<HTMLDetailsElement>("details")) d.open = abiertos.includes(d.dataset.qb);
}

async function cargar(): Promise<void> {
  jornada = null;
  let falla: unknown = null;
  try {
    jornada = await api.jornada();
    const fecha = buscar("fecha-datos");
    fecha.textContent = `Pronósticos calculados el ${dia(jornada.generado).toLowerCase()}, ${hora(jornada.generado)}.`;
  } catch (e) {
    falla = e; // sin jornada (por ejemplo, fuera de temporada) el registro sigue sirviendo
  }
  await refrescar();
  if (falla) throw falla;
}

const boton = buscar("actualizar") as HTMLButtonElement;
boton.addEventListener("click", async () => {
  boton.disabled = true;
  avisar("Actualizando datos. Tarda unos segundos.");
  try {
    await api.actualizar();
    await cargar();
    avisar("Datos actualizados.");
  } catch (e) {
    avisar(mensaje(e), true);
  } finally {
    boton.disabled = false;
  }
});

window.addEventListener("hashchange", () => {
  avisar("");
  mostrarVista();
});
mostrarVista();
cargar().catch((e: unknown) => avisar(mensaje(e), true));
