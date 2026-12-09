// barra de seguridad de la contraseña: se usa en el registro y en el perfil
// el campo a revisar viene en data-campo del contenedor (por ejemplo id_password1 o id_new_password1)
const contenedor = document.getElementById("seguridad-contrasena");
const campo = document.getElementById(contenedor.dataset.campo);
const barra = document.getElementById("barra-seguridad");

// marca un requisito en verde o en gris
function marcar(id, cumple, texto) {
  const item = document.getElementById(id);
  item.textContent = (cumple ? "✓ " : "○ ") + texto;
  item.className = cumple ? "text-success" : "text-muted";
}

campo.addEventListener("input", function () {
  const clave = campo.value;
  const largo = clave.length >= 8;
  const letras = /[a-zA-Z]/.test(clave);
  const numero = /[0-9]/.test(clave);
  const extra = /[A-Z]/.test(clave) || /[^a-zA-Z0-9]/.test(clave);

  marcar("req-largo", largo, "Al menos 8 caracteres");
  marcar("req-letras", letras, "Tiene letras (no solo números)");
  marcar("req-numero", numero, "Tiene al menos un número");
  marcar("req-mayuscula", extra, "Tiene una mayúscula o un símbolo");

  // cuenta cuantos requisitos cumple (0 a 4) y ajusta la barra
  const cumplidos = [largo, letras, numero, extra].filter(Boolean).length;
  barra.style.width = (cumplidos * 25) + "%";
  barra.className = "progress-bar " + (cumplidos <= 1 ? "bg-danger" : cumplidos <= 3 ? "bg-warning" : "bg-success");
});