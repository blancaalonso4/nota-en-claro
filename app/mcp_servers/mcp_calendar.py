"""Servidor MCP de Calendar (FastMCP, stdio).

Permisos mínimos: calendar.app.created (un calendario secundario «Nota en Claro · Estudio» creado por la app: aquí
se lee y se escribe) y calendar.events.freebusy (del calendario principal solo se ve ocupado/libre, sin títulos).
Herramientas: listar_eventos, huecos_libres, crear_eventos_estudio, aplicar_plan_estudio. Nunca se añaden invitados.
Solo se borra en `aplicar_plan_estudio`, con confirmación del estudiante (`confirmado=True`) y solo en el calendario de
la app: su id sale del estado guardado, nunca de un argumento, y jamás puede ser `primary`.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from app.agentes.verificador import MAX_EVENTOS, a_datetime, a_fecha

from . import comun
from .comun import ErrorGoogle, convertir_errores, limpiar_texto, llamar

NOMBRE_CALENDARIO = 'Nota en Claro · Estudio'
INICIO_DIA, FIN_DIA = 8, 22          # ventana de estudio de cada día (hora local)
MAX_PAGINAS_EVENTOS = 20             # tope de páginas (de 2500 eventos) al listar el calendario de la app para sustituir el plan
MIN_HUECO_MIN, MAX_HUECOS = 30, 30   # no se devuelven huecos de menos de 30 min ni más de 30 (ahorra tokens al modelo)
PASO_MIN = 15                        # los huecos de hoy empiezan en el siguiente cuarto de hora estrictamente posterior a «ahora»
DIAS_ES = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
MESES_ES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']


def _siguiente_cuarto(ahora: datetime) -> datetime:
    """Primer múltiplo de 15 min estrictamente posterior a `ahora` (así ningún hueco empieza «ahora» ni antes)."""
    base = ahora.replace(second=0, microsecond=0)
    return base + timedelta(minutes=PASO_MIN - base.minute % PASO_MIN)


class Evento(BaseModel):
    """Una sesión de estudio. Los campos que no estén aquí (invitados, etc.) se descartan al recibir la llamada."""
    titulo: str
    inicio: str      # ISO 8601, por ejemplo 2026-12-02T16:00:00
    fin: str
    descripcion: str | None = None


class ApiCalendar:
    def __init__(self):
        self._cal = None

    @property
    def cal(self):
        self._cal = self._cal or comun.servicio('calendar', 'calendar', 'v3')
        return self._cal


# --- lógica pura (probada sin Google) ---------------------------------------------------------------------------------

def calcular_huecos(ocupado: list[tuple[datetime, datetime]], desde: datetime, hasta: datetime, ahora: datetime,
                    zona: str, inicio_dia: int = INICIO_DIA, fin_dia: int = FIN_DIA,
                    minimo: int = MIN_HUECO_MIN, maximo: int = MAX_HUECOS,
                    inicio_finde: int | None = None, fin_finde: int | None = None) -> list[dict]:
    """Intervalos libres dentro de la ventana de estudio de cada día. Todos empiezan después de `ahora`, sin huecos cortos.
    Sábados y domingos usan `inicio_finde`/`fin_finde`; si faltan, la misma ventana que entre semana.
    Cada hueco lleva un `id` (1, 2, 3…) y su día y horas legibles: el modelo elige huecos por número y no escribe fechas."""
    tz = ZoneInfo(zona)
    ocupado = sorted((a.astimezone(tz), b.astimezone(tz)) for a, b in ocupado)
    desde, hasta = max(desde.astimezone(tz), _siguiente_cuarto(ahora.astimezone(tz))), hasta.astimezone(tz)
    huecos: list[dict] = []
    dia = desde.date()
    while dia <= hasta.date() and len(huecos) < maximo:
        h_ini, h_fin = (inicio_dia, fin_dia) if dia.weekday() < 5 else (inicio_dia if inicio_finde is None else inicio_finde,
                                                                         fin_dia if fin_finde is None else fin_finde)
        ini = max(datetime.combine(dia, time(h_ini), tzinfo=tz), desde)
        fin = min(datetime.combine(dia, time(h_fin), tzinfo=tz), hasta)
        cursor = ini
        for a, b in ocupado:
            if b <= cursor or a >= fin:
                continue
            if a > cursor and (a - cursor) >= timedelta(minutes=minimo):
                huecos.append((cursor, a))
            cursor = max(cursor, b)
        if fin > cursor and (fin - cursor) >= timedelta(minutes=minimo):
            huecos.append((cursor, fin))
        dia += timedelta(days=1)
    return [{'id': i, 'dia': f'{DIAS_ES[a.weekday()]} {a.day} {MESES_ES[a.month - 1]}', 'inicio_hora': f'{a:%H:%M}',
             'fin_hora': f'{b:%H:%M}', 'minutos': int((b - a).total_seconds() // 60),
             'inicio': a.isoformat(), 'fin': b.isoformat()} for i, (a, b) in enumerate(huecos[:maximo], 1)]


def _cuerpo_evento(ev: dict, zona: str) -> dict:
    """Cuerpo del evento construido campo a campo: no existe forma de que entren invitados ni otros campos."""
    ini, fin = a_datetime(ev['inicio'], zona), a_datetime(ev['fin'], zona)
    if fin <= ini:
        raise ErrorGoogle('El fin de un evento debe ser posterior a su inicio.')
    cuerpo = {'summary': limpiar_texto(ev.get('titulo'), 80) or 'Estudio',
              'start': {'dateTime': ini.isoformat(), 'timeZone': zona},
              'end': {'dateTime': fin.isoformat(), 'timeZone': zona}}
    if ev.get('descripcion'):
        cuerpo['description'] = limpiar_texto(ev['descripcion'], 300)
    return cuerpo


# --- servidor ---------------------------------------------------------------------------------------------------------

def construir(api=None, estado_fn=comun.leer_estado, guardar_fn=comun.guardar_estado, ahora_fn=None) -> FastMCP:
    api = api or ApiCalendar()
    mcp = FastMCP('nota-en-claro-calendar')

    def ahora() -> datetime:
        return ahora_fn() if ahora_fn else datetime.now(ZoneInfo(comun.zona_horaria()))

    def asegurar_calendario() -> tuple[str, int]:
        """Id del calendario de la app; lo crea si no existe. Devuelve (id, reintentos)."""
        cal_id = estado_fn().get('calendario_id')
        total = 0
        if cal_id:
            try:
                api.cal.calendars().get(calendarId=cal_id).execute()
                return cal_id, 0
            except Exception:  # noqa: BLE001  (borrado o inaccesible: se crea de nuevo)
                pass
        c, n = llamar(lambda: api.cal.calendars().insert(
            body={'summary': NOMBRE_CALENDARIO, 'timeZone': comun.zona_horaria()}).execute())
        guardar_fn(calendario_id=c['id'])
        return c['id'], total + n

    @mcp.tool()
    @convertir_errores
    def listar_eventos(desde: str, hasta: str) -> dict:
        """Lista los eventos de estudio del calendario «Nota en Claro · Estudio» entre dos fechas (AAAA-MM-DD o ISO)."""
        zona = comun.zona_horaria()
        d, h = a_fecha(desde, zona), a_fecha(hasta, zona)
        cal_id, n0 = asegurar_calendario()
        r, n = llamar(lambda: api.cal.events().list(calendarId=cal_id, timeMin=d.isoformat(), timeMax=h.isoformat(),
                                                    singleEvents=True, orderBy='startTime', maxResults=50).execute())
        eventos = [{'titulo': limpiar_texto(e.get('summary'), 80),
                    'inicio': e.get('start', {}).get('dateTime', e.get('start', {}).get('date', '')),
                    'fin': e.get('end', {}).get('dateTime', e.get('end', {}).get('date', ''))} for e in r.get('items', [])]
        return {'eventos': eventos, 'reintentos': n0 + n}

    @mcp.tool()
    @convertir_errores
    def huecos_libres(desde: str, hasta: str, hora_inicio: int | None = None, hora_fin: int | None = None,
                      hora_inicio_finde: int | None = None, hora_fin_finde: int | None = None) -> dict:
        """Huecos libres para estudiar entre dos fechas, de 8:00 a 22:00, mirando el calendario principal (solo
        ocupado/libre). Las sesiones del plan anterior no cuentan como ocupado. Devuelve intervalos ISO.
        (Solo la primera línea llega al modelo; no se toca porque cambiar su texto hizo que el modelo escribiera «08:00» en «desde».)
        Las cuatro horas opcionales (enteras) fijan la franja de entre semana y la de fin de semana; las pone el programa."""
        zona = comun.zona_horaria()
        horas = {'hora_inicio': hora_inicio, 'hora_fin': hora_fin, 'hora_inicio_finde': hora_inicio_finde, 'hora_fin_finde': hora_fin_finde}
        for a, b in (('hora_inicio', 'hora_fin'), ('hora_inicio_finde', 'hora_fin_finde')):
            for k in (a, b):
                if horas[k] is not None and (isinstance(horas[k], bool) or not isinstance(horas[k], int) or not 0 <= horas[k] <= 24):
                    raise ErrorGoogle('Las horas de la franja de estudio deben ser números enteros entre 0 y 24.')
            if horas[a] is not None and horas[b] is not None and horas[a] >= horas[b]:
                raise ErrorGoogle('En la franja de estudio, la hora de inicio debe ser anterior a la de fin.')
        d, h = a_fecha(desde, zona), a_fecha(hasta, zona)
        n0 = 0
        cuerpo = {'timeMin': d.isoformat(), 'timeMax': h.isoformat(), 'timeZone': zona,
                  'items': [{'id': 'primary'}]}
        r, n = llamar(lambda: api.cal.freebusy().query(body=cuerpo).execute())
        ocupado = []
        for cal, datos in r.get('calendars', {}).items():
            if datos.get('errors'):
                raise ErrorGoogle('No he podido consultar si estás libre en uno de tus calendarios.',
                                  detalle=f'freebusy {cal}: {datos["errors"]}')
            ocupado += [(a_datetime(b['start'], zona), a_datetime(b['end'], zona)) for b in datos.get('busy', [])]
        franja = {'inicio_dia': INICIO_DIA if hora_inicio is None else hora_inicio, 'fin_dia': FIN_DIA if hora_fin is None else hora_fin,
                  'inicio_finde': hora_inicio_finde, 'fin_finde': hora_fin_finde}
        return {'huecos': calcular_huecos(ocupado, d, h, ahora(), zona, **franja), 'reintentos': n0 + n}

    @mcp.tool()
    @convertir_errores
    def crear_eventos_estudio(eventos: list[Evento]) -> dict:
        """Crea eventos de estudio (titulo, inicio, fin en ISO) en el calendario «Nota en Claro · Estudio». Sin invitados."""
        if not eventos or len(eventos) > MAX_EVENTOS:
            raise ErrorGoogle(f'Hay que crear entre 1 y {MAX_EVENTOS} eventos por llamada.')
        zona = comun.zona_horaria()
        cuerpos = []
        for ev in eventos:
            try:
                cuerpos.append(_cuerpo_evento(ev.model_dump(), zona))
            except (KeyError, ValueError, TypeError) as e:
                raise ErrorGoogle('Un evento tiene fechas no válidas (usa ISO 8601).', detalle=str(e)) from e
        cal_id, total = asegurar_calendario()
        creados = []
        for c in cuerpos:
            r, n = llamar(lambda c=c: api.cal.events().insert(calendarId=cal_id, body=c, sendUpdates='none').execute())
            total += n
            creados.append({'id': r.get('id', ''), 'titulo': c['summary'], 'inicio': c['start']['dateTime'],
                            'fin': c['end']['dateTime'], 'url': r.get('htmlLink', '')})
        return {'creados': creados, 'reintentos': total}

    def ids_de_eventos(cal_id: str) -> tuple[list[str], int]:
        """Ids de TODOS los eventos del calendario de la app (también los pasados y los editados a mano)."""
        ids, total, token = [], 0, None
        for _ in range(MAX_PAGINAS_EVENTOS):
            kw = {'calendarId': cal_id, 'maxResults': 2500, 'fields': 'items(id),nextPageToken'}
            if token:
                kw['pageToken'] = token
            r, n = llamar(lambda kw=kw: api.cal.events().list(**kw).execute())
            total += n
            ids += [e['id'] for e in r.get('items', []) if e.get('id')]
            token = r.get('nextPageToken')
            if not token:
                return ids, total
        raise ErrorGoogle('Tu calendario de estudio tiene demasiados eventos para sustituirlo de una vez; no he cambiado nada.')

    @mcp.tool()
    @convertir_errores
    def aplicar_plan_estudio(eventos: list[Evento], confirmado: bool = False) -> dict:
        """Sustituye el plan de estudio: crea los eventos nuevos y borra los antiguos del calendario «Nota en Claro · Estudio».
        Solo la interfaz la llama, tras la confirmación del estudiante (confirmado=True) si ya había eventos."""
        if not eventos or len(eventos) > MAX_EVENTOS:
            raise ErrorGoogle(f'Hay que crear entre 1 y {MAX_EVENTOS} eventos por llamada.')
        zona = comun.zona_horaria()
        cuerpos = []
        for ev in eventos:
            try:
                cuerpos.append(_cuerpo_evento(ev.model_dump(), zona))
            except (KeyError, ValueError, TypeError) as e:
                raise ErrorGoogle('Un evento tiene fechas no válidas (usa ISO 8601).', detalle=str(e)) from e
        cal_id, total = asegurar_calendario()      # el id solo sale del estado guardado, nunca de un argumento
        if not cal_id or cal_id == 'primary':
            raise ErrorGoogle('No toco el calendario principal: el calendario de estudio no es válido.')
        antiguos, n = ids_de_eventos(cal_id)
        total += n
        if antiguos and confirmado is not True:
            return {'aplicado': False, 'existentes': len(antiguos), 'reintentos': total}   # sin tocar nada
        creados = []
        try:
            for c in cuerpos:
                r, n = llamar(lambda c=c: api.cal.events().insert(calendarId=cal_id, body=c, sendUpdates='none').execute())
                total += n
                creados.append({'id': r.get('id', ''), 'titulo': c['summary'], 'inicio': c['start']['dateTime'],
                                'fin': c['end']['dateTime'], 'url': r.get('htmlLink', '')})
        except ErrorGoogle as e:
            for c in creados:       # marcha atrás: se quitan los nuevos y no se borra nada del plan anterior
                try:
                    api.cal.events().delete(calendarId=cal_id, eventId=c['id'], sendUpdates='none').execute()
                except Exception:  # noqa: BLE001
                    pass
            raise ErrorGoogle('No he podido crear el plan nuevo; tu plan anterior sigue igual.', detalle=e.detalle or str(e)) from None
        borrados = no_borrados = 0
        for id_ in antiguos:
            try:
                _, n = llamar(lambda id_=id_: api.cal.events().delete(calendarId=cal_id, eventId=id_, sendUpdates='none').execute())
                total += n
                borrados += 1
            except ErrorGoogle as e:
                if comun._estado_http(e.__cause__) in (404, 410):   # ya no existía: cuenta como borrado
                    borrados += 1
                else:
                    no_borrados += 1
        return {'aplicado': True, 'creados': creados, 'existentes': len(antiguos), 'borrados': borrados,
                'no_borrados': no_borrados, 'calendario_id': cal_id, 'reintentos': total}

    return mcp


if __name__ == '__main__':
    construir().run(transport='stdio')
