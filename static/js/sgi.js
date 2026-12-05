// Menú lateral en teléfonos y confirmación de acciones
document.addEventListener("DOMContentLoaded", function () {
  var btn = document.querySelector(".menu-btn"), side = document.querySelector(".side");
  if (btn && side) btn.addEventListener("click", function () { side.classList.toggle("abierto"); });
  document.querySelectorAll("[data-confirmar]").forEach(function (f) {
    f.addEventListener("submit", function (e) { if (!confirm(f.getAttribute("data-confirmar"))) e.preventDefault(); });
  });
  // Filtra los servicios según el cliente elegido en el formulario de incidencias
  var cli = document.getElementById("id_cliente"), srv = document.getElementById("id_servicio");
  if (cli && srv && srv.dataset.filtrar !== "no") {
    var opciones = Array.prototype.slice.call(srv.options);
    var filtrar = function () {
      var nombre = cli.options[cli.selectedIndex] ? cli.options[cli.selectedIndex].text : "";
      opciones.forEach(function (o) { o.hidden = !!(o.value && cli.value && o.text.indexOf(nombre) === -1); });
    };
    cli.addEventListener("change", filtrar); filtrar();
  }
});
