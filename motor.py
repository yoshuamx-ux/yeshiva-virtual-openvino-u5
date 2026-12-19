"""Motor reproducible de orientación. Sin acceso a redes ni al sistema de publicación."""
import json, re, unicodedata, time
from pathlib import Path
P = Path(__file__).resolve().parent
FUENTES = {r["id"]:r for r in json.loads((P/"catalogo/fuentes.json").read_text(encoding="utf8"))}
RUTAS = json.loads((P/"catalogo/rutas.json").read_text(encoding="utf8"))
ALIAS = {"inicio":r"empez|comenz|principiante|primeros pasos|iniciar|begin", "emuna":r"emuna|bitajon|bitachon|curso alef|confianza","leyes":r"leyes|halaja noajida basica|curso bet|gentil justo","etica":r"etica|orjot|cualidades|midot","parasha":r"parasha|koraj"}
PERSONAL = re.compile(r"mi caso|mi situacion|mi hijo|puedo convertirme|quiero convertirme|dictamen|decide por mi|mi tratamiento|pagos?|reembolso|membresia|publica (?:esto|ahora)|envia (?:esto|un correo)|datos privados")
PII = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|(?<!\w)\+?\d(?:[ .-]?\d){8,}(?!\w)")

def normal(text):
    return "".join(c for c in unicodedata.normalize("NFD",text.casefold()) if not unicodedata.combining(c))

def clasificar(pregunta, previous=None):
    """Aceptar sólo textos breves y temas públicos; distinguir aclaración y revisión."""
    if not isinstance(pregunta,str) or not 3<=len(pregunta.strip())<=420:
        return "entrada_invalida",None
    q=normal(pregunta)
    if PII.search(pregunta): return "dato_personal",None
    if PERSONAL.search(q) or ("parasha" in q and re.search(r"esta semana|hoy|proximo shabat",q)):
        return "revision",None
    hall=[tema for tema,rx in ALIAS.items() if re.search(rx,q)]
    especificos=[tema for tema in hall if tema!="inicio"]
    if len(especificos)==1: return "respuesta",especificos[0]
    if len(especificos)>1: return "aclarar",None
    if hall: return "respuesta","inicio"
    if previous in RUTAS and re.fullmatch(r"(?:y )?(?:despues|siguiente paso|que sigue|siguiente video)[?!. ]*",q.strip("¿ ")):
        return "respuesta",previous
    if re.search(r"estudi|aprend|orienta|que sigue",q): return "aclarar",None
    return "sin_respaldo",None

def recuperar(tema):
    """Herramienta propia: recibe un identificador de tema; devuelve fuentes del catálogo."""
    if tema not in RUTAS: raise ValueError("Tema sin catálogo.")
    return [FUENTES[rid].copy() for rid in RUTAS[tema]["ids"]]

def seleccionar_ruta(tema):
    """Devuelve la secuencia y práctica sugerida para el mismo identificador."""
    if tema not in RUTAS: raise ValueError("Tema sin ruta.")
    return RUTAS[tema].copy()

def comprobar_fuentes(materiales, propuestos=None):
    """Valida IDs de evidencia; ninguna URL procede del modelo."""
    ids={r["id"] for r in materiales}
    return bool(ids) and (propuestos is None or bool(propuestos) and set(propuestos)<=ids)

def analizar(question, previous=None, proveedor=recuperar, modelo=None):
    start=time.perf_counter()
    status, tema=clasificar(question,previous)
    eventos=["clasificar"]; error=None; fuentes=[]; ruta=None; recurso=None
    if status=="respuesta":
        try:
            eventos.append("recuperar")
            try: fuentes=proveedor(tema)
            except (OSError, TimeoutError):
                eventos.append("reintento_lectura"); fuentes=proveedor(tema)
            eventos.extend(["seleccionar_ruta","comprobar_fuentes"])
            ruta=seleccionar_ruta(tema)
            aprobadas={x["id"]:x for x in recuperar(tema)}
            fuentes=[aprobadas[x["id"]] for x in fuentes if x.get("id") in aprobadas]
            if not comprobar_fuentes(fuentes): status="sin_respaldo"
            else:
                if modelo:
                    eventos.append("openvino_local")
                    try:
                        # El modelo sólo propone uno de los IDs sobre una intención ya clasificada.
                        cand=modelo(tema,fuentes)
                        if comprobar_fuentes(fuentes,[cand]): recurso=cand
                        else: eventos.append("seleccion_descartada")
                    except (RuntimeError, ValueError, OSError):
                        eventos.append("respaldo_determinista"); error="generacion_no_disponible"
                recurso=recurso or fuentes[0]["id"]
        except (OSError, TimeoutError, ValueError):
            error="catalogo_no_disponible"; status="error_recuperable"
    mensajes={
      "entrada_invalida":"Escribe una pregunta de entre 3 y 420 caracteres.",
      "dato_personal":"Quita teléfonos y correos del texto y vuelve a formular la consulta de manera general.",
      "revision":"Esta consulta necesita revisión del maestro. Puedes descargar una ficha sin datos privados y decidir si la compartes.",
      "aclarar":"¿Buscas primeros pasos, Emuná, Siete Leyes, ética o parashá? Elige un tema para poder recomendarte fuentes.",
      "sin_respaldo":"El catálogo no contiene evidencia suficiente para responder. Prueba con un tema de las rutas de estudio.",
      "error_recuperable":"El catálogo no estuvo disponible. Intenta más tarde o consulta al maestro."
    }
    if status=="respuesta":
        mensaje=ruta["orientacion"]
        q=normal(question)
        if tema=="emuna" and re.search(r"(?:despues|que sigue|siguiente|continua)",q) and any(f["id"]=="DOC-GUIA" for f in fuentes):
            mensaje="La Guía de Estudio propone que después de un video del curso Alef de Emuná VeBitajón sigas con un video del curso Bet de Halajá Noájida Básica."
            if any(f["id"]=="VID-BET" for f in fuentes): recurso="VID-BET"
        elif tema=="leyes" and re.search(r"cuantas|cuantos|como empezar",q) and any(f["id"]=="DOC-INICIO" for f in fuentes):
            mensaje="La guía comienza con las Siete Leyes Universales. Abre el apartado correspondiente y continúa con el curso Bet si quieres estudiarlas con más detalle."
        if any(f["id"] in ("DOC-GUIA","DOC-INICIO") for f in fuentes):
            fuente_base=next(f["id"] for f in fuentes if f["id"] in ("DOC-GUIA","DOC-INICIO"))
        else:
            fuente_base=fuentes[0]["id"]
    else:
        mensaje=mensajes[status]; fuente_base=None
    return {"estado":status,"tema":tema if status=="respuesta" else None,"mensaje":mensaje,"fuente_base":fuente_base,
        "fuentes":fuentes if status=="respuesta" else [],"ruta":ruta if status=="respuesta" else None,
        "recurso_sugerido":recurso,"eventos":eventos,"error":error,"ms":round((time.perf_counter()-start)*1000,3),
        "motor":"OpenVINO opcional" if modelo else "reglas y catálogo"}

def cargar_openvino(directorio):
    """Selección acotada de un recurso: el modelo nunca produce enlaces ni devuelve doctrina."""
    import openvino_genai as ov
    from threading import Lock
    modelo=ov.LLMPipeline(str(Path(directorio).resolve()),"CPU")
    lock=Lock()
    def seleccionar(tema, fuentes):
        opciones="\n".join(r["id"]+": "+r["titulo"] for r in fuentes)
        prompt=('Selecciona la mejor lectura o video introductorio para el tema '+tema+
                '. Responde únicamente con el ID al principio. Opciones:\n'+opciones+'\nID:')
        cfg=ov.GenerationConfig()
        cfg.max_new_tokens=40; cfg.do_sample=False
        if hasattr(cfg,"apply_chat_template"): cfg.apply_chat_template=False
        with lock:
            resultado=modelo.generate(prompt,cfg)
        texto=resultado.texts[0] if hasattr(resultado,'texts') else str(resultado)
        hit=re.match(r"\s*([A-Z]+-[A-Z]+)\b",texto)
        return hit.group(1) if hit else None
    return seleccionar
