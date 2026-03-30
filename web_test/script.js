(() => {
  "use strict";

  const API_BASE = "http://127.0.0.1:8000";

  const state = {
    metricas: null,
    rows: [],
    reporteActual: "",
    chatHistorialVacio: true,
    loadingMetricas: false,
    loadingReporte: false,
    loadingAprobar: false,
    loadingChat: false,
  };

  const $ = (selector) => document.querySelector(selector);

  const formatCurrency = (value) => {
    const n = Number(value || 0);
    return new Intl.NumberFormat("es-ES", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 2,
    }).format(n);
  };

  const formatNumber = (value) => {
    const n = Number(value || 0);
    return new Intl.NumberFormat("es-ES").format(n);
  };

  const formatDate = (value) => {
    if (!value) return "-";
    const dt = new Date(value);
    if (Number.isNaN(dt.getTime())) return String(value);
    return new Intl.DateTimeFormat("es-ES").format(dt);
  };

  const setText = (selector, text) => {
    const el = $(selector);
    if (el) el.textContent = text ?? "";
  };

  const setHTML = (selector, html) => {
    const el = $(selector);
    if (el) el.innerHTML = html;
  };

  const setEstadoOperacion = (message, type = "info") => {
    const el = $("#estadoReporte");
    if (!el) return;

    el.classList.remove(
      "text-slate-500",
      "text-emerald-700",
      "text-rose-700",
      "text-amber-700",
      "text-blue-700",
    );
    el.classList.add(
      type === "success"
        ? "text-emerald-700"
        : type === "error"
          ? "text-rose-700"
          : type === "warn"
            ? "text-amber-700"
            : "text-blue-700",
    );

    el.textContent = message;
  };

  const clearEstadoOperacion = () => {
    const el = $("#estadoReporte");
    if (!el) return;
    el.classList.remove(
      "text-emerald-700",
      "text-rose-700",
      "text-amber-700",
      "text-blue-700",
    );
    el.classList.add("text-slate-500");
    el.textContent = "Listo";
  };

  const listItems = (obj = {}, formatter = (v) => v) => {
    const entries = Object.entries(obj);
    if (!entries.length) return `<li class="text-slate-400">Sin datos</li>`;

    return entries
      .map(
        ([k, v]) => `
      <li class="flex items-center justify-between gap-2">
        <span class="truncate">${k}</span>
        <span class="font-medium text-slate-900">${formatter(v)}</span>
      </li>
    `,
      )
      .join("");
  };

  const api = {
    async getMetricas() {
      const res = await fetch(`${API_BASE}/api/metricas`);
      if (!res.ok) {
        let msg = `No se pudo cargar métricas (${res.status})`;
        try {
          const payload = await res.json();
          msg = payload?.detail || msg;
        } catch (_) {}
        throw new Error(msg);
      }
      return res.json();
    },

    async generarReporte(instruccionesExtra = "") {
      const res = await fetch(`${API_BASE}/api/reporte/generar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ instrucciones_extra: instruccionesExtra }),
      });

      if (!res.ok) {
        let msg = `No se pudo generar reporte (${res.status})`;
        try {
          const payload = await res.json();
          msg = payload?.detail || msg;
        } catch (_) {}
        throw new Error(msg);
      }

      return res.json();
    },

    async aprobarReporte(reporteTexto) {
      const res = await fetch(`${API_BASE}/api/reporte/aprobar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reporte_texto: reporteTexto,
          nombre_base: "reporte_ventas",
          indexar_en_rag: true,
        }),
      });

      if (!res.ok) {
        let msg = `No se pudo aprobar reporte (${res.status})`;
        try {
          const payload = await res.json();
          msg = payload?.detail || msg;
        } catch (_) {}
        throw new Error(msg);
      }

      return res.json();
    },

    async chatRag(pregunta, filtroFuente = "", nChunks = 4) {
      const res = await fetch(`${API_BASE}/api/rag/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pregunta,
          filtro_fuente: filtroFuente,
          n_chunks: nChunks,
        }),
      });

      if (!res.ok) {
        let msg = `No se pudo consultar chat RAG (${res.status})`;
        try {
          const payload = await res.json();
          msg = payload?.detail || msg;
        } catch (_) {}
        throw new Error(msg);
      }

      return res.json();
    },
  };

  const renderKPIs = (m) => {
    setText(
      "#kpiPeriodo",
      `${m.periodo_inicio || "-"} → ${m.periodo_fin || "-"}`,
    );
    setText("#kpiVentas", formatCurrency(m.total_ventas));
    setText("#kpiTransacciones", formatNumber(m.total_transacciones));
    setText("#kpiTicket", formatCurrency(m.ticket_promedio));
    setText(
      "#kpiCategorias",
      formatNumber(Object.keys(m.por_categoria || {}).length),
    );
    setText(
      "#datasetRows",
      `Filas: ${formatNumber(m?.resumen_dataset?.filas || 0)}`,
    );
  };

  const renderResumenes = (m) => {
    setHTML(
      "#resCategorias",
      listItems(m.por_categoria, (v) => formatCurrency(v)),
    );
    setHTML(
      "#resTopProductos",
      listItems(m.top_productos, (v) => formatCurrency(v)),
    );
    setHTML(
      "#resVendedores",
      listItems(m.por_vendedor, (v) => formatCurrency(v)),
    );
    setHTML("#resMeses", listItems(m.por_mes, (v) => formatCurrency(v)));
  };

  const renderTableHead = (columns = []) => {
    const head = $("#tablaHead");
    if (!head) return;

    head.innerHTML = `
      <tr>
        ${columns
          .map(
            (c) => `
          <th class="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
            ${c}
          </th>
        `,
          )
          .join("")}
      </tr>
    `;
  };

  const renderTableBody = (rows = []) => {
    const body = $("#tablaBody");
    if (!body) return;

    if (!rows.length) {
      body.innerHTML = `
        <tr>
          <td class="px-4 py-6 text-center text-sm text-slate-500" colspan="100%">
            No hay registros para mostrar
          </td>
        </tr>
      `;
      setText("#tablaCount", "0 registros");
      return;
    }

    const cols = Object.keys(rows[0]);

    body.innerHTML = rows
      .map((row) => {
        return `
          <tr class="hover:bg-slate-50">
            ${cols
              .map((c) => {
                let value = row[c];
                if (c === "fecha") value = formatDate(value);
                if (c === "total") value = formatCurrency(value);
                return `<td class="px-4 py-3 text-sm text-slate-700 whitespace-nowrap">${value ?? "-"}</td>`;
              })
              .join("")}
          </tr>
        `;
      })
      .join("");

    setText("#tablaCount", `${formatNumber(rows.length)} registros`);
  };

  const aplicarFiltroTabla = () => {
    const query = ($("#searchInput")?.value || "").trim().toLowerCase();
    const rows = state.rows || [];

    if (!query) {
      renderTableBody(rows);
      return;
    }

    const filtradas = rows.filter((row) =>
      Object.values(row).some((v) =>
        String(v ?? "")
          .toLowerCase()
          .includes(query),
      ),
    );

    renderTableBody(filtradas);
  };

  const renderMetricas = (metricas) => {
    state.metricas = metricas;
    state.rows = Array.isArray(metricas.preview_filas)
      ? metricas.preview_filas
      : [];

    renderKPIs(metricas);
    renderResumenes(metricas);

    const columns = metricas?.resumen_dataset?.columnas?.length
      ? metricas.resumen_dataset.columnas
      : state.rows[0]
        ? Object.keys(state.rows[0])
        : [];

    renderTableHead(columns);
    renderTableBody(state.rows);
  };

  const cargarMetricas = async () => {
    if (state.loadingMetricas) return;
    state.loadingMetricas = true;

    try {
      clearEstadoOperacion();
      const payload = await api.getMetricas();
      const metricas = payload?.metricas || {};
      renderMetricas(metricas);
      setEstadoOperacion("Métricas actualizadas correctamente.", "success");
    } catch (err) {
      setEstadoOperacion(err.message || "Error cargando métricas.", "error");
    } finally {
      state.loadingMetricas = false;
    }
  };

  const setGenerarLoading = (active) => {
    state.loadingReporte = active;
    const btn = $("#btnGenerar");
    const btnLimpiar = $("#btnLimpiarInstrucciones");

    [btn, btnLimpiar].forEach((b) => {
      if (!b) return;
      b.disabled = active;
      b.classList.toggle("opacity-60", active);
      b.classList.toggle("cursor-not-allowed", active);
    });

    if (btn) {
      btn.textContent = active ? "Generando..." : "Generar reporte";
    }
  };

  const setAprobarLoading = (active) => {
    state.loadingAprobar = active;
    const btn = $("#btnAprobar");
    if (!btn) return;
    btn.disabled = active;
    btn.classList.toggle("opacity-60", active);
    btn.classList.toggle("cursor-not-allowed", active);
    btn.textContent = active ? "Aprobando..." : "Aprobar e indexar";
  };

  const generarReporte = async () => {
    if (state.loadingReporte) return;
    setGenerarLoading(true);

    try {
      const instrucciones = ($("#txtInstrucciones")?.value || "").trim();
      setEstadoOperacion("Generando reporte con IA local...", "info");

      const payload = await api.generarReporte(instrucciones);
      const reporte = (payload?.reporte || "").trim();

      state.reporteActual = reporte;
      const preview = $("#reportePreview");
      const empty = $("#reporteEmpty");
      const acciones = $("#accionesReporte");
      if (preview) {
        preview.textContent = reporte;
        preview.classList.remove("hidden");
      }
      empty?.classList.add("hidden");
      acciones?.classList.remove("hidden");

      setEstadoOperacion(
        `Reporte generado en ${payload?.duracion_segundos ?? "-"}s con ${payload?.modelo ?? "modelo local"}.`,
        "success",
      );
    } catch (err) {
      setEstadoOperacion(err.message || "Error al generar reporte.", "error");
    } finally {
      setGenerarLoading(false);
    }
  };

  const aprobarReporte = async () => {
    if (state.loadingAprobar) return;

    const preview = $("#reportePreview");
    const texto = (preview?.textContent || state.reporteActual || "").trim();

    if (!texto) {
      setEstadoOperacion(
        "No hay reporte para aprobar. Generá uno primero.",
        "warn",
      );
      return;
    }

    setAprobarLoading(true);

    try {
      const payload = await api.aprobarReporte(texto);
      const ruta = payload?.archivo?.ruta || "archivo generado";
      const chunks = payload?.chunks_indexados ?? 0;

      state.reporteActual = texto;
      setText(
        "#ultimaAprobacion",
        `Última aprobación: ${new Date().toLocaleString("es-ES")}`,
      );
      setEstadoOperacion(
        `Reporte aprobado. Guardado en: ${ruta}. Chunks indexados: ${chunks}.`,
        "success",
      );
    } catch (err) {
      setEstadoOperacion(
        err.message || "Error al aprobar/indexar reporte.",
        "error",
      );
    } finally {
      setAprobarLoading(false);
    }
  };

  const limpiarInstrucciones = () => {
    const txt = $("#txtInstrucciones");
    if (txt) txt.value = "";
    setEstadoOperacion("Instrucciones limpiadas.", "info");
  };

  const copiarReporte = async () => {
    const texto = ($("#reportePreview")?.textContent || state.reporteActual || "").trim();
    if (!texto) {
      setEstadoOperacion("No hay reporte para copiar.", "warn");
      return;
    }

    try {
      await navigator.clipboard.writeText(texto);
      setEstadoOperacion("Reporte copiado al portapapeles.", "success");
    } catch (_) {
      setEstadoOperacion("No se pudo copiar el reporte.", "error");
    }
  };

  const descargarReporte = () => {
    const texto = ($("#reportePreview")?.textContent || state.reporteActual || "").trim();
    if (!texto) {
      setEstadoOperacion("No hay reporte para descargar.", "warn");
      return;
    }

    const blob = new Blob([texto], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const stamp = new Date().toISOString().replace(/[:.]/g, "-");

    a.href = url;
    a.download = `reporte_ventas_${stamp}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    setEstadoOperacion("Reporte descargado.", "success");
  };

  const setChatEstado = (message, type = "info") => {
    const el = $("#chatEstado");
    if (!el) return;

    el.classList.remove(
      "text-slate-500",
      "text-emerald-700",
      "text-rose-700",
      "text-amber-700",
      "text-blue-700",
    );
    el.classList.add(
      type === "success"
        ? "text-emerald-700"
        : type === "error"
          ? "text-rose-700"
          : type === "warn"
            ? "text-amber-700"
            : "text-blue-700",
    );

    el.textContent = message;
  };

  const setChatLoading = (active) => {
    state.loadingChat = active;
    const btn = $("#btnChatEnviar");
    const input = $("#chatPregunta");
    const filtro = $("#chatFiltroFuente");
    const nChunks = $("#chatNChunks");

    [btn, input, filtro, nChunks].forEach((el) => {
      if (!el) return;
      el.disabled = active;
      el.classList.toggle("opacity-60", active);
    });

    if (btn) {
      btn.textContent = active ? "Consultando..." : "Preguntar";
    }
  };

  const addChatMensaje = (role, text, meta = "") => {
    const host = $("#chatHistorial");
    if (!host) return;

    if (state.chatHistorialVacio) {
      host.innerHTML = "";
      state.chatHistorialVacio = false;
    }

    const wrapper = document.createElement("div");
    const esUsuario = role === "usuario";
    wrapper.className = `rounded-lg border px-3 py-2 ${
      esUsuario
        ? "border-slate-300 bg-white"
        : "border-emerald-200 bg-emerald-50"
    }`;

    wrapper.innerHTML = `
      <p class="text-xs font-semibold ${esUsuario ? "text-slate-700" : "text-emerald-800"}">${role}</p>
      <p class="mt-1 whitespace-pre-wrap text-sm text-slate-700"></p>
      ${meta ? `<p class="mt-2 text-xs text-slate-500">${meta}</p>` : ""}
    `;

    const body = wrapper.querySelector("p.mt-1");
    if (body) body.textContent = text || "";

    host.appendChild(wrapper);
    host.scrollTop = host.scrollHeight;
  };

  const parseEntradaChat = (raw) => {
    let pregunta = (raw || "").trim();
    let filtro = ($("#chatFiltroFuente")?.value || "").trim();

    if (pregunta.startsWith("@")) {
      const partes = pregunta.split(" ", 2);
      filtro = partes[0].slice(1).trim() || filtro;
      pregunta = partes.length > 1 ? partes[1].trim() : "";
    }

    return { pregunta, filtro };
  };

  const enviarPreguntaChat = async () => {
    if (state.loadingChat) return;

    const entrada = $("#chatPregunta")?.value || "";
    const nChunksRaw = Number($("#chatNChunks")?.value || 4);
    const nChunks = Number.isFinite(nChunksRaw)
      ? Math.min(12, Math.max(1, Math.trunc(nChunksRaw)))
      : 4;

    const { pregunta, filtro } = parseEntradaChat(entrada);
    if (!pregunta) {
      setChatEstado("Escribí una pregunta para consultar.", "warn");
      return;
    }

    addChatMensaje(
      "usuario",
      pregunta,
      filtro ? `Filtro: ${filtro} · chunks: ${nChunks}` : `Chunks: ${nChunks}`,
    );
    if ($("#chatPregunta")) {
      $("#chatPregunta").value = "";
    }

    setChatLoading(true);
    setChatEstado("Buscando contexto en RAG...", "info");

    try {
      const payload = await api.chatRag(pregunta, filtro, nChunks);
      const fuentes = Array.isArray(payload?.fuentes) ? payload.fuentes : [];
      const queryReescrita = (payload?.query_reescrita || "").trim();
      const meta = [
        `Query RAG: ${queryReescrita || "(sin reescritura)"}`,
        `Fuentes: ${fuentes.length ? fuentes.join(", ") : "sin coincidencias"}`,
        `Busqueda: ${payload?.duracion_busqueda ?? 0}s`,
        `LLM: ${payload?.duracion_llm ?? 0}s`,
      ].join(" · ");

      addChatMensaje("asistente", payload?.respuesta || "Sin respuesta.", meta);
      setChatEstado("Respuesta generada correctamente.", "success");
    } catch (err) {
      addChatMensaje("asistente", "No pude responder esa consulta en este momento.");
      setChatEstado(err.message || "Error en chat RAG.", "error");
    } finally {
      setChatLoading(false);
    }
  };

  const bindEvents = () => {
    $("#btnRefrescar")?.addEventListener("click", cargarMetricas);
    $("#btnGenerar")?.addEventListener("click", generarReporte);
    $("#btnLimpiarInstrucciones")?.addEventListener("click", limpiarInstrucciones);
    $("#btnAprobar")?.addEventListener("click", aprobarReporte);
    $("#btnCopiarReporte")?.addEventListener("click", copiarReporte);
    $("#btnDescargarReporte")?.addEventListener("click", descargarReporte);
    $("#searchInput")?.addEventListener("input", aplicarFiltroTabla);
    $("#btnChatEnviar")?.addEventListener("click", enviarPreguntaChat);
    $("#chatPregunta")?.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        enviarPreguntaChat();
      }
    });
  };

  document.addEventListener("DOMContentLoaded", async () => {
    bindEvents();
    await cargarMetricas();
  });
})();
