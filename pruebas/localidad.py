"""Comprueba la consulta por HTTP con salidas de sockets no locales bloqueadas en el proceso."""
import ipaddress, runpy, socket
from pathlib import Path
original=socket.socket.connect
bloqueos=[]
def local_only(sock,address):
    if sock.family in (socket.AF_INET,socket.AF_INET6):
        try: permitido=ipaddress.ip_address(address[0]).is_loopback
        except ValueError: permitido=address[0]=="localhost"
        if not permitido:
            bloqueos.append("salida denegada")
            raise PermissionError("En esta prueba sólo se permite el enlace local.")
    return original(sock,address)
socket.socket.connect=local_only
with socket.socket() as c:
    try:c.connect(("192.0.2.1",443))
    except PermissionError:pass
    else:raise AssertionError("Falló el control local.")
assert len(bloqueos)==1
runpy.run_path(str(Path(__file__).with_name("http_integracion.py")),run_name="__main__")
assert len(bloqueos)==1
print("La prueba local completó el recorrido con la restricción activa; el caso de control de salida se bloqueó. Sin modelo.")
