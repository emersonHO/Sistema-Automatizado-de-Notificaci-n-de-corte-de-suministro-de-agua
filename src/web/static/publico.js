(function () {
  var form = document.getElementById("form-suscribir");
  var boton = document.getElementById("btn-suscribir");
  if (form && boton) {
    form.addEventListener("submit", function () {
      boton.disabled = true;
      boton.textContent = "Guardando…";
    });
  }

  var nodo = document.getElementById("catalogo-zonas");
  var catalogo = {};
  if (nodo && nodo.textContent) {
    try {
      catalogo = JSON.parse(nodo.textContent);
    } catch (e) {
      catalogo = {};
    }
  }

  function montarLista(contenedor, items, name, etiquetaFn, filtro, tags) {
    contenedor.innerHTML = "";
    var q = (filtro && filtro.value ? filtro.value : "").toLowerCase().trim();
    var mostrados = 0;
    items.forEach(function (item) {
      var valor = String(item);
      var etiqueta = etiquetaFn(valor);
      if (q && etiqueta.toLowerCase().indexOf(q) === -1 && valor.toLowerCase().indexOf(q) === -1) {
        return;
      }
      mostrados += 1;
      var lab = document.createElement("label");
      lab.className = "cfg-opt";
      var inp = document.createElement("input");
      inp.type = "checkbox";
      inp.name = name;
      inp.value = valor;
      inp.addEventListener("change", function () {
        pintarTags(tags, contenedor);
      });
      lab.appendChild(inp);
      lab.appendChild(document.createTextNode(" " + etiqueta));
      contenedor.appendChild(lab);
    });
    if (!items.length) {
      contenedor.innerHTML = '<p class="cfg-note">Aún no hay opciones publicadas para este distrito. Escríbelas abajo; se guardarán en el catálogo cuando la fuente las publique.</p>';
    } else if (!mostrados) {
      contenedor.innerHTML = '<p class="cfg-note">Ninguna coincide con la búsqueda.</p>';
    }
  }

  function pintarTags(destino, lista) {
    if (!destino) return;
    destino.innerHTML = "";
    lista.querySelectorAll("input:checked").forEach(function (inp) {
      var chip = document.createElement("button");
      chip.type = "button";
      chip.className = "cfg-tag";
      chip.textContent = inp.value + " ×";
      chip.addEventListener("click", function () {
        inp.checked = false;
        pintarTags(destino, lista);
      });
      destino.appendChild(chip);
    });
  }

  function pintar(raiz, distritoId) {
    var sectores = raiz.querySelector("[data-catalogo-sectores]");
    var areas = raiz.querySelector("[data-catalogo-areas]");
    if (!sectores || !areas) return;
    var dato = catalogo[String(distritoId)] || { sectores: [], areas: [] };
    var nS = raiz.querySelector("[data-catalogo-n-sectores]");
    var nA = raiz.querySelector("[data-catalogo-n-areas]");
    if (nS) nS.textContent = String(dato.sectores.length);
    if (nA) nA.textContent = String(dato.areas.length);
    var fS = raiz.querySelector("[data-filtro-sectores]");
    var fA = raiz.querySelector("[data-filtro-areas]");
    var tS = raiz.querySelector("[data-sel-sectores]");
    var tA = raiz.querySelector("[data-sel-areas]");
    function recargarS() {
      montarLista(sectores, dato.sectores, "sector", function (n) { return "Sector " + n; }, fS, tS);
    }
    function recargarA() {
      montarLista(areas, dato.areas, "area", function (a) { return a; }, fA, tA);
    }
    recargarS();
    recargarA();
    if (fS && !fS._bound) {
      fS._bound = true;
      fS.addEventListener("input", recargarS);
    }
    if (fA && !fA._bound) {
      fA._bound = true;
      fA.addEventListener("input", recargarA);
    }
  }

  document.querySelectorAll("[data-catalogo-root]").forEach(function (raiz) {
    var sel = raiz.querySelector("[data-catalogo-distrito]");
    if (!sel) return;
    sel.addEventListener("change", function () {
      pintar(raiz, sel.value);
    });
    if (sel.value) pintar(raiz, sel.value);
  });
})();
