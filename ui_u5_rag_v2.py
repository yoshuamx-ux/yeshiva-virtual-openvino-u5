import html
import json
import os
import re
import sqlite3
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import openvino_genai as ov_genai

PORT = 8787
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PILOTO_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", "YV_PILOTO_001"))
if PILOTO_DIR not in sys.path:
    sys.path.insert(0, PILOTO_DIR)

from herramienta_videoteca import consultar_videoteca_local

DB_PATH = os.path.join(PILOTO_DIR, "biblioteca_piloto.sqlite")
MODEL_DIR = os.environ.get("OPENVINO_MODEL_DIR", r"C:\IA\unidad5\modelos\qwen3-0.6b-int8")
pipe = ov_genai.LLMPipeline(MODEL_DIR, "CPU")
tok = pipe.get_tokenizer()

STOPWORDS = {
    "qué", "que", "cual", "cuál", "cuales", "cuáles", "quién", "quien", "dónde", "donde",
    "cómo", "como", "para", "con", "los", "las", "una", "uno", "sobre", "entre", "esta",
    "este", "son", "fue", "hay", "por", "del", "las", "los", "existe", "diferencia",
}


def clasificar_intencion(texto: str) -> dict:
    t = (texto or "").strip()
    tl = t.lower()
    if any(k in tl for k in ["gracias", "shalom", "adiós", "adios"]):
        return {"intencion": "saludo_despedida", "nombre": "", "consulta": ""}
    if re.match(r"^(?:vivo en|soy de)\s+", tl):
        return {"intencion": "ubicacion_personal", "nombre": "", "consulta": ""}
    m_np = re.match(r"^(?:mi nombre es|me llamo|soy)\s+([A-Za-zÁÉÍÓÚáéíóúÑñÜü]{2,25})(?:\s+y\s+|\s*[,.;]\s*)(.+)$", t, re.I)
    if m_np:
        return {"intencion": "nombre_y_pregunta", "nombre": m_np.group(1).capitalize(), "consulta": m_np.group(2).strip()}
    m_n = re.match(r"^(?:mi nombre es|me llamo|soy)\s+([A-Za-zÁÉÍÓÚáéíóúÑñÜü]{2,25})[.!]?$", t, re.I)
    if m_n:
        return {"intencion": "presentacion_personal", "nombre": m_n.group(1).capitalize(), "consulta": ""}
    if "diferencia" in tl:
        return {"intencion": "comparacion", "nombre": "", "consulta": t}
    if "cuáles" in tl or "cuales" in tl:
        return {"intencion": "enumeracion", "nombre": "", "consulta": t}
    if "quién" in tl or "quien" in tl:
        return {"intencion": "pregunta_biografica", "nombre": "", "consulta": t}
    if "dónde" in tl or "donde" in tl:
        return {"intencion": "consulta_geografica", "nombre": "", "consulta": t}
    return {"intencion": "pregunta_conceptual", "nombre": "", "consulta": t}


def _es_editorial(txt: str) -> bool:
    tl = txt.lower()
    return any(k in tl for k in ["agradecimientos", "patrocinadores", "houston", "cómic", "comic", "isbn", "derechos reservados", "impreso en", "carta al lector", "prefacio"])


def buscar_fragmentos_relevantes(consulta: str, limite: int = 3) -> list[dict]:
    limpia = re.sub(r"[¿?¡!.,;:\"'()]", " ", consulta)
    tokens = [t for t in limpia.split() if len(t) > 2 and t.lower() not in STOPWORDS]
    if not tokens:
        return []
    con = sqlite3.connect(DB_PATH)
    rows = con.execute(
        "SELECT nombre, pagina, texto, bm25(fragmentos_fts) as score FROM fragmentos_fts WHERE fragmentos_fts MATCH ? ORDER BY score LIMIT 15",
        (" OR ".join(tokens[:6]),),
    ).fetchall()
    con.close()
    filtrados = []
    for nom, pag, txt, sc in rows:
        if _es_editorial(txt):
            continue
        filtrados.append({"libro": nom, "pagina": pag, "texto": txt, "bm25": round(sc, 3)})
        if len(filtrados) >= limite:
            break
    return filtrados


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, c, d, t="application/json; charset=utf-8"):
        b = d.encode("utf-8") if isinstance(d, str) else d
        self.send_response(c)
        self.send_header("Content-Type", t)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        if self.path != "/api/u5":
            return self._send(404, '{"error":"not_found"}')
        tam = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(tam) or b"{}")
        q_raw = (body.get("pregunta") or "").strip()
        t0 = time.perf_counter()
        clas = clasificar_intencion(q_raw)
        intencion = clas["intencion"]

        if intencion in ("saludo_despedida", "presentacion_personal", "ubicacion_personal"):
            lat = round(time.perf_counter() - t0, 3)
            return self._send(200, json.dumps({
                "intencion": intencion, "nombre": clas["nombre"], "modo": "reglas",
                "fuentes": [], "latencia_s": lat,
                "respuesta": f"¡Shalom{', ' + clas['nombre'] if clas['nombre'] else ''}! Registro recibido correctamente."
            }, ensure_ascii=False))

        q_doc = clas["consulta"] or q_raw
        frags = buscar_fragmentos_relevantes(q_doc, limite=3)
        videos = consultar_videoteca_local(q_doc, limite=2)

        if not frags:
            lat = round(time.perf_counter() - t0, 3)
            return self._send(200, json.dumps({
                "intencion": intencion, "nombre": clas["nombre"], "modo": "insuficiencia_documental",
                "fuentes": [], "videos": videos, "latencia_s": lat,
                "respuesta": "No se encontró respaldo documental suficiente en la biblioteca institucional."
            }, ensure_ascii=False))

        ctx = "\n".join(f"[{f['libro']} p.{f['pagina']}] {f['texto'][:260]}" for f in frags)
        prompt = f"/no_think\nEres el asistente de la Yeshivá Virtual Breslev (Comunidad Noájida LeV BaSaR). Responde en español claro en 2 oraciones usando EXCLUSIVAMENTE:\n{ctx}\nPregunta: {q_doc}"
        fmt = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True)
        raw = pipe.generate(fmt, max_new_tokens=180)
        clean = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).replace("<think>", "").replace("</think>", "").strip()
        lat = round(time.perf_counter() - t0, 3)
        return self._send(200, json.dumps({
            "modelo": "qwen3-0.6b-int8", "dispositivo": "CPU", "intencion": intencion, "nombre": clas["nombre"],
            "modo": "openvino_rag", "fuentes": [f"{f['libro']} (pág. {f['pagina']}, bm25={f['bm25']})" for f in frags],
            "videos": videos, "latencia_s": lat, "respuesta": clean
        }, ensure_ascii=False))


if __name__ == "__main__":
    print(f"U5 RAG v2 en http://127.0.0.1:{PORT}", flush=True)
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()
