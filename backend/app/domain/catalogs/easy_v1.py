"""Catalogo inmutable `easy-v1` del motor determinista de casos (nivel facil).

Solo datos y tipos inmutables de la biblioteca estandar. Las plantillas de texto
usan marcadores `{nombre}` que rellena el motor:

- `{suspect}`, `{role}`, `{place}`, `{object}`, `{victim}`
- `{start}`, `{end}` (intervalos), `{beneficiary}`, `{reason}`

Convencion: todo campo llamado `id` o que termina en `_id` / `_ids` es un
identificador de catalogo. Los identificadores de lugar son compartidos por todos
los escenarios, de modo que un metodo declara los lugares compatibles una sola vez.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

CATALOG_VERSION = "easy-v1"

# Franjas de la hora real del robo: rejilla de 15 min entre 19:00 y 22:00 (plan s3).
_THEFT_TIME_SLOTS = 13

SELF_BENEFICIARY = "el propio sospechoso"


@dataclass(frozen=True)
class StolenObject:
    id: str
    name: str


@dataclass(frozen=True)
class PlaceTemplate:
    id: str
    name: str
    base_description: str


@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    victim_relation: str
    objects: tuple[StolenObject, ...]
    roles: tuple[str, ...]
    places: tuple[PlaceTemplate, ...]


@dataclass(frozen=True)
class MethodTemplate:
    id: str
    text: str
    compatible_place_ids: tuple[str, ...]
    trace_template: str
    link_kind: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class MotiveTemplate:
    id: str
    text: str
    beneficiary: str
    reason: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class EvidenceTemplate:
    id: str
    kind: str
    text: str


@dataclass(frozen=True)
class TextTemplate:
    id: str
    text: str


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        id="museum",
        name="Museo de Artes Plásticas Almenar",
        victim_relation="directora del museo",
        objects=(
            StolenObject("painting", "la pintura «Marea Alta»"),
            StolenObject("sculpture", "la escultura de bronce «El Viajero»"),
            StolenObject("mask", "la máscara ceremonial de jade"),
        ),
        roles=(
            "Guardia de sala",
            "Restaurador de obras",
            "Guía de visitas",
            "Técnico de iluminación",
            "Encargado de mantenimiento",
            "Personal de limpieza",
            "Archivista",
            "Transportista de arte",
        ),
        places=(
            PlaceTemplate(
                "main_hall",
                "Sala Principal",
                "Amplio vestíbulo de suelo de mármol, con bancos de madera y paneles "
                "que orientan a los visitantes.",
            ),
            PlaceTemplate(
                "secure_room",
                "Cámara de Colecciones Selectas",
                "Habitación de muros gruesos y luz tenue donde se conservan las "
                "piezas más valiosas del museo.",
            ),
            PlaceTemplate(
                "office",
                "Despacho de Dirección",
                "Estancia silenciosa con escritorio de roble, estanterías llenas de "
                "catálogos y un sofá de cuero.",
            ),
            PlaceTemplate(
                "storage",
                "Depósito de Obras",
                "Nave fría con estanterías metálicas, cajas de embalaje y obras "
                "envueltas en tela.",
            ),
            PlaceTemplate(
                "service_corridor",
                "Pasillo de Servicio",
                "Corredor estrecho de paredes lisas que comunica las salas con la "
                "cocina y los montacargas.",
            ),
            PlaceTemplate(
                "outdoor_area",
                "Patio de Esculturas",
                "Patio abierto con esculturas de piedra, macetas de gran tamaño y un "
                "pequeño estanque.",
            ),
        ),
    ),
    Scenario(
        id="mansion",
        name="Mansión Villaverde",
        victim_relation="propietaria de la mansión",
        objects=(
            StolenObject("watch", "el reloj de bolsillo de oro"),
            StolenObject("necklace", "el collar de perlas de la familia"),
            StolenObject("violin", "el violín antiguo del salón de música"),
        ),
        roles=(
            "Mayordomo",
            "Ama de llaves",
            "Chófer",
            "Jardinero",
            "Jefe de cocina",
            "Secretario personal",
            "Amigo de la familia",
            "Tutor de los hijos",
        ),
        places=(
            PlaceTemplate(
                "main_hall",
                "Vestíbulo Principal",
                "Recibidor de techos altos con una gran escalera de caracol y retratos "
                "de familia en las paredes.",
            ),
            PlaceTemplate(
                "secure_room",
                "Gabinete de Curiosidades",
                "Sala pequeña y cerrada con vitrinas de cristal, terciopelo verde y "
                "una lámpara de bronce.",
            ),
            PlaceTemplate(
                "office",
                "Estudio del Propietario",
                "Despacho forrado de madera oscura con un escritorio antiguo, libros "
                "encuadernados y olor a tabaco de pipa.",
            ),
            PlaceTemplate(
                "storage",
                "Bodega",
                "Sótano fresco de bóveda de ladrillo, con barricas, estantes de botellas "
                "y una escalera de piedra.",
            ),
            PlaceTemplate(
                "service_corridor",
                "Pasillo de la Servidumbre",
                "Galería sencilla y bien iluminada que une la cocina con los salones "
                "sin pasar por las estancias nobles.",
            ),
            PlaceTemplate(
                "outdoor_area",
                "Jardín de Invierno",
                "Invernadero de hierro y vidrio lleno de palmeras, helechos y sillas de "
                "mimbre.",
            ),
        ),
    ),
    Scenario(
        id="hotel",
        name="Hotel Costanera",
        victim_relation="gerente del hotel",
        objects=(
            StolenObject("jewel_case", "el maletín de joyas de una huésped"),
            StolenObject("lobby_art", "el cuadro del vestíbulo"),
            StolenObject("silverware", "la vajilla de plata del salón de banquetes"),
        ),
        roles=(
            "Recepcionista",
            "Botones",
            "Jefe de seguridad",
            "Camarera de pisos",
            "Jefe de cocina",
            "Conserje",
            "Técnico de mantenimiento",
            "Encargado de lavandería",
        ),
        places=(
            PlaceTemplate(
                "main_hall",
                "Recepción",
                "Mostrador de madera pulida frente a una puerta giratoria, con sillones "
                "bajos y un reloj de pared.",
            ),
            PlaceTemplate(
                "secure_room",
                "Sala de Cajas de Seguridad",
                "Cuarto de paredes metálicas con casilleros numerados por huésped y una "
                "única mesa de trabajo.",
            ),
            PlaceTemplate(
                "office",
                "Oficina de Administración",
                "Oficina luminosa con archivadores grises, una fotocopiadora y una "
                "cafetera siempre encendida.",
            ),
            PlaceTemplate(
                "storage",
                "Almacén de Lavandería",
                "Local cálido y húmedo con montones de sábanas dobladas, cestos de "
                "mimbre y olor a jabón.",
            ),
            PlaceTemplate(
                "service_corridor",
                "Corredor de Servicio",
                "Pasaje de techo bajo con suelo de goma que recorre la planta y lleva "
                "a los ascensores del personal.",
            ),
            PlaceTemplate(
                "outdoor_area",
                "Terraza Panorámica",
                "Terraza con vistas al mar, mesas redondas de hierro y farolillos "
                "colgados entre las columnas.",
            ),
        ),
    ),
    Scenario(
        id="auction_house",
        name="Casa de Subastas Ardiles",
        victim_relation="dueña de la casa de subastas",
        objects=(
            StolenObject("ring", "el anillo de zafiro del lote principal"),
            StolenObject("manuscript", "el manuscrito iluminado del lote estrella"),
            StolenObject("vase", "el jarrón de porcelana de la dinastía Ming"),
        ),
        roles=(
            "Subastador",
            "Tasador",
            "Catalogador",
            "Transportista",
            "Vigilante nocturno",
            "Asistente administrativo",
            "Cliente habitual",
            "Fotógrafo de lotes",
        ),
        places=(
            PlaceTemplate(
                "main_hall",
                "Sala de Exhibición",
                "Salón diáfano de paredes blancas con focos en el techo y filas de "
                "sillas tapizadas en azul.",
            ),
            PlaceTemplate(
                "secure_room",
                "Cámara Acorazada",
                "Habitación sin ventanas de puerta gruesa, estantes de acero y una "
                "mesa cubierta con paño oscuro.",
            ),
            PlaceTemplate(
                "office",
                "Oficina de Tasaciones",
                "Despacho ordenado con lupas, balanzas de precisión y carpetas "
                "etiquetadas por colores.",
            ),
            PlaceTemplate(
                "storage",
                "Almacén de Lotes",
                "Galpón amplio con estanterías hasta el techo, cajas numeradas y una "
                "carretilla en el centro.",
            ),
            PlaceTemplate(
                "service_corridor",
                "Pasillo de Carga",
                "Corredor ancho de suelo de cemento que lleva desde la sala de "
                "exhibición hasta el muelle trasero.",
            ),
            PlaceTemplate(
                "outdoor_area",
                "Patio de Entrada",
                "Patio empedrado con una fuente seca, bancos de hierro y una verja "
                "que da a la calle.",
            ),
        ),
    ),
)

PERSON_NAMES: tuple[str, ...] = (
    "Valeria Montoya",
    "Ignacio Barrera",
    "Elena Quiroga",
    "Rodrigo Ferrer",
    "Camila Bustos",
    "Gaspar Linares",
    "Irene Salvatierra",
    "Mateo Cordero",
    "Lucía Arriaga",
    "Héctor Pardo",
    "Natalia Ibáñez",
    "Joaquín Mena",
    "Renata Ocampo",
    "Emilio Sandoval",
    "Beatriz Lozada",
    "Andrés Vidal",
    "Carla Echeverría",
    "Julián Tapia",
    "Olivia Duarte",
    "Facundo Navarro",
    "Leonor Cisneros",
    "Sebastián Aguirre",
    "Daniela Peralta",
    "Víctor Montenegro",
    "Adriana Zubiri",
    "Esteban Calvo",
    "Teresa Landaeta",
    "Gonzalo Pinedo",
)

METHODS: tuple[MethodTemplate, ...] = (
    MethodTemplate(
        id="forced_lock",
        text="Forzó la cerradura del recinto con una ganzúa y salió con la pieza oculta "
        "bajo la ropa.",
        compatible_place_ids=("secure_room", "storage", "office"),
        trace_template="En el suelo de {place} quedaron virutas metálicas de una "
        "ganzúa, herramienta propia de {role}.",
        link_kind="role",
        keywords=("cerradura", "ganzúa"),
    ),
    MethodTemplate(
        id="duplicate_key",
        text="Usó una llave duplicada, hecha a escondidas, para entrar sin forzar nada "
        "y volver a cerrar.",
        compatible_place_ids=("office", "storage", "secure_room"),
        trace_template="Junto a la entrada de {place} apareció un molde de cera con la "
        "forma de una llave, material que maneja {role}.",
        link_kind="role",
        keywords=("llave duplicada", "copia de llave"),
    ),
    MethodTemplate(
        id="disabled_alarm",
        text="Desactivó el sistema de alarma con un código de mantenimiento antes de "
        "sacar el objeto del lugar.",
        compatible_place_ids=("service_corridor", "secure_room", "main_hall"),
        trace_template="El panel de {place} muestra un acceso con código de "
        "mantenimiento, clave que solo conoce {role}.",
        link_kind="role",
        keywords=("alarma", "código de mantenimiento"),
    ),
    MethodTemplate(
        id="service_window",
        text="Entró por la ventana de servicio desde el exterior y salió por el mismo "
        "camino con el objeto.",
        compatible_place_ids=("outdoor_area", "service_corridor", "storage"),
        trace_template="Cerca de {place} había barro fresco y un marco desencajado, "
        "con restos de un guante de trabajo de {role}.",
        link_kind="role",
        keywords=("ventana de servicio", "marco desencajado"),
    ),
    MethodTemplate(
        id="cleaning_cart",
        text="Escondió el objeto dentro de un carrito de limpieza y lo sacó del "
        "edificio a la vista de todos.",
        compatible_place_ids=("service_corridor", "main_hall", "storage"),
        trace_template="En {place} quedó una marca de ruedas pesadas y un trozo de "
        "tela que usa {role}.",
        link_kind="role",
        keywords=("carrito de limpieza", "escondido"),
    ),
    MethodTemplate(
        id="replica_swap",
        text="Sustituyó la pieza original por una réplica casi idéntica para ganar "
        "tiempo antes de ser descubierto.",
        compatible_place_ids=("main_hall", "secure_room", "office"),
        trace_template="En {place} se encontró un resto de pintura y de yeso, "
        "materiales del oficio de {role}.",
        link_kind="role",
        keywords=("réplica", "sustituyó"),
    ),
)

MOTIVES: tuple[MotiveTemplate, ...] = (
    MotiveTemplate(
        id="gambling_debt",
        text="Necesitaba dinero con urgencia para saldar una deuda de apuestas con "
        "un prestamista.",
        beneficiary="un prestamista que lo presionaba",
        reason="una deuda de apuestas que debía saldar con urgencia",
        keywords=("deuda", "apuestas"),
    ),
    MotiveTemplate(
        id="disputed_inheritance",
        text="Quería compensarse por una herencia que creía injustamente repartida "
        "entre la familia.",
        beneficiary=SELF_BENEFICIARY,
        reason="una herencia que consideraba mal repartida",
        keywords=("herencia", "testamento"),
    ),
    MotiveTemplate(
        id="unfair_dismissal",
        text="Guardaba rencor por un despido sin indemnización y quería cobrarse lo "
        "que le debían.",
        beneficiary=SELF_BENEFICIARY,
        reason="un despido sin indemnización que consideraba injusto",
        keywords=("despido", "indemnización"),
    ),
    MotiveTemplate(
        id="blackmail",
        text="Actuó bajo un chantaje: alguien lo amenazaba con revelar un secreto "
        "si no entregaba la pieza.",
        beneficiary="la persona que lo amenazaba",
        reason="un chantaje que lo obligaba a entregar la pieza",
        keywords=("chantaje", "amenaza"),
    ),
    MotiveTemplate(
        id="private_resale",
        text="Tenía un comprador privado dispuesto a pagar una fortuna por la pieza "
        "en una reventa discreta.",
        beneficiary="un comprador privado",
        reason="un acuerdo de reventa con un comprador privado",
        keywords=("reventa", "comprador"),
    ),
    MotiveTemplate(
        id="revenge",
        text="Buscaba venganza por una humillación pública sufrida delante de sus "
        "compañeros de trabajo.",
        beneficiary=SELF_BENEFICIARY,
        reason="una humillación pública que no había perdonado",
        keywords=("venganza", "humillación"),
    ),
    MotiveTemplate(
        id="family_medical_costs",
        text="Quería pagar el tratamiento médico de un familiar enfermo que su "
        "sueldo no podía cubrir.",
        beneficiary="un familiar enfermo",
        reason="los gastos médicos de un familiar enfermo",
        keywords=("tratamiento médico", "familiar enfermo"),
    ),
)

EVIDENCE_TEMPLATES: tuple[EvidenceTemplate, ...] = (
    EvidenceTemplate(
        "presence_camera",
        "presence",
        "La cámara de {place} registró a {suspect} entre las {start} y las {end}.",
    ),
    EvidenceTemplate(
        "presence_log",
        "presence",
        "El registro de accesos de {place} anota la entrada de {suspect} a las {start}.",
    ),
    EvidenceTemplate(
        "presence_witness",
        "presence",
        "Un empleado recuerda haber cruzado a {suspect} en {place} hacia las {start}.",
    ),
    EvidenceTemplate(
        "trace_generic",
        "method_trace",
        "{trace}",
    ),
    EvidenceTemplate(
        "trace_report",
        "method_trace",
        "El informe de la inspección de {place} señala lo siguiente: {trace}",
    ),
    EvidenceTemplate(
        "motive_document",
        "motive",
        "Entre los papeles de {place} hay un documento sobre {reason}, relacionado "
        "con {suspect}.",
    ),
    EvidenceTemplate(
        "motive_message",
        "motive",
        "En {place} apareció una nota de {suspect} que menciona {reason}, con "
        "{beneficiary} como posible beneficiario.",
    ),
    EvidenceTemplate(
        "exculpatory_camera",
        "exculpatory",
        "La cámara de {place} muestra a {suspect} allí durante todo el intervalo "
        "entre las {start} y las {end}.",
    ),
    EvidenceTemplate(
        "exculpatory_log",
        "exculpatory",
        "El registro de {place} confirma que {suspect} permaneció en ese lugar entre "
        "las {start} y las {end}.",
    ),
    EvidenceTemplate(
        "exculpatory_witness",
        "exculpatory",
        "Varias personas vieron a {suspect} en {place} de forma continua entre las "
        "{start} y las {end}.",
    ),
)

ALIBI_TEMPLATES: tuple[TextTemplate, ...] = (
    TextTemplate(
        "alibi_stayed",
        "Estuve en {place} entre las {start} y las {end}, sin moverme de allí.",
    ),
    TextTemplate(
        "alibi_working",
        "Me encontraba en {place} ocupándome de mis tareas entre las {start} y las {end}.",
    ),
    TextTemplate(
        "alibi_resting",
        "Pasé ese rato en {place}, tranquilo, entre las {start} y las {end}.",
    ),
)

SECRET_TEMPLATES: tuple[TextTemplate, ...] = (
    TextTemplate(
        "secret_job_offer",
        "Guarda en privado que negoció en secreto una oferta de empleo de la competencia.",
    ),
    TextTemplate(
        "secret_personal_loan",
        "Prefiere que nadie sepa que pidió un préstamo personal a un compañero.",
    ),
    TextTemplate(
        "secret_romance",
        "Mantiene una relación sentimental con un compañero y quiere que siga oculta.",
    ),
    TextTemplate(
        "secret_old_mistake",
        "Cometió un error grave hace meses y lo ocultó a sus superiores.",
    ),
)


def estimate_combinatorial_space() -> int:
    """Cota informativa del numero de casos distintos que el catalogo permite.

    Producto de elecciones independientes: por escenario, objeto, ordenacion de 3
    roles, eleccion de 4 lugares y su asignacion de funciones; ademas, nombres
    ordenados para victima y 3 sospechosos, culpable, metodo, motivo y hora.
    Es una estimacion determinista, no un recuento exacto de casos validos.
    """
    names = math.perm(len(PERSON_NAMES), 4)
    per_case = len(METHODS) * len(MOTIVES) * 3 * _THEFT_TIME_SLOTS
    total = 0
    for scenario in SCENARIOS:
        roles = math.perm(len(scenario.roles), 3)
        places = math.comb(len(scenario.places), 4) * math.perm(4, 4)
        total += len(scenario.objects) * roles * places
    return total * names * per_case
