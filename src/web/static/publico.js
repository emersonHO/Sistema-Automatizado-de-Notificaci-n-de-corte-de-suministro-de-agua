(function () {
  var form = document.getElementById("form-suscribir");
  var boton = document.getElementById("btn-suscribir");
  if (form && boton) {
    form.addEventListener("submit", function () {
      boton.disabled = true;
      boton.textContent = "Guardando…";
    });
  }

  var catalogo = {};

  function datoDistrito(sel) {
    var id = String(sel.value || "");
    if (catalogo[id] && (catalogo[id].sectores.length || catalogo[id].areas.length)) {
      return catalogo[id];
    }
    var nombre = ((sel.options[sel.selectedIndex] || {}).text || "").trim().toUpperCase();
    var claves = Object.keys(catalogo);
    for (var i = 0; i < claves.length; i++) {
      var item = catalogo[claves[i]];
      if ((item.nombre || "").toUpperCase() === nombre) return item;
    }
    return catalogo[id] || { sectores: [], areas: [] };
  }

  function pintarLista(contenedor, items, name, prefijo) {
    contenedor.innerHTML = "";
    if (!items.length) {
      contenedor.innerHTML = '<p class="pub-hint">No hay opciones publicadas aún para este distrito. Escríbelas debajo.</p>';
      return;
    }
    items.forEach(function (item) {
      var lab = document.createElement("label");
      lab.className = "pub-check zona-item";
      var inp = document.createElement("input");
      inp.type = "checkbox";
      inp.name = name;
      inp.value = String(item);
      lab.appendChild(inp);
      lab.appendChild(document.createTextNode(" " + prefijo + String(item)));
      contenedor.appendChild(lab);
    });
  }

  function botonTodos(raiz, kind, hay) {
    var btn = raiz.querySelector('[data-marcar="' + kind + '"]');
    if (!btn) return;
    btn.hidden = !hay;
    btn.textContent = kind === "area" ? "Marcar todas" : "Marcar todos";
    btn.onclick = function () {
      var caja = raiz.querySelector(kind === "area" ? "[data-catalogo-areas]" : "[data-catalogo-sectores]");
      if (!caja) return;
      var cajas = caja.querySelectorAll('input[type="checkbox"]');
      var todos = true;
      cajas.forEach(function (c) { if (!c.checked) todos = false; });
      cajas.forEach(function (c) { c.checked = !todos; });
      btn.textContent = todos
        ? (kind === "area" ? "Marcar todas" : "Marcar todos")
        : (kind === "area" ? "Quitar todas" : "Quitar todos");
    };
  }

  function pintar(raiz, sel) {
    var sectores = raiz.querySelector("[data-catalogo-sectores]");
    var areas = raiz.querySelector("[data-catalogo-areas]");
    if (!sectores || !areas) return;
    var dato = datoDistrito(sel);
    var nS = raiz.querySelector("[data-catalogo-n-sectores]");
    var nA = raiz.querySelector("[data-catalogo-n-areas]");
    if (nS) nS.textContent = dato.sectores.length ? "(" + dato.sectores.length + ")" : "";
    if (nA) nA.textContent = dato.areas.length ? "(" + dato.areas.length + ")" : "";
    pintarLista(sectores, dato.sectores, "sector", "Sector ");
    pintarLista(areas, dato.areas, "area", "");
    botonTodos(raiz, "sector", dato.sectores.length > 0);
    botonTodos(raiz, "area", dato.areas.length > 0);
  }

  function enlazar(datos) {
    catalogo = datos || {};
    document.querySelectorAll("[data-catalogo-root]").forEach(function (raiz) {
      var sel = raiz.querySelector("[data-catalogo-distrito]");
      if (!sel) return;
      sel.addEventListener("change", function () {
        pintar(raiz, sel);
      });
      if (sel.value) pintar(raiz, sel);
    });
  }

  fetch("/catalogo-zonas.json", { credentials: "same-origin" })
    .then(function (r) { return r.ok ? r.json() : {}; })
    .then(enlazar)
    .catch(function () { enlazar({}); });
})();
