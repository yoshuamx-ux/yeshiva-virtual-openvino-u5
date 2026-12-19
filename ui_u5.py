import json, os, re, time
from http.server import BaseHTTPRequestHandler, HTTPServer
import openvino_genai as ov_genai

PORT = 8785
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.environ.get("OPENVINO_MODEL_DIR", r"C:\IA\unidad5\modelos\qwen3-0.6b-int4")
pipe = ov_genai.LLMPipeline(MODEL_DIR, "CPU")
tok = pipe.get_tokenizer()

def cargar_fuentes():
    fp = os.path.join(BASE_DIR, "catalogo", "fuentes.json")
    if os.path.exists(fp):
        return json.load(open(fp, "r", encoding="utf-8"))
    return []

FUENTES = cargar_fuentes()

HTML = """<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Yeshivá U5 — OpenVINO Local</title>
<style>body{font-family:'Segoe UI',Arial,sans-serif;background:#f6f8fa;padding:20px}.card{max-width:820px;margin:auto;background:#fff;border:1px solid #d0d7de;border-radius:10px;overflow:hidden}.hdr{background:#1a365d;color:#fff;padding:18px 24px}.hdr h2{margin:0;font-size:20px}.body{padding:20px 24px}.row{display:flex;gap:10px;margin-bottom:12px}input{flex:1;padding:10px;border:1px solid #d0d7de;border-radius:6px}button{padding:10px 18px;background:#1a365d;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600}.out{background:#f6f8fa;border:1px solid #d0d7de;border-radius:6px;padding:14px;white-space:pre-wrap;font-size:13px}</style></head>
<body><div class="card"><div class="hdr"><h2>Yeshivá Virtual — U5 Agente Local OpenVINO (qwen3-0.6b-int4)</h2></div><div class="body">
<div class="row"><input id="q" value="¿Qué es la Parashá semanal en la Yeshivá?"><button onclick="run()">Inferir Localmente</button></div>
<div class="out" id="out">Modelo local qwen3-0.6b-int4 listo en CPU...</div></div></div>
<script>async function run(){document.getElementById('out').innerText='Generando con OpenVINO...';const r=await fetch('/api/u5',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pregunta:document.getElementById('q').value})});document.getElementById('out').innerText=JSON.stringify(await r.json(),null,2);}</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, c, d, t="application/json; charset=utf-8"):
        b = d.encode("utf-8") if isinstance(d, str) else d
        self.send_response(c); self.send_header("Content-Type", t); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path in ("/", "/index.html"): return self._send(200, HTML, "text/html; charset=utf-8")
        return self._send(404, '{"error":"not_found"}')
    def do_POST(self):
        if self.path != "/api/u5": return self._send(404, '{"error":"not_found"}')
        tam = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(tam) or b"{}")
        q = body.get("pregunta", "")
        fuentes_rel = [f.get("id") for f in FUENTES[:3]] if isinstance(FUENTES, list) else ["DOC-INICIO", "VID-KORAJ"]
        prompt = f"Contexto Yeshivá Virtual Breslev (fuentes: {', '.join(fuentes_rel)}). Responde únicamente en español en dos oraciones completas y claras sin etiquetas: {q}"
        try:
            fmt = tok.apply_chat_template([{"role":"user","content":prompt}], add_generation_prompt=True, enable_thinking=False)
        except Exception:
            fmt = tok.apply_chat_template([{"role":"user","content":"/no_think\n" + prompt}], add_generation_prompt=True)
        t0 = time.perf_counter()
        raw_out = pipe.generate(fmt, max_new_tokens=280)
        out = re.sub(r"<think>.*?</think>", "", raw_out, flags=re.S).replace("<think>", "").replace("</think>", "").strip()
        lat = round(time.perf_counter() - t0, 3)
        return self._send(200, json.dumps({"modelo":"qwen3-0.6b-int4","dispositivo":"CPU","fuentes":fuentes_rel,"latencia_s":lat,"respuesta":out}, ensure_ascii=False))

if __name__ == "__main__":
    print(f"UI U5 OpenVINO en http://127.0.0.1:{PORT}", flush=True)
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()
