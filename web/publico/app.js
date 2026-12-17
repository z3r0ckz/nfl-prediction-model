"use strict";
(() => {
  // src/api.ts
  async function pedir(ruta, opciones) {
    let r;
    try {
      r = await fetch(ruta, opciones);
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") throw e;
      throw new Error("No hay conexi\xF3n con el servidor. Revisa que siga abierto en PowerShell.");
    }
    const datos = await r.json();
    if (!r.ok) throw new Error(datos.error);
    return datos;
  }
  var api = {
    jornada: () => pedir("/api/jornada"),
    registro: () => pedir("/api/registro"),
    calculo: (l, signal) => pedir(
      `/api/calculo?${new URLSearchParams(Object.entries(l).map(([k, v]) => [k, String(v)]))}`,
      { signal }
    ),
    guardar: (l) => pedir("/api/lineas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(l)
    }),
    borrar: (id) => pedir(`/api/lineas/${id}`, { method: "DELETE" }),
    actualizar: () => pedir("/api/actualizar", { method: "POST" })
  };

  // src/util.ts
  function el(tag, atributos = {}, ...hijos) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
    e.append(...hijos.filter((h) => h !== null && h !== false));
    return e;
  }
  var buscar = (id) => {
    const e = document.getElementById(id);
    if (!e) throw new Error(`Falta #${id}`);
    return e;
  };
  var fmtDia = new Intl.DateTimeFormat("es-MX", { weekday: "long", day: "numeric", month: "long" });
  var fmtHora = new Intl.DateTimeFormat("es-MX", { hour: "2-digit", minute: "2-digit", hour12: false });
  var dia = (iso) => {
    const s = fmtDia.format(new Date(iso));
    return s.charAt(0).toUpperCase() + s.slice(1);
  };
  var hora = (iso) => fmtHora.format(new Date(iso));
  var pct = (p) => `${Math.round(p * 100)}%`;
  var pct1 = (p) => `${(p * 100).toFixed(1)}%`;
  var signo = (n, dec = 0) => `${n > 0 ? "+" : n < 0 ? "\u2212" : ""}${Math.abs(n).toFixed(dec)}`;
  var empezo = (iso) => Date.now() >= Date.parse(iso);
  var mensaje = (e) => e instanceof Error ? e.message : String(e);
  function leerNumero(texto) {
    const limpio = texto.trim().replace(/[−–]/g, "-").replace(",", ".");
    return /^[+-]?\d+(\.\d+)?$/.test(limpio) ? Number(limpio) : null;
  }

  // src/jornada.ts
  var MAXIMO = 450;
  var x = (yardas) => `${Math.min(Math.max(yardas, 0), MAXIMO) / MAXIMO * 100}%`;
  var casa = "Playdoit";
  function pintarJornada(j, lineas, alGuardar) {
    buscar("titulo-jornada").textContent = `Semana ${j.semana}`;
    const orden = [...j.pronosticos].sort(
      (a, b) => a.inicio.localeCompare(b.inicio) || a.partidoId.localeCompare(b.partidoId) || Number(a.local) - Number(b.local)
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
  function escala() {
    const marcas = [];
    for (let y = 50; y < MAXIMO; y += 50) marcas.push(el("span", { style: `left:${x(y)}` }, String(y)));
    return el("div", { class: "escala", "aria-hidden": "true" }, el("div", {}, ...marcas));
  }
  function fila(p, lineas, alGuardar) {
    const [bajo, alto] = p.rango80;
    const cerrado = empezo(p.inicio);
    const franja = el(
      "span",
      { class: "yardas", "aria-hidden": "true" },
      el("span", { class: "rango", style: `left:${x(bajo)};right:calc(100% - ${x(alto)})` }),
      el("span", { class: "centro", style: `left:${x(p.yardasEsperadas)}` }, Math.round(p.yardasEsperadas).toString())
    );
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
          el("span", {}, `${p.equipo} ${p.local ? "contra" : "en"} ${p.rival}, ${cerrado ? "ya empez\xF3" : hora(p.inicio)}`)
        ),
        el(
          "span",
          { class: "oculto" },
          `${Math.round(p.yardasEsperadas)} yardas esperadas, rango probable de ${Math.round(bajo)} a ${Math.round(alto)}.` + (vigente ? ` L\xEDnea guardada: ${vigente.linea}.` : "")
        ),
        franja
      ),
      panel
    );
    detalle.addEventListener("toggle", () => {
      if (detalle.open && !panel.hasChildNodes()) panel.append(...contenido(p, lineas, franja, alGuardar));
    });
    return detalle;
  }
  var marca = (linea) => el("span", { class: "linea", style: `left:${x(linea)}` });
  function campoTexto(nombre, etiqueta, valor, modo, ejemplo = "") {
    return el(
      "label",
      {},
      etiqueta,
      el("input", { name: nombre, value: valor, inputmode: modo, placeholder: ejemplo, autocomplete: "off", required: "" })
    );
  }
  function contenido(p, lineas, franja, alGuardar) {
    const rango = el(
      "p",
      {},
      `El modelo espera ${Math.round(p.yardasEsperadas)} yardas. En 8 de cada 10 casos quedar\xEDa entre ${Math.round(p.rango80[0])} y ${Math.round(p.rango80[1])}.` + (p.partidosPrevios < 8 ? ` Ojo: solo tiene ${p.partidosPrevios} partidos previos como titular.` : "")
    );
    if (empezo(p.inicio)) {
      return [rango, el("p", {}, "El partido ya empez\xF3, as\xED que no se pueden guardar m\xE1s l\xEDneas.")];
    }
    const boton2 = el("button", { type: "submit" }, "Guardar l\xEDnea");
    const salida = el("div", { class: "calculo", "aria-live": "polite" });
    const aviso = el("p", { class: "error", role: "alert" });
    const form = el(
      "form",
      { novalidate: "" },
      campoTexto("linea", "L\xEDnea", "", "decimal", "263.5"),
      campoTexto("momioMas", "Momio de m\xE1s", "", "text", "-110"),
      campoTexto("momioMenos", "Momio de menos", "", "text", "-110"),
      campoTexto("casa", "Casa", casa, "text"),
      boton2
    );
    const leer = () => {
      const d = new FormData(form);
      const [linea, momioMas, momioMenos] = ["linea", "momioMas", "momioMenos"].map(
        (k) => leerNumero(String(d.get(k)))
      );
      if (linea == null || momioMas == null || momioMenos == null) return null;
      return { partidoId: p.partidoId, qbId: p.qbId, linea, momioMas, momioMenos };
    };
    let espera;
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
        aviso.textContent = "Completa la l\xEDnea y los dos momios con n\xFAmeros.";
        return;
      }
      casa = String(new FormData(form).get("casa")).trim();
      boton2.disabled = true;
      try {
        await api.guardar({ ...l, casa });
        await alGuardar();
      } catch (e) {
        aviso.textContent = mensaje(e);
      } finally {
        boton2.disabled = false;
      }
    });
    const previas = lineas.length > 0 && el("p", {}, `Ya guardaste ${lineas.map((l) => `${l.linea} en ${l.casa} (${dia(l.capturada).toLowerCase()}, ${hora(l.capturada)})`).join("; ")}. Guarda otra cerca del inicio para ver si la l\xEDnea se movi\xF3.`);
    return previas ? [rango, previas, form, aviso, salida] : [rango, form, aviso, salida];
  }
  function resultado(c, l) {
    const renglon2 = (nombre, prob, tablas, mercado) => el(
      "tr",
      {},
      el("th", { scope: "row" }, nombre),
      el("td", {}, pct1(prob)),
      el("td", {}, pct1(mercado)),
      el("td", {}, pct1(tablas))
    );
    return [
      el(
        "table",
        {},
        el(
          "thead",
          {},
          el("tr", {}, el("td"), ...["Modelo", "Mercado", "Para salir tablas"].map((t) => el("th", { scope: "col" }, t)))
        ),
        el(
          "tbody",
          {},
          renglon2(`M\xE1s de ${l.linea}`, c.probMas, c.tablasMas, c.mercadoMas),
          renglon2(`Menos de ${l.linea}`, c.probMenos, c.tablasMenos, 1 - c.mercadoMas)
        )
      ),
      el(
        "p",
        {},
        c.lado ? `El modelo ve mejor el lado de ${c.lado === "mas" ? "m\xE1s" : "menos"}. Todav\xEDa no est\xE1 probado que le gane al mercado, y no sabe de lesiones.` : "Ning\xFAn lado paga lo que pide el modelo.",
        ` La casa cobra ${pct(c.margen)} de margen entre los dos lados.`
      )
    ];
  }

  // src/registro.ts
  function pintarRegistro(r, alCambiar) {
    buscar("resumen").replaceChildren(...resumen(r.resumen, r.lineas.length));
    buscar("lineas").replaceChildren(
      ...r.lineas.length ? [tabla(r.lineas, alCambiar)] : []
    );
  }
  function resumen(r, guardadas) {
    const avance = el(
      "div",
      { class: "avance" },
      el("progress", { max: String(r.meta), value: String(Math.min(r.cerradas, r.meta)), "aria-label": "L\xEDneas con resultado" }),
      el("p", {}, `${r.cerradas} de ${r.meta} l\xEDneas con resultado. ` + (r.cerradas < r.meta ? "Antes de llegar ah\xED, un buen o mal resultado puede ser suerte." : "Ya son suficientes para empezar a sacar conclusiones."))
    );
    if (!guardadas) {
      return [avance, el("p", {}, "A\xFAn no guardas l\xEDneas. Ve a Jornada, abre un quarterback y captura lo que ofrece tu casa.")];
    }
    const dato = (titulo, valor, nota) => el("div", {}, el("dt", {}, titulo), el("dd", {}, el("strong", {}, valor), el("span", {}, nota)));
    const { brierModelo: mo, brierMercado: me, simuladas: s, movimiento: mv } = r;
    return [
      avance,
      el(
        "dl",
        {},
        dato(
          "Qui\xE9n atina m\xE1s",
          mo === null || me === null ? "Sin resultados" : Math.abs(mo - me) < 5e-4 ? "Empate" : mo < me ? "El modelo" : "El mercado",
          mo === null || me === null ? "Aparece cuando termine un partido." : `Error del modelo ${mo.toFixed(3)}, del mercado ${me.toFixed(3)}. Menos es mejor.`
        ),
        dato(
          "Apuestas en papel",
          s.total ? `${signo(s.unidades, 1)} unidades` : "Sin resultados",
          s.total ? `${s.ganadas} de ${s.total} ganadas, con 1 unidad cada una.` : "Simula 1 unidad al lado que prefiere el modelo."
        ),
        dato(
          "Movimiento de la l\xEDnea",
          mv.yardas === null ? "Sin datos" : `${signo(mv.yardas, 1)} yardas`,
          mv.yardas === null ? "Guarda la misma l\xEDnea dos veces: al verla y cerca del inicio." : `Promedio de ${mv.total}. Positivo: el mercado se acerc\xF3 al modelo.`
        )
      )
    ];
  }
  function tabla(lineas, alCambiar) {
    const columnas = ["Quarterback", "L\xEDnea", "Momios", "Modelo", "Resultado", ""];
    return el(
      "table",
      {},
      el("thead", {}, el("tr", {}, ...columnas.map((c) => c ? el("th", { scope: "col" }, c) : el("td")))),
      el("tbody", {}, ...lineas.map((l) => renglon(l, alCambiar)))
    );
  }
  function renglon(l, alCambiar) {
    const accion = el("td", {});
    if (!empezo(l.inicio)) {
      const b = el("button", { type: "button", class: "texto", "aria-label": `Borrar la l\xEDnea ${l.linea} de ${l.qb}` }, "Borrar");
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
    const lado = l.lado === "mas" ? `M\xE1s, ${pct(l.probMas)}` : l.lado === "menos" ? `Menos, ${pct(1 - l.probMas)}` : "Ning\xFAn lado";
    return el(
      "tr",
      {},
      el(
        "th",
        { scope: "row" },
        l.qb,
        el("small", {}, `Semana ${l.semana}, ${l.equipo} y ${l.rival}`)
      ),
      el("td", { "data-col": "L\xEDnea" }, String(l.linea), el("small", {}, l.casa)),
      el("td", { "data-col": "Momios" }, `${signo(l.momioMas)} / ${signo(l.momioMenos)}`, el("small", {}, `${dia(l.capturada)}, ${hora(l.capturada)}`)),
      el("td", { "data-col": "Modelo" }, lado, el("small", {}, l.primera ? `Esperaba ${Math.round(l.yardasEsperadas)}` : "Solo mide movimiento")),
      el("td", { "data-col": "Resultado" }, ...desenlace(l)),
      accion
    );
  }
  function desenlace(l) {
    if (l.estado === "anulada") return ["Anulada", el("small", {}, "No lanz\xF3 pases")];
    if (l.yardas === null) return [empezo(l.inicio) ? "Falta actualizar" : "Pendiente"];
    const paso = l.yardas > l.linea ? "mas" : "menos";
    const nota = l.lado === null ? "Sin lado" : paso === l.lado ? "El modelo acert\xF3" : "El modelo fall\xF3";
    return [`${l.yardas} yardas`, el("small", {}, nota)];
  }

  // src/main.ts
  var VISTAS = ["jornada", "registro"];
  var jornada = null;
  function avisar(texto, error = false) {
    const a = buscar("aviso");
    a.textContent = texto;
    a.classList.toggle("error", error);
  }
  function mostrarVista() {
    const actual = location.hash === "#registro" ? "registro" : "jornada";
    for (const v of VISTAS) {
      buscar(`vista-${v}`).hidden = v !== actual;
      const enlace = buscar(`ir-${v}`);
      if (v === actual) enlace.setAttribute("aria-current", "page");
      else enlace.removeAttribute("aria-current");
    }
  }
  async function refrescar() {
    const r = await api.registro();
    pintarRegistro(r, async () => {
      await refrescar();
      avisar("L\xEDnea borrada.");
    });
    if (!jornada) return;
    const abiertos = [...document.querySelectorAll("details[open]")].map((d) => d.dataset.qb);
    pintarJornada(jornada, r.lineas, async () => {
      await refrescar();
      avisar("L\xEDnea guardada.");
    });
    for (const d of document.querySelectorAll("details")) d.open = abiertos.includes(d.dataset.qb);
  }
  async function cargar() {
    jornada = null;
    let falla = null;
    try {
      jornada = await api.jornada();
      const fecha = buscar("fecha-datos");
      fecha.textContent = `Pron\xF3sticos calculados el ${dia(jornada.generado).toLowerCase()}, ${hora(jornada.generado)}.`;
    } catch (e) {
      falla = e;
    }
    await refrescar();
    if (falla) throw falla;
  }
  var boton = buscar("actualizar");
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
  cargar().catch((e) => avisar(mensaje(e), true));
})();
