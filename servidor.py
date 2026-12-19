"""Inicia exclusivamente en la interfaz local. El navegador nunca recibe llaves."""
import argparse, json, uuid, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from motor import FUENTES,RUTAS,analizar,cargar_openvino
ROOT=Path(__file__).resolve().parent

def servir(puerto, modelo=None, archivo_log=None):
    if archivo_log:
        archivo_log.parent.mkdir(parents=True,exist_ok=True)
    rutas={"/":("index.html","text/html"),"/assets/estilo.css":("estilo.css","text/css"),"/assets/app.js":("app.js","text/javascript")}
    from threading import Lock
    log_lock=Lock()
    class H(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def enviar(self,obj,code=200,type_="application/json"):
            b=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
            self.send_response(code); self.send_header('Content-Type',type_+'; charset=utf-8')
            self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store')
            self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer')
            self.end_headers();self.wfile.write(b)
        def do_GET(self):
            p=urlsplit(self.path).path
            if p in rutas:
                f,m=rutas[p]; return self.enviar((ROOT/"web"/f).read_bytes(),type_=m)
            if p=="/api/catalogo": return self.enviar({"fuentes":list(FUENTES.values()),"rutas":RUTAS})
            if p=="/api/estado": return self.enviar({"servicio":"Yeshivá Noájida","modo":"OpenVINO GenAI / CPU" if modelo else "Catálogo local","escucha":"127.0.0.1","red_externa_en_motor":False})
            return self.enviar({"error":"recurso_inexistente"},404)
        def do_POST(self):
            if urlsplit(self.path).path!="/api/consulta": return self.enviar({"error":"ruta_no_habilitada"},404)
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<3072 or self.headers.get_content_type()!="application/json":
                    return self.enviar({"error":"entrada_invalida"},400)
                obj=json.loads(self.rfile.read(n))
                if not isinstance(obj,dict): return self.enviar({"error":"entrada_invalida"},400)
            except (ValueError,UnicodeError): return self.enviar({"error":"json_invalido"},400)
            result=analizar(obj.get("pregunta"), obj.get("tema_previo") if isinstance(obj.get("tema_previo"),str) else None,modelo=modelo)
            result["id"]=str(uuid.uuid4())
            if archivo_log:
                # Sin texto de consulta, dirección ni datos personales.
                ev={k:result[k] for k in ("id","estado","tema","eventos","error","ms","motor")}
                ev["fuentes"]=[f["id"] for f in result["fuentes"]]
                with log_lock,archivo_log.open("a",encoding="utf8") as f: f.write(json.dumps(ev,ensure_ascii=False)+"\n")
            return self.enviar(result)
    return ThreadingHTTPServer(("127.0.0.1",puerto),H)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--puerto",type=int,default=8765)
    p.add_argument("--modelo",type=Path,help="Carpeta IR descargada, activa OpenVINO CPU.")
    p.add_argument("--log",type=Path,default=ROOT/"datos_locales/auditoria.jsonl")
    conf=p.parse_args()
    t=time.perf_counter()
    modelo=cargar_openvino(conf.modelo) if conf.modelo else None
    print(f"Web local: http://127.0.0.1:{conf.puerto} | "+("OpenVINO GenAI CPU" if modelo else "catálogo sin modelo")+f" | arranque {time.perf_counter()-t:.3f} s",flush=True)
    with servir(conf.puerto,modelo,conf.log) as s:
        try: s.serve_forever()
        except KeyboardInterrupt: pass
