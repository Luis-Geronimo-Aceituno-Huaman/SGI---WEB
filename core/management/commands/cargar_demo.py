"""Carga datos ficticios de demostración para probar la plataforma.

Todos los nombres, RUC, DNI y cifras son inventados. No usar en producción con datos reales.
"""
import os
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from clientes.models import Cliente, Contacto, Contrato
from incidencias.models import Incidencia, Seguimiento
from personal.models import DocumentoTrabajador, Trabajador
from seguridad import roles as R
from seguridad.models import RegistroAuditoria
from servicios.models import Asignacion, HistorialEstado, Servicio, Supervision

CLIENTES = [
    ("Centro Médico Aurora S.A.C.", "20601234561", "Salud", "San Isidro", "limpieza", "Av. Las Camelias 455", time(7, 0), time(15, 0)),
    ("Edificio Mirador del Parque", "20601234572", "Condominio residencial", "Miraflores", "conserjeria", "Calle Los Pinos 210", time(8, 0), time(16, 0)),
    ("Colegio Los Pinos", "20601234583", "Educación", "Surco", "limpieza", "Jr. Las Gardenias 1020", time(6, 30), time(14, 30)),
    ("Oficinas Torre Sur", "20601234594", "Oficinas corporativas", "San Borja", "limpieza", "Av. Javier Prado Este 3120", time(18, 0), time(23, 0)),
    ("Clínica Dental Sonríe", "20601234605", "Salud", "Jesús María", "limpieza", "Av. Salaverry 1560", time(7, 30), time(12, 30)),
    ("Almacenes Del Norte S.A.", "20601234616", "Logística", "Los Olivos", "mantenimiento", "Av. Naranjal 890", time(8, 0), time(17, 0)),
    ("Instituto Andino de Idiomas", "20601234627", "Educación", "Lince", "conserjeria", "Av. Arequipa 2450", time(13, 0), time(21, 0)),
    ("Residencial Las Brisas", "20601234638", "Condominio residencial", "La Molina", "jardineria", "Calle Las Brisas 150", time(7, 0), time(13, 0)),
]
NOMBRES = ["Rosa", "Juan", "María", "Carlos", "Lucía", "Pedro", "Ana", "Luis", "Carmen", "Jorge", "Elena", "Miguel", "Patricia", "José",
           "Sofía", "Raúl", "Diana", "Víctor", "Gloria", "Hugo", "Isabel", "Óscar", "Teresa", "Walter"]
APELLIDOS = ["Quispe Mamani", "Huamán Torres", "Flores Rojas", "Ramos Vargas", "Castillo Díaz", "Mendoza Ríos", "Chávez Soto", "Sánchez Paredes",
             "Rojas Medina", "Vega Salazar", "Cruz Huerta", "Gutiérrez León", "Paredes Lazo", "Navarro Ruiz", "Ortiz Campos", "Silva Aguirre",
             "Pérez Chumpitaz", "Torres Inga", "Ruiz Benites", "Cárdenas Poma", "Salas Ccori", "Ponce Yupanqui", "Ccahuana Ríos", "Lázaro Pinto"]
CARGOS = ["Operario de limpieza", "Operario de limpieza", "Conserje", "Técnico de mantenimiento", "Jardinero", "Operario de limpieza"]
OBS = ["Falta desinfectante en el piso 3.", "Un operario llegó 20 minutos tarde.", "El cliente pidió reforzar la limpieza de baños.",
       "Escalera de servicio con derrame; se limpió de inmediato.", "Bomba de agua con ruido anormal."]
INC = [("insumo", "Faltan insumos de limpieza en el almacén del cliente."), ("equipo", "Lustradora averiada; no enciende."),
       ("reclamo", "El cliente reporta que el área de recepción no fue atendida."), ("ausencia", "Un operario no se presentó al turno."),
       ("equipo", "Fuga en la llave del lavadero del cuarto de limpieza."), ("reclamo", "Queja por demora en el recojo de residuos."),
       ("seguridad", "Piso mojado sin señalización en el pasillo principal."), ("insumo", "Bolsas de basura agotadas.")]


class Command(BaseCommand):
    help = "Carga datos ficticios de demostración (clientes, personal, servicios, supervisiones e incidencias)."

    def add_arguments(self, parser):
        parser.add_argument("--reiniciar", action="store_true", help="Borra los datos de negocio existentes antes de cargar")

    @transaction.atomic
    def handle(self, *args, **o):
        if Cliente.objects.exists() and not o["reiniciar"]:
            self.stdout.write("Ya existen datos; no se cargó la demostración (use --reiniciar para reemplazarlos).")
            return
        if o["reiniciar"]:
            for m in (Seguimiento, Incidencia, Supervision, Asignacion, HistorialEstado, Servicio, DocumentoTrabajador, Trabajador, Contrato, Contacto, Cliente):
                m.objects.all().delete()
        call_command("crear_roles", verbosity=0)
        random.seed(2026)
        marca = timezone.now()
        clave = os.environ.get("DEMO_CLAVE", "SgiDemo-2026!")
        User = get_user_model()

        def usuario(nombre, rol, nom, ape):
            u, creado = User.objects.get_or_create(username=nombre, defaults={"first_name": nom, "last_name": ape, "email": f"{nombre}@ejemplo.pe"})
            if creado:
                u.set_password(clave)
                u.save()
            u.groups.set([Group.objects.get(name=rol)])
            return u

        usuario("admin.demo", R.ADMIN, "Administrador", "Demo")
        usuario("gerencia.demo", R.GERENCIA, "Patrocinadora", "Demo")
        jefe = usuario("jefe.operaciones", R.JEFE_OP, "Jefe de operaciones", "Demo")
        sups = [usuario(f"supervisor{i}", R.SUPERVISOR, "Supervisor", str(i)) for i in (1, 2, 3)]
        usuario("comercial.demo", R.COMERCIAL, "Asistente comercial", "Demo")
        usuario("rrhh.demo", R.RRHH, "Analista de RR. HH.", "Demo")
        operativos = [usuario(f"operativo{i}", R.OPERATIVO, "Operario", str(i)) for i in (1, 2, 3, 4)]

        hoy = timezone.localdate()
        clientes, equipos = [], []
        k = 0
        for i, (rs, ruc, rubro, distrito, tipo, dire, hi, hf) in enumerate(CLIENTES):
            c = Cliente.objects.create(razon_social=rs, ruc=ruc, rubro=rubro, distrito=distrito, direccion=dire,
                                       telefono=f"01 {random.randint(200, 799)} {random.randint(1000, 9999)}", email=f"contacto{i + 1}@cliente-demo.pe")
            Contacto.objects.create(cliente=c, nombre=f"{NOMBRES[i + 3]} {APELLIDOS[i + 5].split()[0]}", cargo="Administrador(a) de sede",
                                    telefono=f"9{random.randint(10000000, 99999999)}", email=f"sede{i + 1}@cliente-demo.pe")
            fin = hoy + timedelta(days=[12, 25, 180, 300, -5, 90, 45, 210][i])
            Contrato.objects.create(cliente=c, codigo=f"CT-2026-{i + 1:03d}", descripcion=f"Servicio de {dict(Servicio.TIPOS)[tipo].lower()} en {dire}",
                                    fecha_inicio=fin - timedelta(days=365), fecha_fin=fin,
                                    monto_mensual=Decimal(random.choice([3800, 4500, 5200, 6100, 7400, 2900])))
            equipo = []
            for _ in range(3):
                t = Trabajador.objects.create(codigo=f"T-{k + 1:03d}", nombres=NOMBRES[k], apellidos=APELLIDOS[k],
                                              cargo={"conserjeria": "Conserje", "mantenimiento": "Técnico de mantenimiento", "jardineria": "Jardinero"}.get(tipo, "Operario de limpieza"),
                                              fecha_ingreso=hoy - timedelta(days=random.randint(90, 1500)),
                                              dni=f"{random.randint(40000000, 79999999)}", telefono=f"9{random.randint(10000000, 99999999)}",
                                              direccion=f"Jr. Ficticio {random.randint(100, 999)}, {random.choice(['Comas', 'San Juan de Lurigancho', 'Ate', 'Villa El Salvador'])}",
                                              fecha_nacimiento=f"{random.randint(1, 28):02d}/{random.randint(1, 12):02d}/{random.randint(1975, 2002)}",
                                              contacto_emergencia=f"Familiar · 9{random.randint(10000000, 99999999)}",
                                              usuario=operativos[k] if k < len(operativos) else None)
                DocumentoTrabajador.objects.create(trabajador=t, tipo="salud", descripcion="Certificado de aptitud médica",
                                                   fecha_emision=hoy - timedelta(days=330), fecha_vencimiento=hoy + timedelta(days=[35, 12, 120, -3, 200, 60][k % 6]))
                DocumentoTrabajador.objects.create(trabajador=t, tipo="sst", descripcion="Inducción en seguridad y salud en el trabajo",
                                                   fecha_emision=hoy - timedelta(days=200), fecha_vencimiento=hoy + timedelta(days=165))
                equipo.append(t)
                k += 1
            clientes.append((c, tipo, dire, hi, hf))
            equipos.append(equipo)

        servicios = []
        for d in range(-45, 15):
            dia = hoy + timedelta(days=d)
            if dia.weekday() == 6:
                continue
            for i, (c, tipo, dire, hi, hf) in enumerate(clientes):
                if dia.weekday() == 5 and i % 2:
                    continue
                estado = "programado" if d > 0 else ("en_curso" if d == 0 else ("cancelado" if random.random() < 0.03 else "completado"))
                s = Servicio.objects.create(cliente=c, contrato=c.contratos.first(), tipo=tipo, lugar=dire, fecha=dia, hora_inicio=hi, hora_fin=hf,
                                            supervisor=sups[i % 3], estado=estado, creado_por=jefe)
                for t in equipos[i][: 2 if dia.weekday() == 5 else 3]:
                    Asignacion.objects.create(servicio=s, trabajador=t, asignado_por=sups[i % 3])
                if estado in ("completado", "en_curso"):
                    inicio = timezone.make_aware(datetime.combine(dia, hi))
                    HistorialEstado.objects.create(servicio=s, estado_anterior="programado", estado_nuevo="en_curso", usuario=sups[i % 3], fecha=inicio)
                    if estado == "completado":
                        HistorialEstado.objects.create(servicio=s, estado_anterior="en_curso", estado_nuevo="completado", usuario=sups[i % 3],
                                                       fecha=timezone.make_aware(datetime.combine(dia, hf)))
                    if random.random() < 0.65:
                        ok = random.random() > 0.2
                        Supervision.objects.create(servicio=s, supervisor=sups[i % 3], fecha=inicio + timedelta(hours=2),
                                                   asistencia_completa=ok or random.random() > .5, epp_correcto=True,
                                                   protocolo_cumplido=ok or random.random() > .5, insumos_completos=ok,
                                                   calificacion=5 if ok else random.choice([3, 4]), observacion="" if ok else random.choice(OBS))
                servicios.append(s)

        pasados = [s for s in servicios if s.fecha < hoy and s.estado == "completado"]
        ahora = timezone.now()
        for n in range(64):
            s = random.choice(pasados)
            tipo, desc = random.choice(INC)
            reg = timezone.make_aware(datetime.combine(s.fecha, s.hora_inicio)) + timedelta(hours=random.uniform(.5, 5))
            resp = sups[[c for c, *_ in clientes].index(s.cliente) % 3]
            horas = random.choice([3, 6, 10, 18, 22, 26, 30, 36, 44, 52, 70])
            inc = Incidencia.objects.create(cliente=s.cliente, servicio=s, tipo=tipo, prioridad=random.choice(["baja", "media", "media", "alta"]),
                                            descripcion=desc, registrada_por=resp, registrada_en=reg, responsable=resp,
                                            asignada_en=reg + timedelta(minutes=40), atencion_iniciada_en=reg + timedelta(hours=min(horas * .3, 20)),
                                            solucion="Se atendió y el cliente dio conformidad.", atendida_en=reg + timedelta(hours=horas * .9),
                                            cerrada_por=jefe, cerrada_en=reg + timedelta(hours=horas), estado="cerrada")
            Seguimiento.objects.create(incidencia=inc, usuario=resp, fecha=inc.asignada_en, accion="Asignada al supervisor de la sede")
            Seguimiento.objects.create(incidencia=inc, usuario=jefe, fecha=inc.cerrada_en, accion=f"Cierre validado. Tiempo de cierre: {inc.tiempo_cierre_horas} h")
        # incidencias abiertas en distintos momentos del ciclo
        abiertas = [(46, "registrada", "alta"), (27, "asignada", "media"), (8, "en_atencion", "media"), (3, "registrada", "baja"), (30, "atendida", "media")]
        for horas, estado, prio in abiertas:
            c, *_ = random.choice(clientes)
            tipo, desc = random.choice(INC)
            reg = ahora - timedelta(hours=horas)
            inc = Incidencia.objects.create(cliente=c, tipo=tipo, prioridad=prio, descripcion=desc, registrada_por=sups[0], registrada_en=reg, estado=estado,
                                            responsable=sups[1] if estado != "registrada" else None,
                                            asignada_en=reg + timedelta(hours=1) if estado != "registrada" else None,
                                            atencion_iniciada_en=reg + timedelta(hours=2) if estado in ("en_atencion", "atendida") else None,
                                            solucion="Se repuso el material y se verificó con el cliente." if estado == "atendida" else "",
                                            atendida_en=ahora - timedelta(hours=1) if estado == "atendida" else None)
        RegistroAuditoria.objects.filter(fecha__gte=marca).delete()
        RegistroAuditoria.objects.create(usuario_texto="sistema", accion="crear", entidad="demostración",
                                         descripcion="Carga de datos ficticios de demostración")
        self.stdout.write(self.style.SUCCESS(
            f"Demostración cargada: {Cliente.objects.count()} clientes, {Trabajador.objects.count()} trabajadores, "
            f"{Servicio.objects.count()} servicios, {Supervision.objects.count()} supervisiones, {Incidencia.objects.count()} incidencias.\n"
            f"Usuarios de prueba (contraseña «{clave}»): admin.demo, gerencia.demo, jefe.operaciones, supervisor1-3, comercial.demo, rrhh.demo, operativo1-4."))
