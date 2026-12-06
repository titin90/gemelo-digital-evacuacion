"""Configuración de escenarios: clase Escenario y carga/guardado JSON."""
import json
from copy import deepcopy
from pathlib import Path

SCENARIOS_DIR = Path(__file__).resolve().parents[2] / "scenarios"
COMPORTAMIENTOS = ("pesimista", "base", "optimista")


def _minutos(valor):
    """'180min' -> 180; números se devuelven tal cual."""
    if isinstance(valor, (int, float)):
        return valor
    return int(str(valor).strip().removesuffix("min"))


def cargar_comportamiento(nombre, scenarios_dir=None):
    """Lee scenarios/comportamiento/<nombre>.json (pesimista, base u optimista)."""
    base = Path(scenarios_dir) if scenarios_dir is not None else SCENARIOS_DIR
    path = base / "comportamiento" / f"{nombre}.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {k: v for k, v in data.items() if not k.startswith("_")}


def traducir_comportamiento(c, base=None):
    """Traduce las claves del escenario al formato del simulador.

    Solo traduce las claves presentes en `c`; las demás se ignoran. Si `c` trae solo
    uno de t5/t95, el otro sale de `base` (el comportamiento global del escenario);
    si no hay `base`, no se emite `tiempo_salida`.
    """
    out = {}
    if 'pct_sale_antes_alerta' in c:
        out['pct_sale_antes'] = c['pct_sale_antes_alerta']
    if 'pct_no_sale' in c:
        out['pct_no_sale'] = c['pct_no_sale']
    if 'pct_obedece' in c:
        out['pct_obedece'] = c['pct_obedece']
    if 'proporcion_auto_pie' in c:
        out['proporcion_auto_pie'] = c['proporcion_auto_pie']
    if 'tiempo_salida_t5_min' in c or 'tiempo_salida_t95_min' in c:
        t5 = c.get('tiempo_salida_t5_min')
        t95 = c.get('tiempo_salida_t95_min')
        if t5 is None and base is not None:
            t5 = base.get('tiempo_salida_t5_min')
        if t95 is None and base is not None:
            t95 = base.get('tiempo_salida_t95_min')
        if t5 is not None and t95 is not None:
            out['tiempo_salida'] = (t5, t95)
    return out


class Escenario:
    """Representa un escenario: caso, tiempo, grupos de parámetros editables."""

    CAMPOS_GRUPOS = ("red_vial", "poblacion", "generador", "amenaza",
                     "convergencia", "comportamiento", "intervenciones")

    def __init__(self, caso="incendio_2024", hora_alerta="18:37", inicio="17:40",
                 fin="18:40", paso="5min", duracion="180min", paso_simulacion="1min",
                 pct_objetivo=0.90, red_vial=None, poblacion=None, generador=None,
                 amenaza=None, convergencia=None, comportamiento=None,
                 intervenciones=None):
        self.caso = caso
        self.hora_alerta = hora_alerta
        self.inicio = inicio
        self.fin = fin
        self.paso = paso
        self.duracion = duracion
        self.paso_simulacion = paso_simulacion
        self.pct_objetivo = pct_objetivo
        self.red_vial = red_vial or self._defaults_red_vial()
        self.poblacion = poblacion or self._defaults_poblacion()
        self.generador = generador or self._defaults_generador()
        self.amenaza = amenaza or self._defaults_amenaza()
        self.convergencia = convergencia or self._defaults_convergencia()
        self.comportamiento = comportamiento or self._defaults_comportamiento()
        self.intervenciones = intervenciones or self._defaults_intervenciones()

    @staticmethod
    def _defaults_red_vial():
        return {
            "capacidad_por_tipo_via": {},
            "velocidad_por_tipo_via": {},
            "efecto_pendiente": True,
            "vias_solo_peatonales": ["footway", "steps", "pedestrian"],
            "sentidos_transito": True,
            # P7-S1, P7-S2 (conclusiones-datos, punto 7); efecto_pendiente=False los desactiva
            "umbral_pendiente_autos": 0.10,
            "factor_pendiente_autos": 0.5,
            "velocidad_escaleras_ms": 0.5,
            "largo_minimo_pendiente_m": 30,  # resolución del DEM: sin pendientes de ruido en tramos cortos
        }

    @staticmethod
    def _defaults_poblacion():
        # P3-M1, P3-S1, P3-S2, P3-S3 (conclusiones-datos, punto 3)
        return {
            "fuente": "censo_2017",
            "personas_por_vivienda": 3.1,
            "pct_presentes": 1.0,
            "campamentos_modelados": False,  # P8-L1
            "aviso_campamentos": ("No incluye campamentos: en 2024 fueron 2.175 de "
                                  "4.777 techos afectados en Viña."),
            "ajuste_manual_por_sector": {},
            "autos_por_hogar": 1.5,
            "destinos_activos": [],
            "capacidad_destinos": {},
            "m2_por_persona_destino": 2,  # P4-S2: capacidad de un destino = área / 2 m²
        }

    @staticmethod
    def _defaults_generador():
        return {
            "factor_penalizacion": 2.0,
            "limite_lentitud": 1.5,
            "parecido_max": 0.40,
            "k_yen": 20,
            "rutas_por_par": 2,
            "capacidad_minima_cuello": None,
        }

    @staticmethod
    def _defaults_amenaza():
        return {
            "margen_distancia_m": 100,
            "adelantar_minutos": 0,
            "confianza_minima": 0.0,
        }

    @staticmethod
    def _defaults_convergencia():
        return {
            "activa": True,
            "umbral_margen_min": 10,
            "rutas_plan": 3,
            "histeresis": True,
            "cada_min": 1,
            "criterio_desempate": "capacidad",
        }

    @staticmethod
    def _defaults_comportamiento():
        # Escenario "base" del punto 5 (P5-M1, P5-M2, P5-S1, P5-S2)
        return {
            "escenario_comportamiento": "base",
            "pct_sale_antes_alerta": 0.20,
            "pct_no_sale": 0.05,
            "pct_obedece": 0.70,
            "distribucion_salida": "weibull",
            "tiempo_salida_t5_min": 15,
            "tiempo_salida_t95_min": 50,
            "proporcion_auto_pie": 0.30,
            "distancia_salida_espontanea_m": 1000,
            "control_mediana_max_min": 75,
            "comportamiento_ruta_cerrada": "ruta_abierta_mas_cercana",
            "por_sector": {},
            "campamentos_comportamiento": "pesimista",  # P8-S1
        }

    def aplicar_comportamiento(self, nombre, scenarios_dir=None):
        """Reemplaza el grupo comportamiento por uno de los predefinidos
        (pesimista, base, optimista) de scenarios/comportamiento/."""
        valores = cargar_comportamiento(nombre, scenarios_dir)
        self.comportamiento = {**self._defaults_comportamiento(), **self.comportamiento,
                               **valores, "escenario_comportamiento": nombre}
        return self

    def parametros_simulacion(self, semilla=42, subsectores_campamento=()):
        """Traduce el escenario al diccionario de parámetros del simulador."""
        c = self.comportamiento
        globales = traducir_comportamiento(c)
        comportamiento_por_sector = {}
        for sid in subsectores_campamento:
            comportamiento_por_sector[sid] = traducir_comportamiento(
                cargar_comportamiento(c.get("campamentos_comportamiento", "pesimista")))
        for sid, v in (c.get("por_sector") or {}).items():
            comportamiento_por_sector[sid] = {
                **comportamiento_por_sector.get(sid, {}),
                **traducir_comportamiento(v, base=c),
            }
        return {
            "hora_alerta": self.hora_alerta,
            **globales,
            "distribucion_salida": c["distribucion_salida"],
            "pct_presentes": self.poblacion.get("pct_presentes", 1.0),
            "margen_distancia": self.amenaza.get("margen_distancia_m", 100),
            "convergencia": {
                "activa": self.convergencia.get("activa", True),
                "umbral_margen": self.convergencia.get("umbral_margen_min", 10),
                "rutas_plan": self.convergencia.get("rutas_plan", 3),
                "histeresis": self.convergencia.get("histeresis", True),
                "cada_min": self.convergencia.get("cada_min", 1),
            },
            "duracion": _minutos(self.duracion),
            "paso": _minutos(self.paso_simulacion),
            "semilla": semilla,
            "comportamiento_por_sector": comportamiento_por_sector,
        }

    @staticmethod
    def _defaults_intervenciones():
        return {
            "autos_abandonados": True,
            "umbral_saturacion": 1.0,
            "tramos_cortados": [],
        }

    def to_dict(self):
        return {
            "caso": self.caso,
            "hora_alerta": self.hora_alerta,
            "inicio": self.inicio,
            "fin": self.fin,
            "paso": self.paso,
            "duracion": self.duracion,
            "paso_simulacion": self.paso_simulacion,
            "pct_objetivo": self.pct_objetivo,
            "red_vial": deepcopy(self.red_vial),
            "poblacion": deepcopy(self.poblacion),
            "generador": deepcopy(self.generador),
            "amenaza": deepcopy(self.amenaza),
            "convergencia": deepcopy(self.convergencia),
            "comportamiento": deepcopy(self.comportamiento),
            "intervenciones": deepcopy(self.intervenciones),
        }

    @classmethod
    def from_dict(cls, data):
        defaults = cls()
        data = dict(data)
        for grupo in cls.CAMPOS_GRUPOS:
            default_grupo = getattr(defaults, grupo)
            data[grupo] = {**default_grupo, **(data.get(grupo) or {})}
        return cls(**data)


class ConfigEscenario:
    """Carga y guarda el escenario como JSON en scenarios/<nombre>.json."""

    def __init__(self, scenarios_dir=None):
        if scenarios_dir is not None:
            self.scenarios_dir = Path(scenarios_dir)
        else:
            self.scenarios_dir = SCENARIOS_DIR

    def path_for(self, nombre):
        return self.scenarios_dir / f"{nombre}.json"

    def list_scenarios(self):
        if not self.scenarios_dir.exists():
            return []
        return sorted(p.stem for p in self.scenarios_dir.glob("*.json"))

    def load(self, nombre):
        path = self.path_for(nombre)
        with open(path, "r", encoding="utf-8") as f:
            return Escenario.from_dict(json.load(f))

    def save(self, escenario, nombre=None):
        nombre = nombre or escenario.caso
        path = self.path_for(nombre)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(escenario.to_dict(), f, indent=2, ensure_ascii=False)
        return path
