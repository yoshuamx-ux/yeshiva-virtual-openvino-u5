# Inicio rápido U5

Windows PowerShell desde Imple:

```powershell
py -3 servidor.py
```

Abre http://127.0.0.1:8765. En otra terminal, desde Imple:

```powershell
py -3 pruebas/evaluar.py
py -3 pruebas/http_integracion.py
```

Usa modo catálogo primero. Instala requirements.u5.txt, luego inicia servidor.py --modelo con la ruta a la carpeta IR. U5 reúne perfil de equipo, plan, política, soberanía y SBOM; genera evidencia de inferencia y graba la prueba de red en tu equipo. No se incluyen archivos de modelo.

Consulta el Manual independiente para opciones, comandos detallados, resultados esperados y capturas.

## Protocolo contractual T5.4

Esta carpeta reemplaza a Imple. Los scripts se lanzan desde 02_Agent. Use Python
y la CLI documentada; .env_example sólo declara que no hay secretos ni variables.
Abra 01_Design para conocer el alcance y 03_Evaluation_and_Risk_Assessment para llenar
las mediciones. Los recursos indicados por el catálogo se abren sólo por acción humana;
mantenga el caso evaluado dentro de localhost y use datos sintéticos.

### Fijar el entorno probado en Windows

La base de catálogo usa sólo la biblioteca estándar. Para el modo con inferencia,
cree un venv limpio, instale el rango candidato y fije las versiones efectivamente
instaladas. Este paso inicial usa internet. No imprima rutas privadas en la evidencia.

```powershell
py -3 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.u5.txt
& $python -m pip freeze | Set-Content -Encoding ascii requirements.lock.txt
& $python -m pip download -r requirements.lock.txt -d wheelhouse
```

El rango candidato **no es** el archivo fijado del host. Antes de la entrega,
incluya requirements.lock.txt luego de validar esa configuración. Use el mismo
Python y arquitectura al reconstruir en otro venv, con
`python -m pip install --no-index --find-links wheelhouse -r requirements.lock.txt`.
Mantenga wheelhouse, venv y modelos fuera del ZIP de entrega. La ficha del IR
está en el informe y el plan de hardware. Declare revisión, tamaño, precisión,
origen y licencia verificada del modelo instalado. Si el IR está incompleto,
el arranque debe fallar de forma visible: no encubra el error usando catálogo.

```powershell
& $python servidor.py --modelo C:\modelos\qwen3-ir --puerto 8765
```

Las instrucciones de video están en 05_Presentation. El SBOM base y su generador
están en 04_Package. Ejecute el generador desde 02_Agent tras consultar su ayuda
y complete los activos del host. No adjunte logs con datos protegidos.
