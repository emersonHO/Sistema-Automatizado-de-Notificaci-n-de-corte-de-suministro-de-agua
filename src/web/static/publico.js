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

  function pintar(raiz, distritoId) {
    var sectores = raiz.querySelector("[data-catalogo-sectores]");
    var areas = raiz.querySelector("[data-catalogo-areas]");
    if (!sectores || !areas) return;
    var dato = catalogo[String(distritoId)] || { sectores: [], areas: [] };
    sectores.innerHTML = "";
    areas.innerHTML = "";
    if (!dato.sectores.length) {
      sectores.innerHTML = '<p class="pub-hint">No hay sectores en el lote almacenado para este distrito. Escríbelos abajo.</p>';
    } else {
      dato.sectores.forEach(function (n) {
        var lab = document.createElement("label");
        lab.className = "pub-chip-opt";
        lab.innerHTML = '<input type="checkbox" name="sector" value="' + n + '"> Sector ' + n;
        sectores.appendChild(lab);
      });
    }
    if (!dato.areas.length) {
      areas.innerHTML = '<p class="pub-hint">No hay áreas publicadas aún. Añádelas abajo.</p>';
    } else {
      dato.areas.forEach(function (a) {
        var lab = document.createElement("label");
        lab.className = "pub-chip-opt";
        var valor = String(a).slice(0, 120);
        lab.innerHTML = '<input type="checkbox" name="area" value=""> ';
        lab.querySelector("input").value = valor;
        lab.appendChild(document.createTextNode(valor));
        areas.appendChild(lab);
      });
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
