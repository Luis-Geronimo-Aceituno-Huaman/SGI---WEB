"""Pruebas automáticas de los criterios de aceptación principales (casos CP y UAT del plan de calidad).

Ejecutar con:  python manage.py test
"""
import gzip
import io
import json
import zipfile
from datetime import date, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from clientes.models import Cliente, Contrato
from core.alertas import alertas_para, procesar_alertas
from core.models import Notificacion
from incidencias.models import Incidencia
from personal.models import Trabajador
from reportes.indicadores import reporte_mensual
from seguridad import roles as R
from seguridad.models import RegistroAuditoria
from servicios.models import Asignacion, Servicio

CLAVE = "Prueba-Segura-2026"


def crear_usuario(nombre, rol):
    u = get_user_model().objects.create_user(nombre, password=CLAVE)
    u.groups.add(Group.objects.get_or_create(name=rol)[0])
    return u


class Base(TestCase):
    def setUp(self):
        self.admin = crear_usuario("admin", R.ADMIN)
        self.sup = crear_usuario("sup", R.SUPERVISOR)
        self.jefe = crear_usuario("jefe", R.JEFE_OP)
        self.rrhh = crear_usuario("rrhh", R.RRHH)
        self.gerencia = crear_usuario("gerencia", R.GERENCIA)
        self.cliente = Cliente.objects.create(razon_social="Cliente de prueba", ruc="20100000001")
        self.t = Trabajador.objects.create(codigo="T-1", nombres="Ana", apellidos="Prueba", cargo="Operaria", dni="12345678", telefono="999888777")

    def entrar(self, u):
        self.client.post("/cuenta/ingresar/", {"username": u.username, "password": CLAVE})


class ClientesTests(Base):
    def test_cp01_ruc_duplicado_se_rechaza(self):
        self.entrar(self.admin)
        r = self.client.post("/clientes/nuevo/", {"razon_social": "Otro", "ruc": "20100000001", "estado": "activo"})
        self.assertContains(r, "Ya existe un cliente registrado con este RUC")
        self.assertEqual(Cliente.objects.count(), 1)

    def test_hu02_aviso_de_contrato_por_vencer(self):
        Contrato.objects.create(cliente=self.cliente, codigo="CT-1", descripcion="x", fecha_inicio=date.today() - timedelta(days=300),
                                fecha_fin=date.today() + timedelta(days=20))
        textos = [a["texto"] for a in alertas_para(self.admin)]
        self.assertTrue(any("CT-1" in t for t in textos))


class SeguridadTests(Base):
    def test_hu14_bloqueo_tras_cinco_intentos(self):
        for _ in range(5):
            self.client.post("/cuenta/ingresar/", {"username": "sup", "password": "incorrecta"})
        r = self.client.post("/cuenta/ingresar/", {"username": "sup", "password": CLAVE})
        self.assertContains(r, "bloqueada")
        self.assertTrue(RegistroAuditoria.objects.filter(accion="bloqueo").exists())

    def test_hu13_supervisor_no_ve_datos_personales(self):
        self.entrar(self.sup)
        r = self.client.get(f"/personal/{self.t.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "12345678")
        self.assertEqual(self.client.get("/personal/nuevo/").status_code, 403)

    def test_rrhh_ve_datos_personales_y_queda_auditado(self):
        self.entrar(self.rrhh)
        r = self.client.get(f"/personal/{self.t.pk}/")
        self.assertContains(r, "12345678")
        self.assertTrue(RegistroAuditoria.objects.filter(accion="ver_datos_personales").exists())

    def test_rq12_datos_personales_cifrados_en_la_base(self):
        from django.db import connection
        with connection.cursor() as c:
            c.execute("SELECT dni FROM personal_trabajador WHERE id = %s", [self.t.pk])
            crudo = c.fetchone()[0]
        self.assertTrue(crudo.startswith("enc$"))
        self.assertNotIn("12345678", crudo)
        self.assertEqual(Trabajador.objects.get(pk=self.t.pk).dni, "12345678")

    def test_hu16_auditoria_registra_valor_anterior(self):
        self.cliente.razon_social = "Cliente renombrado"
        self.cliente.save()
        reg = RegistroAuditoria.objects.filter(accion="modificar", entidad="cliente").first()
        self.assertEqual(reg.cambios["razon_social"]["antes"], "Cliente de prueba")

    def test_sin_sesion_redirige_al_login(self):
        r = self.client.get("/clientes/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/cuenta/ingresar/", r["Location"])


class ServiciosTests(Base):
    def servicio(self, hi, hf):
        return Servicio.objects.create(cliente=self.cliente, tipo="limpieza", lugar="Sede", fecha=date.today(), hora_inicio=hi, hora_fin=hf)

    def test_cp03_no_se_asigna_en_horario_cruzado(self):
        s1, s2 = self.servicio(time(8), time(12)), self.servicio(time(10), time(14))
        Asignacion.objects.create(servicio=s1, trabajador=self.t)
        with self.assertRaises(ValidationError):
            Asignacion(servicio=s2, trabajador=self.t).full_clean()

    def test_horarios_consecutivos_si_se_permiten(self):
        s1, s2 = self.servicio(time(8), time(12)), self.servicio(time(12), time(16))
        Asignacion.objects.create(servicio=s1, trabajador=self.t)
        Asignacion(servicio=s2, trabajador=self.t).full_clean()

    def test_hu05_cambio_de_estado_registra_usuario_y_fecha(self):
        s = self.servicio(time(8), time(12))
        s.cambiar_estado("en_curso", self.sup)
        h = s.historial.first()
        self.assertEqual((h.estado_anterior, h.estado_nuevo, h.usuario), ("programado", "en_curso", self.sup))


class IncidenciasTests(Base):
    def test_cp04_alerta_24h_y_escalamiento_40h(self):
        i24 = Incidencia.objects.create(cliente=self.cliente, tipo="insumo", descripcion="x", registrada_en=timezone.now() - timedelta(hours=25))
        i40 = Incidencia.objects.create(cliente=self.cliente, tipo="insumo", descripcion="y", registrada_en=timezone.now() - timedelta(hours=41))
        procesar_alertas()
        i24.refresh_from_db(); i40.refresh_from_db()
        self.assertIsNotNone(i24.alertada_en)
        self.assertIsNone(i24.escalada_en)
        self.assertIsNotNone(i40.escalada_en)
        self.assertTrue(Notificacion.objects.filter(usuario=self.jefe, nivel="urgente").exists())
        self.assertTrue(Notificacion.objects.filter(usuario=self.gerencia, nivel="urgente").exists())

    def test_hu08_ciclo_completo_y_tiempo_de_cierre(self):
        self.entrar(self.sup)
        self.client.post("/incidencias/nueva/", {"cliente": self.cliente.pk, "tipo": "equipo", "prioridad": "alta", "descripcion": "Lustradora averiada"})
        inc = Incidencia.objects.get()
        Incidencia.objects.filter(pk=inc.pk).update(registrada_en=timezone.now() - timedelta(hours=10))
        self.client.post(f"/incidencias/{inc.pk}/asignar/", {"responsable": self.sup.pk})
        self.client.post(f"/incidencias/{inc.pk}/iniciar/")
        self.client.post(f"/incidencias/{inc.pk}/atender/", {"solucion": "Se reemplazó el equipo"})
        self.client.post(f"/incidencias/{inc.pk}/cerrar/")
        inc.refresh_from_db()
        self.assertEqual(inc.estado, "cerrada")
        self.assertAlmostEqual(inc.tiempo_cierre_horas, 10, delta=0.2)
        self.assertTrue(inc.cerrada_en_meta)
        self.assertTrue(RegistroAuditoria.objects.filter(accion="cerrar_incidencia").exists())

    def test_hu07_responsable_recibe_aviso(self):
        self.entrar(self.jefe)
        self.client.post("/incidencias/nueva/", {"cliente": self.cliente.pk, "tipo": "insumo", "prioridad": "media",
                                                 "descripcion": "Faltan bolsas", "responsable": self.sup.pk})
        self.assertTrue(Notificacion.objects.filter(usuario=self.sup).exists())


class ReportesTests(Base):
    def test_hu10_reporte_coincide_con_registros(self):
        hoy = timezone.localdate()
        for h in (10, 30, 60):
            i = Incidencia.objects.create(cliente=self.cliente, tipo="otro", descripcion="z", registrada_en=timezone.now() - timedelta(hours=h + 1))
            i.estado, i.cerrada_en = "cerrada", i.registrada_en + timedelta(hours=h)
            i.save()
        r = reporte_mensual(hoy.year, hoy.month)
        cierre = r["operativo"]["cierre"]
        cerradas_mes = Incidencia.objects.filter(cerrada_en__month=hoy.month, cerrada_en__year=hoy.year).count()
        self.assertEqual(cierre["cerradas"], cerradas_mes)

    def test_hu12_exportacion_excel(self):
        self.entrar(self.gerencia)
        r = self.client.get("/reportes/exportar/xlsx/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"PK"))


class ExportacionTests(Base):
    def test_hu17_exportacion_completa_incluye_todas_las_tablas(self):
        self.entrar(self.admin)
        r = self.client.get("/exportacion/datos.zip")
        nombres = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
        for t in ("clientes.csv", "contratos.csv", "trabajadores.csv", "servicios.csv", "incidencias.csv", "auditoria.csv"):
            self.assertIn(t, nombres)

    def test_hu15_respaldo_mantiene_datos_cifrados(self):
        self.entrar(self.admin)
        r = self.client.get("/exportacion/respaldo.json.gz")
        datos = json.loads(gzip.decompress(r.content))
        trab = [d for d in datos if d["model"] == "personal.trabajador"][0]
        self.assertTrue(trab["fields"]["dni"].startswith("enc$"))

    def test_gerencia_no_puede_exportar(self):
        self.entrar(self.gerencia)
        self.assertEqual(self.client.get("/exportacion/datos.zip").status_code, 403)
