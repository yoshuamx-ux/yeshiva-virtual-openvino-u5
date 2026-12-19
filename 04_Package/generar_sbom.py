"""Inventario CycloneDX simple. --entorno registra distribuciones instaladas en el venv activo."""
from pathlib import Path
from importlib import metadata
import argparse, hashlib, json, platform
p=argparse.ArgumentParser()
p.add_argument("--entorno",action="store_true"); p.add_argument("--salida",type=Path,default=Path(__file__).with_name("SBOM_base.cdx.json"))
args=p.parse_args()
root=Path(__file__).resolve().parents[1] / "02_Agent"
items=[{"type":"platform","name":"Python","version":platform.python_version(),"description":"Intérprete usado para generar el inventario. La base no usa dependencias de terceros."}]
for rel in ["motor.py","servidor.py","catalogo/fuentes.json","catalogo/rutas.json","web/index.html","web/app.js","web/estilo.css","U5/politica.json"]:
    items.append({"type":"file","name":rel,"hashes":[{"alg":"SHA-256","content":hashlib.sha256((root/rel).read_bytes()).hexdigest()}]})
if args.entorno:
    items.extend({"type":"library","name":d.metadata["Name"],"version":d.version} for d in sorted(metadata.distributions(),key=lambda d:d.metadata["Name"].lower()))
inv={"bomFormat":"CycloneDX","specVersion":"1.5","version":1,
    "metadata":{"component":{"type":"application","name":"Orientador Yeshiva Noajida","version":"0.1.0","description":"Núcleo de consulta y modo local; modelos externos no incluidos."}},
    "components":items}
args.salida.write_text(json.dumps(inv,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
