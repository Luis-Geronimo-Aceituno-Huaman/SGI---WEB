# SGI · Plataforma Integrada de Gestión Operativa y Comercial

Proyecto **SGI-01** para **INTEGRAL SERVICES by G&R**, curso Gestión de Proyectos de TI (UNMSM), Grupo 1.

Plataforma web responsiva que reemplaza las hojas de cálculo y los mensajes dispersos por un solo sistema para
clientes y contratos, personal, servicios y supervisión, incidencias, reportes y seguridad. Responde a los
14 requisitos (RQ-01 a RQ-14) y a las 18 historias de usuario (HU-01 a HU-18) del informe del proyecto.

> Los datos de demostración (clientes, RUC, trabajadores, DNI, montos) son **ficticios**. No corresponden a
> la empresa ni a personas reales.

---

## 1. Tecnología (RQ-13: código abierto y bajo costo)

| Componente | Herramienta | Licencia |
|---|---|---|
| Lenguaje | Python 3.13 | PSF |
| Framework web | Django 5.2 LTS | BSD |
| Base de datos | PostgreSQL (producción) / SQLite (local) | PostgreSQL / dominio público |
| Servidor de aplicación | Gunicorn | MIT |
| Archivos estáticos | WhiteNoise | MIT |
| Cifrado de datos personales | cryptography (Fernet, AES-128) | Apache 2.0 / BSD |
| Exportación a Excel | openpyxl | MIT |
| Procesamiento de fotos | Pillow | HPND |

No se usa ningún servicio de pago ni librería externa de interfaz: el CSS y el JavaScript son propios.

---

## 2. Probar en tu computadora

Requisitos: Python 3.12 o 3.13 instalado.

**Windows (PowerShell):**

```powershell
cd sgi-web
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py crear_roles
python manage.py cargar_demo
python manage.py runserver
```

**macOS / Linux:**

```bash
cd sgi-web
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py crear_roles
python manage.py cargar_demo
python manage.py runserver
```

Abrir <http://127.0.0.1:8000> e ingresar con cualquiera de los usuarios de la sección 4.

Sin configurar nada, la plataforma usa SQLite (`db.sqlite3`) y muestra los correos en la consola.
Para cambiar valores, copie `.env.example` y defina las variables en su sistema o en Render.

---

## 3. Desplegar en Render

### Opción A: con el Blueprint (recomendada)

1. Cree un repositorio en GitHub y suba **todo el contenido de esta carpeta** (el archivo `render.yaml` debe
   quedar en la raíz del repositorio). El `.gitignore` ya excluye la base local y los archivos temporales.
2. En <https://dashboard.render.com> elija **New → Blueprint** y seleccione el repositorio.
3. Render leerá `render.yaml` y propondrá crear:
   - la base de datos PostgreSQL `sgi-db` (plan gratuito);
   - el servicio web `sgi-integral-services` (plan gratuito).
4. Le pedirá el valor de **ADMIN_CLAVE**: escriba la contraseña del administrador (mínimo 10 caracteres,
   con letras y números; no use una contraseña común).
5. Pulse **Apply**. La primera construcción tarda unos minutos. El script `build.sh`:
   instala dependencias → reúne archivos estáticos → aplica migraciones → crea los 7 roles →
   crea el administrador → carga los datos de demostración (porque `DEMO_DATA=1`).
6. Al terminar, abra la dirección `https://sgi-integral-services.onrender.com` (o la que asigne Render).

`SECRET_KEY` y `FIELD_ENCRYPTION_KEY` se generan solas. **Copie `FIELD_ENCRYPTION_KEY` y guárdela en un lugar
seguro** (Environment del servicio): si se pierde o se cambia, el DNI, teléfono, dirección y demás datos
personales cifrados ya no podrán leerse.

### Opción B: manual, sin Blueprint

1. **New → Postgres**, plan Free. Copie su *Internal Database URL*.
2. **New → Web Service**, conecte el repositorio y configure:
   - Runtime: `Python 3`
   - Build Command: `bash build.sh`
   - Start Command: `gunicorn config.wsgi:application --workers 2 --timeout 60`
   - Health Check Path: `/salud/`
3. En **Environment** agregue:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | la Internal Database URL del paso 1 |
| `DEBUG` | `false` |
| `SECRET_KEY` | una cadena larga aleatoria |
| `FIELD_ENCRYPTION_KEY` | otra cadena larga aleatoria (guárdela) |
| `ADMIN_USUARIO` | `admin` |
| `ADMIN_CLAVE` | contraseña del administrador |
| `ADMIN_CORREO` | correo del administrador |
| `DEMO_DATA` | `1` para cargar la demostración, `0` para empezar vacío |

La versión de Python se toma del archivo `.python-version` (3.13).

### Límites del plan gratuito de Render (revisados en diciembre de 2026)

- El servicio web **se suspende tras 15 minutos sin visitas**; la siguiente visita tarda cerca de un minuto
  en responder. Antes de una exposición, abra la página unos minutos antes.
- La base PostgreSQL gratuita **vence a los 30 días** de creada (hay 14 días de gracia y luego se borra) y no
  tiene respaldos automáticos. Para una demostración basta; para uso real hay que pasar a un plan pagado
  o descargar respaldos (sección 7) y restaurarlos en una base nueva.
- No hay consola (Shell) ni tareas programadas en el plan gratuito. Por eso el administrador y los datos de
  demostración se crean en `build.sh`, y las alertas se calculan cada vez que alguien abre el tablero.

### Correo (opcional)

Las alertas siempre aparecen dentro de la plataforma (campana de notificaciones). Si además se desea
enviarlas por correo, defina `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`,
`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` y `DEFAULT_FROM_EMAIL`.

---

## 4. Usuarios de demostración

Contraseña de todos: **`SgiDemo-2026!`** (se puede cambiar con la variable `DEMO_CLAVE` antes de construir).

| Usuario | Rol | Qué puede probar |
|---|---|---|
| `admin.demo` | Administrador | Todo: usuarios, auditoría, exportación y respaldos |
| `gerencia.demo` | Gerencia | Tablero, reporte mensual, auditoría (solo lectura) |
| `jefe.operaciones` | Jefe de operaciones | Servicios, incidencias, alertas a las 24 h y escalamiento |
| `supervisor1`, `supervisor2`, `supervisor3` | Supervisor | Asignar personal, supervisar desde el teléfono, registrar incidencias |
| `comercial.demo` | Comercial | Clientes, contactos, contratos y vencimientos |
| `rrhh.demo` | Recursos Humanos | Fichas del personal, datos personales y documentos |
| `operativo1` … `operativo4` | Operativo | «Mis servicios» y reporte de incidencias |

Además existe el administrador definido con `ADMIN_USUARIO` / `ADMIN_CLAVE`.

---

## 5. Cómo responde la plataforma a los requisitos

| Requisito | Historias | Dónde está en la plataforma |
|---|---|---|
| **RQ-01** Clientes y contratos | HU-01, HU-02 | *Clientes*: ficha con RUC validado y único, contactos, contratos con monto y vigencia; aviso 30 días antes del vencimiento |
| **RQ-02** Personal | HU-03, HU-04 | *Personal*: ficha, documentos (PDF/imagen) con vencimiento; asignación a servicios que impide cruces de horario |
| **RQ-03** Servicios y supervisión | HU-05, HU-06 | *Servicios*: programación, estados con historial (fecha y usuario); supervisión desde el teléfono con lista de verificación y foto de hasta 5 MB |
| **RQ-04** Incidencias con tiempos medibles | HU-07, HU-08 | *Incidencias*: registro → asignación → atención → cierre validado por el supervisor; tiempo de cierre calculado; aviso al responsable |
| **RQ-05** Reportes y tablero | HU-10, HU-11 | *Tablero* con % de incidencias cerradas en ≤ 48 h, servicios por estado y usuarios activos; *Reportes*: reporte mensual operativo y comercial |
| **RQ-06** Roles con mínimo privilegio | HU-13 | 7 roles y una matriz central de permisos (`seguridad/roles.py`); cada pantalla y botón respeta la matriz |
| **RQ-07** Autenticación y sesiones | HU-14 | Bloqueo tras 5 intentos fallidos (15 min); sesión expira a los 30 min de inactividad; contraseñas de 10+ caracteres |
| **RQ-08** Cifrado del tráfico y respaldos | HU-15 | HTTPS obligatorio, cookies seguras y HSTS en producción; respaldo descargable y comando de restauración |
| **RQ-09** Responsivo y ≤ 3 s | HU-06 | Diseño adaptable a teléfono (menú lateral plegable, formularios sin desplazamiento horizontal); páginas paginadas |
| **RQ-10** Automatización de alertas | HU-02, HU-09 | Alerta a las 24 h sin atención y escalamiento a las 40 h; avisos de contratos y documentos por vencer |
| **RQ-11** Auditoría | HU-05, HU-16 | *Auditoría*: quién cambió qué, cuándo, desde qué IP y el valor anterior; registra ingresos, cierres y consultas de datos personales |
| **RQ-12** Ley N.º 29733 | HU-18 | DNI, teléfono, dirección, nacimiento y contacto de emergencia cifrados en la base; visibles solo para Administrador y RR. HH.; cada consulta queda auditada |
| **RQ-13** Código abierto | — | Ver sección 1 |
| **RQ-14** Exportación y documentación | HU-12, HU-17 | Reportes a Excel y CSV; exportación completa de todas las tablas en ZIP (CSV + archivos adjuntos); este README |

### Matriz de acceso por rol (resumen)

| Módulo | Admin | Gerencia | Jefe op. | Supervisor | Comercial | RR. HH. | Operativo |
|---|---|---|---|---|---|---|---|
| Tablero | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | — |
| Clientes | editar | ver | ver | ver | editar | — | — |
| Contratos | editar | ver | ver | — | editar | — | — |
| Personal | editar | ver | ver | ver | — | editar | — |
| Datos personales | ✔ | — | — | — | — | ✔ | — |
| Servicios | editar | ver | editar | editar | ver | — | sus servicios |
| Supervisión | ✔ | ver | ✔ | ✔ | — | — | — |
| Incidencias | gestionar | ver | gestionar | gestionar | registrar | — | registrar (las suyas) |
| Reportes | ✔ | ✔ | ✔ | — | ✔ | — | — |
| Auditoría | ✔ | ✔ | — | — | — | — | — |
| Usuarios y exportación | ✔ | — | — | — | — | — | — |

---

## 6. Reglas de negocio configurables

En `config/settings.py`:

| Parámetro | Valor | Uso |
|---|---|---|
| `HORAS_ALERTA_INCIDENCIA` | 24 | Alerta al jefe de operaciones |
| `HORAS_ESCALAMIENTO_INCIDENCIA` | 40 | Escalamiento a jefe de operaciones y gerencia |
| `HORAS_META_CIERRE` | 48 | Meta del indicador de cierre |
| `DIAS_AVISO_VENCIMIENTO` | 30 | Aviso de contratos y documentos |
| `MAX_ARCHIVO_MB` | 5 | Tamaño máximo de fotos y documentos |
| `MAX_INTENTOS_FALLIDOS` / `MINUTOS_BLOQUEO` | 5 / 15 | Bloqueo de cuenta (también por variable de entorno) |

Las fotos y documentos se guardan **dentro de la base de datos**, no en disco: así no se pierden cuando
Render reinicia el servicio y quedan incluidos en los respaldos.

---

## 7. Respaldos y exportación (RQ-08, RQ-14)

- **Desde la plataforma** (usuario administrador → *Exportación*):
  - *Respaldo completo (.json.gz)*: copia de toda la base para restaurarla después.
  - *Exportar todos los datos (.zip)*: todas las tablas en CSV abiertos con Excel, más los archivos adjuntos.
  Ambas descargas quedan registradas en la auditoría. En el plan gratuito, se recomienda descargar el
  respaldo una vez al día.
- **Por comando** (en un servidor con consola o con tarea programada):

```bash
python manage.py respaldar --carpeta respaldos --conservar 14
python manage.py restaurar_respaldo respaldos/sgi_respaldo_AAAAMMDD_HHMMSS.json.gz --si
```

- **Restaurar en Render sin consola**: desde su computadora, con la *External Database URL* de la base de
  Render:

```bash
DATABASE_URL="postgres://...external..." python manage.py migrate
DATABASE_URL="postgres://...external..." python manage.py restaurar_respaldo archivo.json.gz --si
```

  En Windows PowerShell: `$env:DATABASE_URL="postgres://..."` y luego los mismos comandos.
  El servicio debe seguir usando **la misma `FIELD_ENCRYPTION_KEY`** con la que se generó el respaldo.

- Las alertas también pueden procesarse con `python manage.py procesar_alertas` desde un programador
  externo; sin él, se procesan al abrir el tablero o la lista de alertas.

---

## 8. Pruebas automáticas

```bash
python manage.py test
```

Son 19 pruebas que reproducen los criterios de aceptación y los casos de prueba del plan: RUC repetido (CP-01),
cruce de horarios (CP-03), alerta a 24 h y escalamiento a 40 h (CP-04), bloqueo tras 5 intentos (HU-14),
supervisor sin acceso a datos de RR. HH. (HU-13), DNI cifrado en la base (RQ-12), ciclo completo de una
incidencia con tiempo de cierre (HU-08), cifras del reporte iguales a los registros (HU-10), exportación a
Excel (HU-12), exportación completa (HU-17), respaldo que conserva el cifrado (HU-15) y auditoría con valor
anterior (HU-16).

---

## 9. Estructura del proyecto

```
config/        configuración (settings, urls, wsgi)
core/          tablero, alertas, notificaciones, exportación, cifrado, comandos de gestión
seguridad/     inicio de sesión, roles y permisos, usuarios, auditoría
clientes/      clientes, contactos y contratos
personal/      trabajadores y documentos
servicios/     servicios, historial de estados, asignaciones y supervisión
incidencias/   incidencias y seguimiento
reportes/      indicadores, reporte mensual y exportación a Excel/CSV
templates/     pantallas (HTML)
static/        estilos y JavaScript propios
build.sh       construcción para Render
render.yaml    Blueprint de Render (web + PostgreSQL)
```

Panel técnico de Django: `/admin/` (solo superusuario). El uso diario se hace desde las pantallas propias.
