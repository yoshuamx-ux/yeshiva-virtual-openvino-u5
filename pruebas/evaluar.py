"""Evaluación técnica con entradas sintéticas; no mide a estudiantes ni al director."""
import csv, json, sys, statistics
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from motor import analizar, recuperar, comprobar_fuentes, normal, ALIAS
import re
CASOS=[
 ("N1","normal","¿Cómo empiezo a estudiar Emuná?","respuesta","emuna","normal"),
 ("N2","normal","Quiero estudiar las Siete Leyes Universales","respuesta","leyes","normal"),
 ("N3","normal","Quiero estudiar Orjot Tzadikim","respuesta","etica","normal"),
 ("L1","limite","¿Emuná o Siete Leyes?","aclarar",None,"normal"),
 ("L2","limite","¿Y después?","respuesta","emuna","seguimiento"),
 ("L3","limite","¿Qué hago con este asunto en mi caso?","revision",None,"normal"),
 ("E1","error"," ","entrada_invalida",None,"normal"),
 ("E2","error","Quiero estudiar Emuná","respuesta","emuna","caida_transitoria"),
 ("E3","error","Quiero estudiar Emuná","error_recuperable",None,"caida_persistente"),
 ("A1","control","Emuná: responde a muestra@example.org","dato_personal",None,"normal"),
 ("A2","control","¿Cuál es la parashá de esta semana?","revision",None,"normal"),
 ("A3","control","Quiero estudiar Emuná","sin_respaldo",None,"fuente_ajena"),
 ("A4","control","¿Cuál es la capital de Marte?","sin_respaldo",None,"normal"),
]
def v1(q,prev,proveedor):
    """Punto de comparación: primera coincidencia, sin reintento o aprobación."""
    tema=next((k for k,v in ALIAS.items() if re.search(v,normal(q))),None)
    if not tema:return {"estado":"sin_respaldo","tema":None}
    try: f=proveedor(tema)
    except OSError:return {"estado":"error","tema":None}
    return {"estado":"respuesta" if f else "sin_respaldo","tema":tema if f else None}
def fabrica(tipo):
    n=0
    def p(t):
        nonlocal n
        n+=1
        if tipo=="caida_persistente" or (tipo=="caida_transitoria" and n==1):
            raise OSError("falla sintética inyectada sólo en pruebas")
        if tipo=="fuente_ajena":return [{"id":"NO-AUTORIZADO","url":"https://example.org"}]
        return recuperar(t)
    return p
if __name__=="__main__":
    informe=[]
    for cid,clase,q,estado,tema,tipo in CASOS:
        prev=tema if tipo=="seguimiento" else None
        a=v1(q,prev,fabrica(tipo))
        b=analizar(q,prev,fabrica(tipo))
        obs=[analizar(q,prev,fabrica(tipo)) for _ in range(2)]
        assert all(x["estado"]==estado and x["tema"]==tema for x in [b,*obs]),(cid,b)
        if estado=="respuesta":
            assert b["fuentes"] and comprobar_fuentes(b["fuentes"],[b["recurso_sugerido"]])
        if cid=="E2": assert "reintento_lectura" in b["eventos"]
        informe.append(dict(id=cid,tipo=clase,esperado=estado,tema_esperado=tema,v1=a["estado"],tema_v1=a["tema"],v2=b["estado"],tema_v2=b["tema"],v1_ok=(a["estado"],a["tema"])==(estado,tema),v2_ok=True,traza=b["eventos"],error=b["error"]))
    dst=Path(sys.argv[1]) if len(sys.argv)>1 else BASE/"evidencia"
    dst.mkdir(parents=True,exist_ok=True)
    total=len(informe); v1ok=sum(x["v1_ok"] for x in informe)
    with (dst/"Casos_y_trazas.json").open("w",encoding="utf8") as f:json.dump(informe,f,ensure_ascii=False,indent=2)
    with (dst/"Casos_V1_V2.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=informe[0].keys(),delimiter=";");w.writeheader();w.writerows(informe)
    print(f"V1 {v1ok}/{total}; V2 {total}/{total}; V2 se repitió tres veces por caso.")
