// Lógica de la interfaz. Consulta el estado del servidor y pinta; no decide nada.
"use strict";

const $ = (selector) => document.querySelector(selector);
const PERIODO_ESTADO = 400;   // ms entre consultas del estado
const PERIODO_VIDEO = 100;    // ms entre fotogramas
const PUNTOS_GRAFICA = 60;    // piezas visibles en la gráfica

// Intervalo admisible y valor inicial de cada perturbación.
const NIVELES = {
  gradiente: { min: 0.05, max: 0.3, paso: 0.05, inicial: 0.2 },
  foco: { min: 0.2, max: 1.6, paso: 0.2, inicial: 0.8 },
  desenfoque: { min: 0.4, max: 2, paso: 0.2, inicial: 1.2 },
  ruido: { min: 1, max: 8, paso: 1, inicial: 4 },
};
const NOMBRE_DEFECTO = { aranazo: "Arañazo", mancha: "Mancha", taladro_ausente: "Taladro ausente", rebaba: "Rebaba" };
const ORDEN = { aceptar: ["Aceptar", "bien"], rechazar: ["Rechazar", "critico"], revisar: ["Retener y revisar", "atencion"] };
const DESTINO = { aceptadas: "Bandeja de aceptadas", rechazadas: "Bandeja de rechazo", retenida: "Retenida en la cinta", perdida: "Perdida" };
const CORRECCION = { global: "Global", plano: "Plana", cuadratica: "Cuadrática", homomorfica: "Homomórfica" };

let estado = null;
let marcaDecision = "";
let marcaHistorial = "";
let estudio = null;

const numero = (v, cifras = 2) => (v === null || v === undefined ? "–" : v.toLocaleString("es-ES", { maximumFractionDigits: cifras }));
const porcentaje = (v, cifras = 1) => (v === null || v === undefined ? "–" : `${numero(100 * v, cifras)} %`);
const puntos = (v, cifras = 1) => `${numero(100 * v, cifras)} puntos`;   // diferencia entre proporciones
const nombrePieza = (defecto) => (defecto ? NOMBRE_DEFECTO[defecto] : "Buena");

async function pedir(ruta, cuerpo) {
  const opciones = cuerpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) } : {};
  const respuesta = await fetch(ruta, opciones);
  if (!respuesta.ok) throw new Error((await respuesta.json().catch(() => ({}))).detail || respuesta.statusText);
  return respuesta.status === 204 ? null : respuesta.json();
}

function avisar(texto) {
  const caja = $("#aviso");
  caja.textContent = texto || "";
  caja.hidden = !texto;
}

// ── Estado general ──────────────────────────────────────────────────────
function pintarEstado() {
  const fase = $("#fase");
  const listo = estado.fase === "lista";
  fase.textContent = estado.fase === "error" ? "Error" : !listo ? "Preparando" : estado.en_marcha ? "En marcha" : "En pausa";
  fase.className = `pastilla ${estado.fase === "error" ? "critico" : listo && estado.en_marcha ? "bien" : "atencion"}`;
  avisar(estado.fase === "error" ? `La estación se ha detenido. ${estado.mensaje}` : "");
  $("#carga-texto").textContent = estado.mensaje;
  document.querySelectorAll("[data-accion]").forEach((b) => { b.disabled = !listo; });

  const r = estado.resumen;
  $("#k-piezas").textContent = r.piezas;
  $("#k-correctas").textContent = r.piezas ? porcentaje(r.destino_correcto / r.piezas, 0) : "–";
  $("#k-falsos").textContent = r.buenas_rechazadas;
  $("#k-escapes").textContent = r.defectuosas_aceptadas;
  $("#k-retenidas").textContent = r.retenidas;
  pintarDecision();
  pintarGrafica();
  pintarHistorial();
}

function pintarDecision() {
  const d = estado.ultima;
  $("#sin-decision").hidden = Boolean(d);
  $("#decision").hidden = !d;
  if (!d) { marcaDecision = ""; return; }
  const [texto, clase] = ORDEN[d.orden];
  $("#d-orden").textContent = texto;
  $("#d-orden").className = `pastilla grande ${clase}`;
  $("#d-motivo").textContent = d.motivo;
  $("#d-real").textContent = nombrePieza(d.defecto);
  $("#d-puntuacion").textContent = `${numero(d.puntuacion)} / ${numero(d.umbral)}`;
  $("#d-deriva").textContent = d.umbral_deriva === null ? "Monitor desactivado" : `${numero(d.deriva, 1)} / ${numero(d.umbral_deriva, 1)}`;
  $("#d-latencia").textContent = `${numero(d.latencia_ms, 1)} ms`;
  $("#d-destino").textContent = d.destino ? DESTINO[d.destino] : "En camino…";
  const marca = `${estado.reinicios}-${d.numero}`;
  if (marca !== marcaDecision) {           // las miniaturas solo se recargan con una pieza nueva
    marcaDecision = marca;
    for (const nombre of ["camara", "vista", "mapa"]) {
      const img = $(`#img-${nombre}`);
      img.style.visibility = nombre === "camara" || d.tiene_vista ? "visible" : "hidden";
      img.src = `/api/imagen/${nombre}?p=${marca}`;
    }
  }
}

// ── Gráfica de puntuaciones ─────────────────────────────────────────────
function pintarGrafica() {
  const svg = $("#grafica");
  const datos = estado.historial.filter((h) => h.puntuacion !== null && h.umbral > 0).slice(-PUNTOS_GRAFICA);
  const ancho = 640, alto = 190, izq = 38, der = 8, arriba = 10, abajo = 20;
  // Se representa puntuación/umbral para comparar detectores con escalas distintas.
  const tope = Math.max(2, Math.min(10, ...[Math.max(2, ...datos.map((h) => h.puntuacion / h.umbral))]));
  const y = (v) => arriba + (alto - arriba - abajo) * (1 - Math.min(v, tope) / tope);
  const x = (i) => izq + (ancho - izq - der) * ((i + 0.5) / PUNTOS_GRAFICA);
  const partes = [];
  for (const v of [0, 1, tope]) {
    partes.push(`<line class="${v === 1 ? "umbral" : "eje"}" x1="${izq}" x2="${ancho - der}" y1="${y(v)}" y2="${y(v)}"/>`);
    partes.push(`<text x="${izq - 6}" y="${y(v) + 4}" text-anchor="end">${numero(v, 1)}</text>`);
  }
  partes.push(`<text x="${ancho - der}" y="${alto - 4}" text-anchor="end">piezas recientes →</text>`);
  if (!datos.length) partes.push(`<text x="${ancho / 2}" y="${alto / 2}" text-anchor="middle">Sin piezas todavía</text>`);
  datos.forEach((h, i) => {
    const cx = x(i), cy = y(h.puntuacion / h.umbral);
    const forma = h.defecto
      ? `<rect class="marca mala" x="${cx - 4.5}" y="${cy - 4.5}" width="9" height="9" rx="1.5"/>`
      : `<circle class="marca buena" cx="${cx}" cy="${cy}" r="5"/>`;
    partes.push(`<g data-i="${i}">${forma}<circle cx="${cx}" cy="${cy}" r="9" fill="transparent"/></g>`);
  });
  svg.innerHTML = partes.join("");
  svg.querySelectorAll("g[data-i]").forEach((g) => {
    g.addEventListener("pointerenter", (evento) => {
      const h = datos[Number(g.dataset.i)];
      const caja = $("#emergente");
      caja.textContent = `N.º ${h.numero} · ${nombrePieza(h.defecto)} · ${numero(h.puntuacion / h.umbral)} × umbral`;
      caja.hidden = false;
      const marco = svg.getBoundingClientRect();
      caja.style.left = `${Math.min(evento.clientX - marco.left + 10, marco.width - caja.offsetWidth)}px`;
      caja.style.top = `${Math.max(0, evento.clientY - marco.top - 34)}px`;
    });
    g.addEventListener("pointerleave", () => { $("#emergente").hidden = true; });
  });
}

// ── Historial ───────────────────────────────────────────────────────────
function esError(h) {
  const esperado = h.defecto ? "rechazadas" : "aceptadas";
  return h.destino !== esperado;
}

function fila(celdas) {
  const tr = document.createElement("tr");
  for (const valor of celdas) {
    const td = document.createElement("td");
    td.textContent = valor;                  // textContent: nunca se interpreta como HTML
    tr.appendChild(td);
  }
  return tr;
}

function pintarHistorial(forzar = false) {
  const solo = $("#solo-errores").checked;
  const marca = `${estado.reinicios}-${estado.historial.length}-${estado.historial.at(-1)?.numero}-${solo}`;
  if (!forzar && marca === marcaHistorial) return;
  marcaHistorial = marca;
  const filas = estado.historial.filter((h) => !solo || esError(h)).reverse();
  $("#historial-vacio").hidden = filas.length > 0;
  $("#historial-vacio").textContent = estado.historial.length ? "No hay errores ni piezas retenidas." : "Aún no ha pasado ninguna pieza.";
  $("#tabla-historial").hidden = filas.length === 0;
  const cuerpo = $("#tabla-historial tbody");
  cuerpo.replaceChildren(...filas.map((h) => fila([
    h.numero, nombrePieza(h.defecto), ORDEN[h.orden][0], DESTINO[h.destino],
    `${numero(h.puntuacion)} / ${numero(h.umbral)}`, h.inspector,
    h.perturbacion === "ninguna" ? "–" : `${h.perturbacion} ${numero(h.nivel)}`,
  ])));
}

// ── Ejecuciones guardadas ───────────────────────────────────────────────
function tablaFallos(fallos) {
  const tabla = document.createElement("table");
  const cabecera = tabla.createTHead().insertRow();
  for (const titulo of ["N.º", "Pieza real", "Orden", "Destino", "Semilla", "Inspector", "Perturbación"]) {
    const th = document.createElement("th");
    th.textContent = titulo;
    cabecera.appendChild(th);
  }
  tabla.createTBody().append(...fallos.map((f) => fila([
    f.numero, nombrePieza(f.defecto), ORDEN[f.orden][0], DESTINO[f.destino], f.semilla, f.inspector,
    f.perturbacion === "ninguna" ? "–" : f.perturbacion,
  ])));
  const marco = document.createElement("div");
  marco.className = "desplazable";
  marco.appendChild(tabla);
  return marco;
}

function bloqueEjecucion(e) {
  const r = e.resumen;
  const caja = document.createElement("details");
  caja.className = "ejecucion";
  const titulo = document.createElement("summary");
  const origen = e.origen === "web" ? "Interfaz" : "Línea de órdenes";
  titulo.textContent = `${e.inicio.replace("T", " ")} · ${origen} · ${r.piezas} piezas · `
    + `${r.destino_correcto} bien clasificadas · ${r.buenas_rechazadas} buenas rechazadas · `
    + `${r.defectuosas_aceptadas} defectuosas aceptadas · ${r.retenidas} retenidas`;
  const detalle = document.createElement("p");
  detalle.className = "nota";
  detalle.textContent = `Inspector: ${e.inspectores.join(", ")}. Perturbación: ${e.perturbaciones.join(", ")}.`;
  caja.append(titulo, detalle);
  if (e.fallos.length) caja.appendChild(tablaFallos(e.fallos));
  else {
    const nada = document.createElement("p");
    nada.textContent = "Sin fallos ni piezas retenidas.";
    caja.appendChild(nada);
  }
  return caja;
}

async function cargarEjecuciones() {
  const lista = await pedir("/api/ejecuciones");
  $("#ejecuciones-vacio").hidden = lista.length > 0;
  $("#ejecuciones").replaceChildren(...lista.map(bloqueEjecucion));
}

// ── Estudio ─────────────────────────────────────────────────────────────
const RETENCION_VACIA = 0.5;  // si H4 se cumple reteniendo más de esto, no demuestra utilidad

function veredicto(id, v) {
  if (id === "H4" && v.apoyada && v.buenas_retenidas > RETENCION_VACIA) {
    return ["Cumple el criterio, sin utilidad", "atencion"];
  }
  return v.apoyada ? ["Apoyada", "bien"] : ["No apoyada", "critico"];
}

const HIPOTESIS = {
  H1: ["El estadístico recupera más defectos que el de diferencia", (v) => `+${puntos(v.mejora_recall)} de recall; p ajustado ${v.p_holm.toExponential(1).replace(".", ",")}`],
  H2: ["La corrección cuadrática reduce los falsos rechazos con foco", (v) => `reducción de ${puntos(v.reduccion_falsos_rechazos)} (se exigían 50)`],
  H3: ["El umbral conforme acota los falsos rechazos", (v) => `media ${porcentaje(v.media_observada, 2)}; p95 ${porcentaje(v.p95_remuestreos, 2)} frente a ${porcentaje(v.p95_teorica, 2)}`],
  H4: ["El monitor evita rechazos erróneos con foco", (v) => `rechazadas ${porcentaje(v.buenas_rechazadas_con_monitor)}; retenidas ${porcentaje(v.buenas_retenidas)}`],
  H5: ["Bastan pocas piezas buenas", (v) => `pérdida de ${puntos(v.perdida_recall, 2)} de recall con 50 frente a ${v.comparado_con}`],
};

function pintarCondicion() {
  const tabla = estudio.iluminacion[$("#condicion").value];
  const celda = (p) => `${porcentaje(p.tasa)}  [${numero(100 * p.ic95[0], 1)}; ${numero(100 * p.ic95[1], 1)}]`;
  $("#tabla-condicion tbody").replaceChildren(...Object.entries(tabla).map(([nombre, d]) =>
    fila([CORRECCION[nombre], celda(d.estadistico.falsos_rechazos), celda(d.estadistico.recall)])));
}

function temaOscuro() {
  const elegido = document.documentElement.dataset.tema;
  return elegido ? elegido === "oscuro" : matchMedia("(prefers-color-scheme: dark)").matches;
}

function pintarFiguras() {
  const textos = {
    "e1-detectores": "Comparación de detectores", "e2-iluminacion": "Efecto de la iluminación",
    "e3-cobertura": "Cobertura del umbral", "e4-deriva": "Monitor de deriva",
    "e5-eficiencia": "Eficiencia de datos", pod: "Probabilidad de detección",
  };
  $("#figuras").replaceChildren(...Object.entries(textos).map(([nombre, titulo]) => {
    const caja = document.createElement("figure");
    caja.className = "tarjeta";
    const img = document.createElement("img");
    img.alt = titulo;
    img.src = `/api/figura/${nombre}?oscuro=${temaOscuro()}`;
    img.addEventListener("error", () => { caja.hidden = true; });
    const pie = document.createElement("figcaption");
    pie.textContent = `${titulo} · generada desde los datos del estudio`;
    caja.append(img, pie);
    return caja;
  }));
}

async function cargarEstudio() {
  estudio = await pedir("/api/estudio");
  $("#estudio-vacio").hidden = Boolean(estudio);
  $("#estudio-contenido").hidden = !estudio;
  if (!estudio) return;
  const m = estudio.meta;
  $("#estudio-meta").textContent = `${m.reducido ? "ENSAYO REDUCIDO, no informable. " : ""}Ejecutado el ${m.fecha.replace("T", " a las ")} con ${m.piezas_prueba} piezas de prueba en ${m.configuracion.diseno.replicas} réplicas.`;
  $("#tabla-hipotesis tbody").replaceChildren(...Object.entries(estudio.hipotesis).map(([id, v]) => {
    const tr = fila([id, HIPOTESIS[id][0], "", HIPOTESIS[id][1](v)]);
    const marca = document.createElement("span");
    const [texto, clase] = veredicto(id, v);
    marca.className = `pastilla ${clase}`;
    marca.textContent = texto;
    tr.children[2].appendChild(marca);
    return tr;
  }));
  const selector = $("#condicion");
  const anterior = selector.value;
  selector.replaceChildren(...m.condiciones.map((c) => new Option(c.replace(":", " "), c)));
  if (anterior) selector.value = anterior;
  pintarCondicion();
  pintarFiguras();
}

// ── Controles ───────────────────────────────────────────────────────────
function prepararNivel(perturbacion, valor) {
  const control = $('[name="nivel"]');
  const rango = NIVELES[perturbacion];
  control.disabled = !rango;
  if (rango) Object.assign(control, { min: rango.min, max: rango.max, step: rango.paso, value: valor ?? rango.inicial });
  $("#nivel-valor").textContent = rango ? numero(Number(control.value)) : "–";
}

function rellenarControles(ajustes) {
  const f = $("#controles");
  for (const nombre of ["detector", "correccion", "perturbacion", "defecto_forzado", "velocidad"]) f.elements[nombre].value = ajustes[nombre];
  f.elements.monitor.checked = ajustes.monitor;
  prepararNivel(ajustes.perturbacion, ajustes.nivel);
  $("#velocidad-valor").textContent = `${numero(ajustes.velocidad)}×`;
}

async function enviar(ruta, cuerpo) {
  try {
    estado = await pedir(ruta, cuerpo);
    pintarEstado();
  } catch (error) {
    avisar(`No se pudo aplicar el cambio: ${error.message}`);
  }
}

// ── Pestañas ────────────────────────────────────────────────────────────
const pestanas = () => [...document.querySelectorAll('[role="tab"]')];

// Muestra un panel. El nombre queda en la dirección (#historial) para poder enlazarlo.
function abrirPestana(nombre) {
  const elegida = pestanas().find((p) => p.dataset.panel === nombre) || pestanas()[0];
  const panel = elegida.dataset.panel;
  for (const p of pestanas()) {
    p.setAttribute("aria-selected", String(p === elegida));
    p.tabIndex = p === elegida ? 0 : -1;   // con el tabulador solo se entra en la activa
  }
  document.querySelectorAll(".panel").forEach((caja) => { caja.hidden = caja.id !== panel; });
  history.replaceState(null, "", `#${panel}`);
  if (panel === "estudio") cargarEstudio().catch((e) => avisar(`No se pudo leer el estudio: ${e.message}`));
  if (panel === "historial") cargarEjecuciones().catch((e) => avisar(`No se pudo leer el historial: ${e.message}`));
}

// Clic, y flechas, Inicio y Fin desde el teclado (patrón de pestañas de WAI-ARIA).
function conectarPestanas() {
  pestanas().forEach((pestana, i) => {
    pestana.addEventListener("click", () => abrirPestana(pestana.dataset.panel));
    pestana.addEventListener("keydown", (e) => {
      const total = pestanas().length;
      const destino = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: total - 1 }[e.key];
      if (destino === undefined) return;
      e.preventDefault();
      const otra = pestanas()[(destino + total) % total];
      abrirPestana(otra.dataset.panel);
      otra.focus();
    });
  });
  window.addEventListener("hashchange", () => abrirPestana(location.hash.slice(1)));
}

function conectarControles() {
  document.querySelectorAll("[data-accion]").forEach((b) => b.addEventListener("click", () => enviar("/api/orden", { accion: b.dataset.accion })));
  $("#controles").addEventListener("input", (e) => {
    if (e.target.name === "nivel") $("#nivel-valor").textContent = numero(Number(e.target.value));
    if (e.target.name === "velocidad") $("#velocidad-valor").textContent = `${numero(Number(e.target.value))}×`;
  });
  $("#controles").addEventListener("change", (e) => {
    const { name, type, checked, value } = e.target;
    const cambios = { [name]: type === "checkbox" ? checked : ["nivel", "velocidad"].includes(name) ? Number(value) : value };
    if (name === "perturbacion") {
      prepararNivel(value);
      cambios.nivel = value === "ninguna" ? 0 : Number($('[name="nivel"]').value);
    }
    enviar("/api/ajustes", cambios);
  });
  $("#solo-errores").addEventListener("change", () => estado && pintarHistorial(true));
  $("#condicion").addEventListener("change", pintarCondicion);
  conectarPestanas();
  $("#tema").addEventListener("click", () => {
    document.documentElement.dataset.tema = temaOscuro() ? "claro" : "oscuro";
    try { localStorage.setItem("tema", document.documentElement.dataset.tema); } catch { /* sin almacenamiento */ }
    if (estudio) pintarFiguras();
  });
}

// ── Bucles de actualización ─────────────────────────────────────────────
let controlesRellenos = false;
async function consultar() {
  try {
    estado = await pedir("/api/estado");
    if (!controlesRellenos) { rellenarControles(estado.ajustes); controlesRellenos = true; }
    pintarEstado();
  } catch {
    $("#fase").textContent = "Sin conexión";
    $("#fase").className = "pastilla critico";
    avisar("No hay conexión con el servidor. Comprueba que «python -m inspeccion web» sigue en marcha.");
  }
  setTimeout(consultar, PERIODO_ESTADO);
}

async function fotograma() {
  if (estado?.fase === "lista" && !document.hidden && !$("#directo").hidden) {
    try {
      const respuesta = await fetch("/api/imagen/escena", { cache: "no-store" });
      if (respuesta.status === 200) {
        const img = $("#img-escena");
        const anterior = img.src;
        img.src = URL.createObjectURL(await respuesta.blob());
        img.hidden = false;
        $("#carga").hidden = true;
        if (anterior.startsWith("blob:")) setTimeout(() => URL.revokeObjectURL(anterior), 200);
      }
    } catch { /* consultar() ya informa de la desconexión */ }
  }
  setTimeout(fotograma, PERIODO_VIDEO);
}

try {
  const guardado = localStorage.getItem("tema");
  if (guardado) document.documentElement.dataset.tema = guardado;
} catch { /* sin almacenamiento */ }
conectarControles();
abrirPestana(location.hash.slice(1));
consultar();
fotograma();
