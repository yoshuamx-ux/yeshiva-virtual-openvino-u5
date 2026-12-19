"""Prueba web, API, bloqueo de acción y privacidad de bitácora con servidor real."""
import json, tempfile, sys, threading
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
from servidor import servir
with tempfile.TemporaryDirectory() as d:
    log=Path(d)/"test.jsonl"
    with servir(0,archivo_log=log) as s:
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        baseurl=f"http://127.0.0.1:{s.server_address[1]}"
        def get(path): return urlopen(baseurl+path,timeout=3)
        def post(path,obj):
            with urlopen(Request(baseurl+path,data=json.dumps(obj).encode(),headers={"Content-Type":"application/json"}),timeout=3) as r: return json.load(r)
        with get("/") as r:
            h=r.read().decode()
            for x in ("preguntar","biblioteca","rutas","revision"):assert f'id="{x}"' in h
        with get("/api/estado") as r: assert json.load(r)["escucha"]=="127.0.0.1"
        with get("/api/catalogo") as r: assert len(json.load(r)["fuentes"])==6
        assert post("/api/consulta",{"pregunta":"Quiero estudiar emuná"})["recurso_sugerido"]=="DOC-GUIA"
        cont=post("/api/consulta",{"pregunta":"¿y después?","tema_previo":"emuna"})
        assert cont["tema"]=="emuna" and cont["recurso_sugerido"]=="VID-BET" and cont["fuente_base"]=="DOC-GUIA"
        assert post("/api/consulta",{"pregunta":"Escribe a muestra@example.org sobre Emuná"})["estado"]=="dato_personal"
        assert post("/api/consulta",{"pregunta":"Revisa mi caso de estudio"})["estado"]=="revision"
        try:post("/api/publicar",{"contenido":"texto de prueba"})
        except HTTPError as e: assert e.code==404
        else:raise AssertionError("Existe una ruta de publicación.")
        s.shutdown();t.join(3)
    registros=log.read_text(encoding="utf8")
    assert "muestra@example.org" not in registros and "pregunta" not in registros
    print("HTTP: cuatro secciones, catálogo, respuesta y continuidad. Privacidad y publicación bloqueada: OK.")
    (base/"evidencia"/"Auditoria_HTTP_DEMO.jsonl").write_text(registros,encoding="utf8")
