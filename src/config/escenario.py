"""Configuración de escenarios: clase Escenario y carga/guardado JSON."""
import json
from copy import deepcopy
from pathlib import Path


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
        }

    @staticmethod
    def _defaults_poblacion():
        return {
            "fuente": "censo_2024",
            "personas_por_vivienda": 3.5,
            "ajuste_manual_por_sector": {},
            "autos_por_hogar": 1.5,
            "destinos_activos": [],
            "capacidad_destinos": {},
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
            "umbral_margen_min": 10,
            "rutas_plan": 3,
            "histeresis": True,
            "criterio_desempate": "capacidad",
        }

    @staticmethod
    def _defaults_comportamiento():
        return {
            "pct_sale_antes_alerta": 0.35,
            "pct_no_sale": 0.05,
            "pct_obedece": 0.70,
            "tiempo_salida_min_min": 15,
            "tiempo_salida_min_max": 50,
            "proporcion_auto_pie": 0.30,
            "comportamiento_ruta_cerrada": "ruta_abierta_mas_cercana",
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
            self.scenarios_dir = Path(__file__).resolve().parents[2] / "scenarios"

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
