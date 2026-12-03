/**
 * Motor interactivo del cliente para la plataforma Bóveda Celeste.
 * Renderiza en Canvas HTML5 los datos astronómicos calculados por FastAPI.
 */

const DEG_TO_RAD = Math.PI / 180;
const CARDINALES = [
  { etiqueta: "N", az: 0 },
  { etiqueta: "NE", az: 45 },
  { etiqueta: "E", az: 90 },
  { etiqueta: "SE", az: 135 },
  { etiqueta: "S", az: 180 },
  { etiqueta: "SO", az: 225 },
  { etiqueta: "O", az: 270 },
  { etiqueta: "NO", az: 315 },
];

const estado = {
  cielo: null,
  ciudades: [],
  lat: -34.6037,
  lon: -58.3816,
  fecha: new Date(),
  magMax: 5.5,
  camara: {
    az: 180,
    alt: 90,
    zoom: 1.0,
  },
  capas: {
    constelaciones: true,
    nombresConst: true,
    planetas: true,
    cieloProfundo: true,
    grilla: true,
  },
  seleccionado: null,
  objetosEnPantalla: [],
  simulando: false,
  timerSimulacion: null,
  controladorFetch: null,
  arrastrando: false,
  movioAlArrastrar: false,
  ultimoPuntero: { x: 0, y: 0 },
};

const dom = {
  canvas: document.getElementById("canvas-cielo"),
  sidebar: document.getElementById("panel-controles"),
  selectCiudad: document.getElementById("select-ciudad"),
  inputLat: document.getElementById("input-lat"),
  inputLon: document.getElementById("input-lon"),
  inputFecha: document.getElementById("input-fecha"),
  inputMag: document.getElementById("input-mag"),
  valorMag: document.getElementById("valor-mag"),
  inputBusqueda: document.getElementById("input-busqueda"),
  listaBusqueda: document.getElementById("lista-busqueda"),
  chkConstelaciones: document.getElementById("chk-constelaciones"),
  chkNombresConst: document.getElementById("chk-nombres-const"),
  chkPlanetas: document.getElementById("chk-planetas"),
  chkCieloProfundo: document.getElementById("chk-cielo-profundo"),
  chkGrilla: document.getElementById("chk-grilla"),
  btnAplicarUbicacion: document.getElementById("btn-aplicar-ubicacion"),
  btnMenosHora: document.getElementById("btn-menos-hora"),
  btnAhora: document.getElementById("btn-ahora"),
  btnMasHora: document.getElementById("btn-mas-hora"),
  btnPlay: document.getElementById("btn-play"),
  btnExportarCsv: document.getElementById("btn-exportar-csv"),
  btnExportarJson: document.getElementById("btn-exportar-json"),
  btnAbrirPanel: document.getElementById("btn-abrir-panel"),
  btnCerrarPanel: document.getElementById("btn-cerrar-panel"),
  hudResumen: document.getElementById("hud-resumen"),
  hudCamara: document.getElementById("hud-camara"),
  alertaError: document.getElementById("alerta-error"),
  tarjetaInspector: document.getElementById("tarjeta-inspector"),
  btnCerrarInspector: document.getElementById("btn-cerrar-inspector"),
  inspCategoria: document.getElementById("insp-categoria"),
  inspTitulo: document.getElementById("insp-titulo"),
  inspDatos: document.getElementById("insp-datos"),
  inspDescripcion: document.getElementById("insp-descripcion"),
};

const ctx = dom.canvas.getContext("2d");

/* ---------- Utilidades de fecha y proyección esférica ---------- */

function formatearParaInputLocal(fecha) {
  const pad = (n) => String(n).padStart(2, "0");
  return (
    `${fecha.getFullYear()}-${pad(fecha.getMonth() + 1)}-${pad(fecha.getDate())}` +
    `T${pad(fecha.getHours())}:${pad(fecha.getMinutes())}`
  );
}

function mostrarError(mensaje) {
  if (!mensaje) {
    dom.alertaError.hidden = true;
    return;
  }
  dom.alertaError.textContent = mensaje;
  dom.alertaError.hidden = false;
}

function crearBaseCamara(azDeg, altDeg) {
  const az = azDeg * DEG_TO_RAD;
  const alt = altDeg * DEG_TO_RAD;
  const cosAlt = Math.cos(alt);
  const sinAlt = Math.sin(alt);
  const cosAz = Math.cos(az);
  const sinAz = Math.sin(az);

  return {
    f: [cosAlt * sinAz, cosAlt * cosAz, sinAlt],
    r: [cosAz, -sinAz, 0],
    u: [-sinAz * sinAlt, -cosAz * sinAlt, cosAlt],
  };
}

function proyectarAltAz(altDeg, azDeg, base, cx, cy, escala) {
  const alt = altDeg * DEG_TO_RAD;
  const az = azDeg * DEG_TO_RAD;
  const cosAlt = Math.cos(alt);
  const px = cosAlt * Math.sin(az);
  const py = cosAlt * Math.cos(az);
  const pz = Math.sin(alt);

  const cz = px * base.f[0] + py * base.f[1] + pz * base.f[2];
  if (cz <= -0.82) return null;

  const cxCam = px * base.r[0] + py * base.r[1] + pz * base.r[2];
  const cyCam = px * base.u[0] + py * base.u[1] + pz * base.u[2];
  const factor = 1 / (1 + cz);

  return {
    x: cx + cxCam * factor * escala,
    y: cy - cyCam * factor * escala,
    cz,
  };
}

function colorCieloSegunSol(cielo) {
  const sol = cielo?.cuerpos_solares?.find((c) => c.id === "sun");
  const altSol = sol ? sol.altitud : -20;

  if (altSol >= 6) {
    return { cenit: "#1c3f63", horizonte: "#4c7296", esDia: true };
  }
  if (altSol >= -4) {
    return { cenit: "#111b30", horizonte: "#543b42", esDia: false };
  }
  if (altSol >= -14) {
    return { cenit: "#090d17", horizonte: "#171d29", esDia: false };
  }
  return { cenit: "#06070a", horizonte: "#101218", esDia: false };
}

/* ---------- Comunicación con la API FastAPI ---------- */

function construirParametrosQuery() {
  const params = new URLSearchParams({
    fecha: estado.fecha.toISOString(),
    lat: estado.lat.toFixed(4),
    lon: estado.lon.toFixed(4),
    mag_max: estado.magMax.toFixed(1),
  });
  return params.toString();
}

async function cargarCiudades() {
  try {
    const resp = await fetch("/api/ciudades");
    if (!resp.ok) throw new Error("No se pudieron obtener las ciudades.");
    estado.ciudades = await resp.json();

    dom.selectCiudad.innerHTML = "";
    estado.ciudades.forEach((ciudad) => {
      const opcion = document.createElement("option");
      opcion.value = ciudad.id;
      opcion.textContent = `${ciudad.nombre}, ${ciudad.pais} (${ciudad.zona_horaria})`;
      dom.selectCiudad.appendChild(opcion);
    });
  } catch (error) {
    mostrarError(error.message);
  }
}

async function cargarCielo() {
  if (estado.controladorFetch) {
    estado.controladorFetch.abort();
  }
  estado.controladorFetch = new AbortController();

  try {
    mostrarError("");
    const resp = await fetch(`/api/cielo?${construirParametrosQuery()}`, {
      signal: estado.controladorFetch.signal,
    });
    if (!resp.ok) {
      const detalle = await resp.json().catch(() => ({}));
      throw new Error(detalle.detail || "Error al calcular el cielo.");
    }
    estado.cielo = await resp.json();
    actualizarResumenHud();
    dibujarEscena();
  } catch (error) {
    if (error.name !== "AbortError") {
      mostrarError(error.message);
    }
  }
}

function actualizarResumenHud() {
  if (!estado.cielo) return;
  const planetasVisibles = estado.cielo.cuerpos_solares.filter(
    (c) => c.visible && c.tipo === "planeta"
  ).length;
  dom.hudResumen.textContent =
    `${estado.cielo.total_estrellas} estrellas · ` +
    `${estado.cielo.constelaciones.length} constelaciones · ` +
    `${planetasVisibles} planetas visibles`;
}

function actualizarHudCamara() {
  const vista =
    estado.camara.alt >= 84
      ? "Domo (Cenit)"
      : `Az ${Math.round(estado.camara.az)}° · Alt ${Math.round(estado.camara.alt)}°`;
  dom.hudCamara.textContent = `Vista: ${vista} · Zoom ${estado.camara.zoom.toFixed(1)}x`;
}

/* ---------- Renderizado en Canvas ---------- */

function ajustarTamanoCanvas() {
  const dpr = window.devicePixelRatio || 1;
  const rect = dom.canvas.parentElement.getBoundingClientRect();
  dom.canvas.width = Math.max(1, Math.floor(rect.width * dpr));
  dom.canvas.height = Math.max(1, Math.floor(rect.height * dpr));
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  dibujarEscena();
}

function dibujarFondo(ancho, alto, cx, cy, radioBase) {
  const paleta = colorCieloSegunSol(estado.cielo);
  const grad = ctx.createRadialGradient(cx, cy, radioBase * 0.1, cx, cy, radioBase * 1.4);
  grad.addColorStop(0, paleta.cenit);
  grad.addColorStop(1, paleta.horizonte);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, ancho, alto);
}

function dibujarCirculoAltitud(altDeg, base, cx, cy, escala, estilo, anchoLinea) {
  ctx.beginPath();
  let iniciando = true;
  for (let az = 0; az <= 360; az += 4) {
    const p = proyectarAltAz(altDeg, az, base, cx, cy, escala);
    if (!p) {
      iniciando = true;
      continue;
    }
    if (iniciando) {
      ctx.moveTo(p.x, p.y);
      iniciando = false;
    } else {
      ctx.lineTo(p.x, p.y);
    }
  }
  ctx.strokeStyle = estilo;
  ctx.lineWidth = anchoLinea;
  ctx.stroke();
}

function dibujarGrillaYHorizonte(base, cx, cy, escala) {
  dibujarCirculoAltitud(0, base, cx, cy, escala, "rgba(201, 162, 82, 0.52)", 1.2);

  if (estado.capas.grilla) {
    dibujarCirculoAltitud(30, base, cx, cy, escala, "rgba(234, 229, 218, 0.10)", 0.8);
    dibujarCirculoAltitud(60, base, cx, cy, escala, "rgba(234, 229, 218, 0.10)", 0.8);

    for (let az = 0; az < 360; az += 45) {
      ctx.beginPath();
      let iniciando = true;
      for (let alt = 0; alt <= 90; alt += 5) {
        const p = proyectarAltAz(alt, az, base, cx, cy, escala);
        if (!p) {
          iniciando = true;
          continue;
        }
        if (iniciando) {
          ctx.moveTo(p.x, p.y);
          iniciando = false;
        } else {
          ctx.lineTo(p.x, p.y);
        }
      }
      ctx.strokeStyle = "rgba(234, 229, 218, 0.08)";
      ctx.lineWidth = 0.8;
      ctx.stroke();
    }
  }

  ctx.font = "600 11px 'IBM Plex Mono', monospace";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  CARDINALES.forEach((punto) => {
    const p = proyectarAltAz(-2.4, punto.az, base, cx, cy, escala);
    if (!p) return;
    ctx.fillStyle =
      punto.etiqueta.length === 1 ? "#c9a252" : "rgba(234, 229, 218, 0.48)";
    ctx.fillText(punto.etiqueta, p.x, p.y);
  });
}

function dibujarConstelaciones(base, cx, cy, escala) {
  if (!estado.capas.constelaciones && !estado.capas.nombresConst) return;

  ctx.lineWidth = 0.85;
  estado.cielo.constelaciones.forEach((constelacion) => {
    if (estado.capas.constelaciones) {
      ctx.strokeStyle = "rgba(234, 229, 218, 0.20)";
      ctx.beginPath();
      constelacion.segmentos.forEach((seg) => {
        const p1 = proyectarAltAz(seg.alt_inicio, seg.az_inicio, base, cx, cy, escala);
        const p2 = proyectarAltAz(seg.alt_fin, seg.az_fin, base, cx, cy, escala);
        if (!p1 || !p2) return;
        if (Math.hypot(p1.x - p2.x, p1.y - p2.y) > escala * 1.4) return;
        ctx.moveTo(p1.x, p1.y);
        ctx.lineTo(p2.x, p2.y);
      });
      ctx.stroke();
    }

    if (estado.capas.nombresConst && constelacion.alt_centro >= 2) {
      const centro = proyectarAltAz(
        constelacion.alt_centro,
        constelacion.az_centro,
        base,
        cx,
        cy,
        escala
      );
      if (centro) {
        ctx.font = "italic 12px 'Newsreader', Georgia, serif";
        ctx.fillStyle = "rgba(201, 162, 82, 0.62)";
        ctx.textAlign = "center";
        ctx.fillText(constelacion.nombre, centro.x, centro.y);
      }
    }
  });
}

function dibujarEstrellas(base, cx, cy, escala, ancho, alto) {
  const factorZoom = Math.min(1.5, 0.82 + estado.camara.zoom * 0.18);

  estado.cielo.estrellas.forEach((estrella) => {
    if (estrella.altitud < 0) return;
    const p = proyectarAltAz(estrella.altitud, estrella.azimut, base, cx, cy, escala);
    if (!p || p.x < -10 || p.x > ancho + 10 || p.y < -10 || p.y > alto + 10) {
      return;
    }

    const radio = Math.max(0.7, (3.4 - estrella.magnitud * 0.48) * factorZoom);

    if (estrella.magnitud <= 1.5) {
      const brillo = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, radio * 2.2);
      brillo.addColorStop(0, estrella.color);
      brillo.addColorStop(1, "rgba(255, 255, 255, 0)");
      ctx.save();
      ctx.globalAlpha = 0.55;
      ctx.fillStyle = brillo;
      ctx.beginPath();
      ctx.arc(p.x, p.y, radio * 2.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    ctx.fillStyle = estrella.color;
    ctx.beginPath();
    ctx.arc(p.x, p.y, radio, 0, Math.PI * 2);
    ctx.fill();

    if (estrella.nombre && (estrella.magnitud <= 1.4 || estado.camara.zoom >= 2.0)) {
      ctx.font = "400 10.5px 'IBM Plex Sans', sans-serif";
      ctx.fillStyle = "rgba(234, 229, 218, 0.84)";
      ctx.textAlign = "left";
      ctx.fillText(estrella.nombre, p.x + radio + 5, p.y + 3);
    }

    if (estrella.nombre || estrella.magnitud <= 3.5) {
      estado.objetosEnPantalla.push({
        x: p.x,
        y: p.y,
        radioClick: Math.max(10, radio + 6),
        categoria: "Estrella",
        idUnico: `star-${estrella.hip_id}`,
        titulo: estrella.nombre || `HIP ${estrella.hip_id}`,
        datos: estrella,
      });
    }
  });
}

function dibujarCieloProfundo(base, cx, cy, escala, ancho, alto) {
  if (!estado.capas.cieloProfundo) return;

  estado.cielo.cielo_profundo.forEach((obj) => {
    if (obj.altitud < 0) return;
    const p = proyectarAltAz(obj.altitud, obj.azimut, base, cx, cy, escala);
    if (!p || p.x < -15 || p.x > ancho + 15 || p.y < -15 || p.y > alto + 15) {
      return;
    }

    ctx.save();
    ctx.strokeStyle = "rgba(134, 189, 172, 0.85)";
    ctx.lineWidth = 1.1;
    ctx.setLineDash([2, 2]);
    ctx.beginPath();
    ctx.arc(p.x, p.y, 6.5, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    ctx.font = "500 10px 'IBM Plex Mono', monospace";
    ctx.fillStyle = "#86bdac";
    ctx.textAlign = "left";
    ctx.fillText(obj.codigo, p.x + 9, p.y + 3);

    estado.objetosEnPantalla.push({
      x: p.x,
      y: p.y,
      radioClick: 13,
      categoria: obj.tipo,
      idUnico: `dso-${obj.codigo}`,
      titulo: `${obj.codigo} · ${obj.nombre}`,
      datos: obj,
    });
  });
}

function dibujarCuerposSolares(base, cx, cy, escala, ancho, alto) {
  if (!estado.capas.planetas) return;

  estado.cielo.cuerpos_solares.forEach((cuerpo) => {
    if (!cuerpo.visible) return;
    const p = proyectarAltAz(cuerpo.altitud, cuerpo.azimut, base, cx, cy, escala);
    if (!p || p.x < -20 || p.x > ancho + 20 || p.y < -20 || p.y > alto + 20) {
      return;
    }

    const radio = cuerpo.id === "sun" ? 8 : cuerpo.id === "moon" ? 6.5 : 4.4;

    const halo = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, radio * 2.4);
    halo.addColorStop(0, cuerpo.color);
    halo.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.save();
    ctx.globalAlpha = 0.5;
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(p.x, p.y, radio * 2.4, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    ctx.fillStyle = cuerpo.color;
    ctx.beginPath();
    ctx.arc(p.x, p.y, radio, 0, Math.PI * 2);
    ctx.fill();

    if (cuerpo.id === "saturn") {
      ctx.strokeStyle = "#e6cfa0";
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.ellipse(p.x, p.y, radio * 2.1, radio * 0.65, -0.35, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.font = "600 11px 'IBM Plex Mono', monospace";
    ctx.fillStyle = "#e8d29a";
    ctx.textAlign = "left";
    ctx.fillText(cuerpo.nombre, p.x + radio + 6, p.y + 3);

    estado.objetosEnPantalla.push({
      x: p.x,
      y: p.y,
      radioClick: 15,
      categoria: cuerpo.tipo.toUpperCase(),
      idUnico: `solar-${cuerpo.id}`,
      titulo: cuerpo.nombre,
      datos: cuerpo,
    });
  });
}

function dibujarReticleSeleccion(base, cx, cy, escala) {
  if (!estado.seleccionado) return;
  const d = estado.seleccionado.datos;
  const p = proyectarAltAz(d.altitud, d.azimut, base, cx, cy, escala);
  if (!p) return;

  const r = 13;
  const tick = 5;
  ctx.save();
  ctx.strokeStyle = "#c9a252";
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
  ctx.moveTo(p.x - r - tick, p.y);
  ctx.lineTo(p.x - r + 2, p.y);
  ctx.moveTo(p.x + r - 2, p.y);
  ctx.lineTo(p.x + r + tick, p.y);
  ctx.moveTo(p.x, p.y - r - tick);
  ctx.lineTo(p.x, p.y - r + 2);
  ctx.moveTo(p.x, p.y + r - 2);
  ctx.lineTo(p.x, p.y + r + tick);
  ctx.stroke();
  ctx.restore();
}

function dibujarEscena() {
  const rect = dom.canvas.parentElement.getBoundingClientRect();
  const ancho = rect.width;
  const alto = rect.height;
  const cx = ancho / 2;
  const cy = alto / 2;
  const radioBase = Math.min(ancho, alto) * 0.45;
  const escala = radioBase * estado.camara.zoom;

  dibujarFondo(ancho, alto, cx, cy, radioBase);
  actualizarHudCamara();

  if (!estado.cielo) return;

  estado.objetosEnPantalla = [];
  const base = crearBaseCamara(estado.camara.az, estado.camara.alt);

  dibujarGrillaYHorizonte(base, cx, cy, escala);
  dibujarConstelaciones(base, cx, cy, escala);
  dibujarEstrellas(base, cx, cy, escala, ancho, alto);
  dibujarCieloProfundo(base, cx, cy, escala, ancho, alto);
  dibujarCuerposSolares(base, cx, cy, escala, ancho, alto);
  dibujarReticleSeleccion(base, cx, cy, escala);
}

/* ---------- Inspector y Buscador ---------- */

function abrirInspector(item) {
  estado.seleccionado = item;
  const d = item.datos;
  dom.inspCategoria.textContent = item.categoria;
  dom.inspTitulo.textContent = item.titulo;

  const campos = [
    ["Altitud", `${d.altitud.toFixed(2)}°`],
    ["Azimut", `${d.azimut.toFixed(2)}°`],
    ["Ascensión recta", d.ascension_recta],
    ["Declinación", d.declinacion],
  ];

  if (d.magnitud !== null && d.magnitud !== undefined) {
    campos.push(["Magnitud", String(d.magnitud)]);
  }
  if (d.constelacion) {
    campos.push(["Constelación", d.constelacion]);
  }
  if (d.distancia_ua !== undefined) {
    campos.push(["Distancia", `${d.distancia_ua} UA`]);
  }
  if (d.distancia_al !== undefined) {
    campos.push(["Distancia", `${d.distancia_al.toLocaleString("es-AR")} años luz`]);
  }
  if (d.hip_id !== undefined) {
    campos.push(["Catálogo", `HIP ${d.hip_id}`]);
  }

  dom.inspDatos.innerHTML = campos
    .map(([clave, valor]) => `<div><dt>${clave}</dt><dd>${valor}</dd></div>`)
    .join("");

  if (d.descripcion) {
    dom.inspDescripcion.textContent = d.descripcion;
    dom.inspDescripcion.hidden = false;
  } else {
    dom.inspDescripcion.hidden = true;
  }

  dom.tarjetaInspector.hidden = false;
  dibujarEscena();
}

function cerrarInspector() {
  estado.seleccionado = null;
  dom.tarjetaInspector.hidden = true;
  dibujarEscena();
}

function buscarEnCielo(termino) {
  const q = termino.trim().toLowerCase();
  if (!q || !estado.cielo) {
    dom.listaBusqueda.hidden = true;
    return;
  }

  const resultados = [];

  estado.cielo.cuerpos_solares.forEach((c) => {
    if (c.visible && c.nombre.toLowerCase().includes(q)) {
      resultados.push({
        etiqueta: c.nombre,
        subtipo: "Sistema Solar",
        alt: c.altitud,
        az: c.azimut,
        inspector: { categoria: c.tipo.toUpperCase(), titulo: c.nombre, datos: c },
      });
    }
  });

  estado.cielo.cielo_profundo.forEach((o) => {
    if (
      o.altitud >= 0 &&
      (o.nombre.toLowerCase().includes(q) || o.codigo.toLowerCase().includes(q))
    ) {
      resultados.push({
        etiqueta: `${o.codigo} · ${o.nombre}`,
        subtipo: o.tipo,
        alt: o.altitud,
        az: o.azimut,
        inspector: { categoria: o.tipo, titulo: `${o.codigo} · ${o.nombre}`, datos: o },
      });
    }
  });

  estado.cielo.constelaciones.forEach((con) => {
    if (con.alt_centro >= 0 && con.nombre.toLowerCase().includes(q)) {
      resultados.push({
        etiqueta: con.nombre,
        subtipo: "Constelación",
        alt: con.alt_centro,
        az: con.az_centro,
        inspector: null,
      });
    }
  });

  estado.cielo.estrellas.forEach((e) => {
    if (e.altitud >= 0 && e.nombre && e.nombre.toLowerCase().includes(q)) {
      resultados.push({
        etiqueta: e.nombre,
        subtipo: `Estrella (mag ${e.magnitud})`,
        alt: e.altitud,
        az: e.azimut,
        inspector: { categoria: "Estrella", titulo: e.nombre, datos: e },
      });
    }
  });

  dom.listaBusqueda.innerHTML = "";
  if (resultados.length === 0) {
    const vacio = document.createElement("li");
    vacio.textContent = "Sin astros visibles con ese nombre";
    dom.listaBusqueda.appendChild(vacio);
  } else {
    resultados.slice(0, 10).forEach((res) => {
      const li = document.createElement("li");
      li.innerHTML = `<span>${res.etiqueta}</span><span class="search-tag">${res.subtipo}</span>`;
      li.addEventListener("click", () => {
        estado.camara.az = res.az;
        estado.camara.alt = Math.max(5, Math.min(89, res.alt));
        estado.camara.zoom = Math.max(estado.camara.zoom, 1.8);
        dom.listaBusqueda.hidden = true;
        dom.inputBusqueda.value = "";
        dom.sidebar.classList.remove("open");
        if (res.inspector) {
          abrirInspector(res.inspector);
        } else {
          dibujarEscena();
        }
      });
      dom.listaBusqueda.appendChild(li);
    });
  }

  dom.listaBusqueda.hidden = false;
}

/* ---------- Eventos de usuario ---------- */

function alternarSimulacion() {
  estado.simulando = !estado.simulando;
  dom.btnPlay.textContent = estado.simulando ? "⏸ Pausar" : "▶ Simular";

  if (estado.simulando) {
    estado.timerSimulacion = window.setInterval(() => {
      estado.fecha = new Date(estado.fecha.getTime() + 15 * 60 * 1000);
      dom.inputFecha.value = formatearParaInputLocal(estado.fecha);
      cargarCielo();
    }, 900);
  } else if (estado.timerSimulacion) {
    window.clearInterval(estado.timerSimulacion);
    estado.timerSimulacion = null;
  }
}

function registrarEventos() {
  window.addEventListener("resize", ajustarTamanoCanvas);

  dom.selectCiudad.addEventListener("change", () => {
    const ciudad = estado.ciudades.find((c) => c.id === dom.selectCiudad.value);
    if (!ciudad) return;
    estado.lat = ciudad.latitud;
    estado.lon = ciudad.longitud;
    dom.inputLat.value = ciudad.latitud;
    dom.inputLon.value = ciudad.longitud;
    cargarCielo();
  });

  dom.btnAplicarUbicacion.addEventListener("click", () => {
    const lat = Number.parseFloat(dom.inputLat.value);
    const lon = Number.parseFloat(dom.inputLon.value);
    if (Number.isNaN(lat) || Number.isNaN(lon)) {
      mostrarError("Ingresá valores numéricos válidos de latitud y longitud.");
      return;
    }
    estado.lat = Math.max(-90, Math.min(90, lat));
    estado.lon = Math.max(-180, Math.min(180, lon));
    cargarCielo();
  });

  dom.inputFecha.addEventListener("change", () => {
    if (!dom.inputFecha.value) return;
    estado.fecha = new Date(dom.inputFecha.value);
    cargarCielo();
  });

  dom.btnMenosHora.addEventListener("click", () => {
    estado.fecha = new Date(estado.fecha.getTime() - 3600 * 1000);
    dom.inputFecha.value = formatearParaInputLocal(estado.fecha);
    cargarCielo();
  });

  dom.btnMasHora.addEventListener("click", () => {
    estado.fecha = new Date(estado.fecha.getTime() + 3600 * 1000);
    dom.inputFecha.value = formatearParaInputLocal(estado.fecha);
    cargarCielo();
  });

  dom.btnAhora.addEventListener("click", () => {
    estado.fecha = new Date();
    dom.inputFecha.value = formatearParaInputLocal(estado.fecha);
    cargarCielo();
  });

  dom.btnPlay.addEventListener("click", alternarSimulacion);

  dom.inputMag.addEventListener("input", () => {
    estado.magMax = Number.parseFloat(dom.inputMag.value);
    dom.valorMag.textContent = estado.magMax.toFixed(1);
  });
  dom.inputMag.addEventListener("change", cargarCielo);

  const mapCapas = [
    [dom.chkConstelaciones, "constelaciones"],
    [dom.chkNombresConst, "nombresConst"],
    [dom.chkPlanetas, "planetas"],
    [dom.chkCieloProfundo, "cieloProfundo"],
    [dom.chkGrilla, "grilla"],
  ];
  mapCapas.forEach(([checkbox, clave]) => {
    checkbox.addEventListener("change", () => {
      estado.capas[clave] = checkbox.checked;
      dibujarEscena();
    });
  });

  dom.inputBusqueda.addEventListener("input", () => {
    buscarEnCielo(dom.inputBusqueda.value);
  });

  dom.btnExportarCsv.addEventListener("click", () => {
    window.location.href = `/api/exportar?formato=csv&${construirParametrosQuery()}`;
  });

  dom.btnExportarJson.addEventListener("click", () => {
    window.location.href = `/api/exportar?formato=json&${construirParametrosQuery()}`;
  });

  document.querySelectorAll("[data-view]").forEach((boton) => {
    boton.addEventListener("click", () => {
      const vista = boton.dataset.view;
      if (vista === "domo") {
        estado.camara = { az: 180, alt: 90, zoom: 1.0 };
      } else {
        const azimuts = { N: 0, E: 90, S: 180, O: 270 };
        estado.camara = { az: azimuts[vista], alt: 25, zoom: 1.5 };
      }
      dibujarEscena();
    });
  });

  dom.btnAbrirPanel.addEventListener("click", () => {
    dom.sidebar.classList.add("open");
  });
  dom.btnCerrarPanel.addEventListener("click", () => {
    dom.sidebar.classList.remove("open");
  });
  dom.btnCerrarInspector.addEventListener("click", cerrarInspector);

  /* Arrastre, zoom y selección directa en el Canvas */
  dom.canvas.addEventListener("pointerdown", (e) => {
    estado.arrastrando = true;
    estado.movioAlArrastrar = false;
    estado.ultimoPuntero = { x: e.clientX, y: e.clientY };
    dom.canvas.setPointerCapture(e.pointerId);
  });

  dom.canvas.addEventListener("pointermove", (e) => {
    if (!estado.arrastrando) return;
    const dx = e.clientX - estado.ultimoPuntero.x;
    const dy = e.clientY - estado.ultimoPuntero.y;
    if (Math.hypot(dx, dy) > 3) {
      estado.movioAlArrastrar = true;
    }
    estado.ultimoPuntero = { x: e.clientX, y: e.clientY };

    const sensibilidad = 0.25 / estado.camara.zoom;
    estado.camara.az = (estado.camara.az - dx * sensibilidad + 360) % 360;
    estado.camara.alt = Math.max(-5, Math.min(90, estado.camara.alt + dy * sensibilidad));
    dibujarEscena();
  });

  dom.canvas.addEventListener("pointerup", (e) => {
    if (!estado.arrastrando) return;
    estado.arrastrando = false;

    if (!estado.movioAlArrastrar) {
      const rect = dom.canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      let masCercano = null;
      let mejorDistancia = Infinity;
      for (const obj of estado.objetosEnPantalla) {
        const dist = Math.hypot(obj.x - x, obj.y - y);
        if (dist <= obj.radioClick && dist < mejorDistancia) {
          mejorDistancia = dist;
          masCercano = obj;
        }
      }

      if (masCercano) {
        abrirInspector(masCercano);
      } else {
        cerrarInspector();
      }
    }
  });

  dom.canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.12 : 0.89;
      estado.camara.zoom = Math.max(0.75, Math.min(6.0, estado.camara.zoom * factor));
      dibujarEscena();
    },
    { passive: false }
  );
}

/* ---------- Inicialización ---------- */

async function iniciar() {
  dom.inputFecha.value = formatearParaInputLocal(estado.fecha);
  registrarEventos();
  ajustarTamanoCanvas();
  await cargarCiudades();
  await cargarCielo();
}

iniciar();