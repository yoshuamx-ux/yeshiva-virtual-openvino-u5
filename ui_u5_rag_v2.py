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

HTML = """<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Yeshivá Virtual Breslev — U5 RAG V2 (OpenVINO INT8)</title>
<style>
:root{--navy:#101F36;--inst:#203A59;--gold:#B58A3B;--ivory:#FFFDF6}
body{font-family:'Segoe UI',Arial,sans-serif;background:var(--ivory);color:#1f2328;margin:0;padding:20px}
.card{max-width:880px;margin:auto;background:#fff;border:1px solid #d0d7de;border-radius:10px;overflow:hidden;box-shadow:0 4px 14px rgba(16,31,54,.08)}
.hdr{background:var(--navy);color:#fff;padding:20px 24px;border-bottom:4px solid var(--gold)}
.hdr h2{margin:0;font-size:20px}.hdr p{margin:4px 0 0;font-size:13px;color:#E5C582}
.body{padding:22px 24px}.row{display:flex;gap:10px;margin-bottom:14px}
input{flex:1;padding:10px;border:1px solid #cbd5e1;border-radius:6px;font-size:14px}
button{padding:10px 18px;background:var(--inst);color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600}
.box{background:var(--ivory);border:1px solid #cbd5e1;border-left:4px solid var(--gold);border-radius:6px;padding:16px;text-align:justify;line-height:1.6}
.meta{font-size:12px;color:#475569;margin-top:10px}
details{margin-top:10px;font-size:12px}
</style></head><body><div class="card">
<div class="hdr"><h2>ב"ה · Yeshivá Virtual — Comunidad Noájida Breslev (LeV BaSaR)</h2>
<p>Unidad 5 · RAG V2 OpenVINO (qwen3-0.6b-int8 en CPU) + BM25 SQLite FTS5</p></div>
<div class="body">
<div class="row"><input id="q" dir="auto" value="¿Qué es la Emuná?" onkeydown="if(event.key==='Enter')run()"><button onclick="run()">Consultar Localmente</button></div>
<div class="box" id="out">Listo para inferencia 100% local sin conexión a Internet.</div>
</div></div><script>
async function run(){
  document.getElementById('out').innerHTML='Consultando biblioteca local e infiriendo con OpenVINO INT8...';
  const r=await fetch('/api/u5',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pregunta:document.getElementById('q').value})});
  const d=await r.json();
  let h=`<p>${d.respuesta}</p>`;
  if(d.fuentes && d.fuentes.length){h+=`<strong>Fuentes documentales (BM25):</strong><ul>`+d.fuentes.map(f=>`<li>${f}</li>`).join('')+`</ul>`;}
  if(d.videos && d.videos.length){h+=`<strong>Videos relacionados:</strong><ul>`+d.videos.map(v=>`<li>[${v.grupo}] <a href="${v.url}" target="_blank">${v.titulo}</a></li>`).join('')+`</ul>`;}
  document.getElementById('out').innerHTML=`<div>${h}</div><div class="meta"><strong>Modelo:</strong> ${d.modelo||'reglas'} | <strong>Dispositivo:</strong> ${d.dispositivo||'CPU'} | <strong>Intención:</strong> ${d.intencion} | <strong>Modo:</strong> ${d.modo} | <strong>Latencia:</strong> ${d.latencia_s} s</div><details><summary>Ver detalle técnico JSON</summary><pre>${JSON.stringify(d,null,2)}</pre></details>`;
}
</script></body></html>"""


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
    return any(k in tl for k in [
        "agradecimientos", "patrocinadores", "houston", "cómic", "comic", "isbn",
        "derechos reservados", "impreso en", "carta al lector", "prefacio",
        "¡ayayayay!", "{yo tengo fe", "celebrando pésaj"
    ])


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
        tl = txt.lower()
        bonus = -3.0 if any(k in tl for k in ["significa", "es la ", "consiste en", "fe ", "confianza"]) else 0.0
        filtrados.append({"libro": nom, "pagina": pag, "texto": txt, "bm25": round(sc + bonus, 3)})
    filtrados.sort(key=lambda x: x["bm25"])
    return filtrados[:limite]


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

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, HTML, "text/html; charset=utf-8")
        return self._send(404, '{"error":"not_found"}')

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
        en_razonamiento = any(k in clean.lower() for k in ["okay, the user", "let me ", "first, i need", "i should check", "the user is asking", "the user's provided"])
        fallo_enum = (intencion == "enumeracion" and len(re.findall(r"(?:^|\n|\s)[1-7][.)]", clean)) < 5)
        if not clean or en_razonamiento or fallo_enum:
            modo = "recuperacion_extractiva_explicita"
            resumen_frags = " | ".join(f"[{f['libro']} p.{f['pagina']}] {f['texto'][:260].strip()}..." for f in frags)
            resp_final = f"Extractos documentales pertinentes (modo extractivo): {resumen_frags}"
        else:
            modo = "openvino_rag"
            resp_final = clean
        lat = round(time.perf_counter() - t0, 3)
        return self._send(200, json.dumps({
            "modelo": "qwen3-0.6b-int8", "dispositivo": "CPU", "intencion": intencion, "nombre": clas["nombre"],
            "modo": modo, "fuentes": [f"{f['libro']} (pág. {f['pagina']}, bm25={f['bm25']})" for f in frags],
            "videos": videos, "latencia_s": lat, "respuesta": resp_final
        }, ensure_ascii=False))


if __name__ == "__main__":
    print(f"U5 RAG v2 en http://127.0.0.1:{PORT}", flush=True)
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()
