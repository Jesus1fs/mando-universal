#!/usr/bin/env python3
"""
Mando a distancia para la app Cinubo (o cualquier web/reproductor) en el PC,
controlado desde el móvil (misma red wifi).

Uso (Windows):
    py -m pip install pyautogui
    py mando_remoto.py

Luego abre en el móvil la dirección que aparece en la consola e introduce el PIN.
"""
import json
import os
import platform
import secrets
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import pyautogui

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.02

PORT = 8765
SEGUNDOS_CALIBRAR = 5  # tiempo para colocar el ratón al calibrar un botón
PIN = f"{secrets.randbelow(1_000_000):06d}"
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mando_config.json")
SISTEMA = platform.system()  # Windows, Darwin (Mac), Linux
TITULO_APP = "Cinubo"  # título de la ventana de la app (para cerrar emergentes)

# Protección contra adivinar el PIN: 5 fallos seguidos -> bloqueo de 60 s por IP
FALLOS = {}


# ---------- configuración (posiciones de clic guardadas) ----------
def cargar_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def guardar_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f)


CONFIG = cargar_config()
ESTADO = {"mensaje": "", "ocupado": False}
VISTO = {"txt": "", "t": 0.0}


def tarea_ocupada(fn):
    """Ejecuta fn marcando 'ocupado' para que el móvil muestre el progreso."""
    ESTADO["ocupado"] = True
    try:
        fn()
    except Exception as e:
        ESTADO["mensaje"] = f"Error: {e}"
    finally:
        ESTADO["ocupado"] = False


def estado_actual():
    """Estado para el móvil. Un mensaje terminado se borra solo a los 10 s."""
    ahora = time.time()
    txt = ESTADO["mensaje"]
    if txt != VISTO["txt"]:
        VISTO["txt"], VISTO["t"] = txt, ahora
    if txt and not ESTADO["ocupado"] and ahora - VISTO["t"] > 10:
        ESTADO["mensaje"] = ""
        VISTO["txt"] = ""
        txt = ""
    return {"mensaje": txt, "ocupado": ESTADO["ocupado"], "seg": segundos_flecha()}


# Perfiles: cada grupo de apps con controles parecidos.
#   cinubo    -> PowVideo dentro de Cinubo (flechas de 5 s, botón siguiente en la ficha)
#   streaming -> Netflix, Disney+ y Prime Video (flechas de 10 s; Netflix omite intro con T)
#   otras     -> HBO Max, DAZN y similares: no documentan atajos; se usan los estándar
PERFILES = {
    "cinubo": {"seg": 5, "tecla_saltar": None},
    "streaming": {"seg": 10, "tecla_saltar": "t"},
    "otras": {"seg": 10, "tecla_saltar": None},
}


def perfil_actual():
    p = CONFIG.get("perfil")
    return p if p in PERFILES else "cinubo"


def k(nombre):
    """Nombre de calibración propio de cada perfil (Cinubo mantiene los nombres de siempre)."""
    p = perfil_actual()
    return nombre if p == "cinubo" else f"{p}_{nombre}"


def segundos_flecha():
    """Segundos que salta cada pulsación de flecha en el perfil actual (5 o 10)."""
    p = perfil_actual()
    guardado = (CONFIG.get("seg") or {}).get(p)
    return guardado if guardado in (5, 10) else PERFILES[p]["seg"]


# ---------- acciones ----------
def hilo(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()


def mac_volumen(delta=None, mute=False):
    if mute:
        script = "set volume output muted (not (output muted of (get volume settings)))"
    else:
        script = (
            "set volume output volume "
            f"((output volume of (get volume settings)) + ({delta}))"
        )
    subprocess.run(["osascript", "-e", script], check=False)


def volumen(accion):
    if SISTEMA == "Darwin":
        if accion == "vol_up":
            mac_volumen(delta=6)
        elif accion == "vol_down":
            mac_volumen(delta=-6)
        else:
            mac_volumen(mute=True)
    else:
        tecla = {"vol_up": "volumeup", "vol_down": "volumedown", "mute": "volumemute"}[accion]
        pyautogui.press(tecla)


def clic_guardado(nombre):
    pos = CONFIG.get(nombre)
    if not pos:
        ESTADO["mensaje"] = "Primero calibra este botón (ver abajo)."
        return False
    pyautogui.click(pos["x"], pos["y"])
    return True


CARPETA = os.path.dirname(os.path.abspath(__file__))


def ruta_plantilla(nombre):
    return os.path.join(CARPETA, f"plantilla_{nombre}.png")


def calibrar(nombre, segundos=SEGUNDOS_CALIBRAR, con_imagen=False, ancho=160, alto=46):
    """Guarda la posición del ratón y, si con_imagen, también una foto del botón."""

    def tarea():
        for s in range(segundos, 0, -1):
            ESTADO["mensaje"] = (
                f"Calibrando {s} {'segundo' if s == 1 else 'segundos'}... "
                "pon el ratón sobre el botón"
            )
            time.sleep(1)
        x, y = pyautogui.position()
        CONFIG[nombre] = {"x": int(x), "y": int(y)}
        guardar_config(CONFIG)
        if not con_imagen:
            ESTADO["mensaje"] = f"Guardado ({x}, {y})."
            return
        try:
            # Se aparta el ratón para que el botón no salga resaltado en la foto
            pyautogui.moveRel(0, 160)
            time.sleep(0.6)
            izq = max(0, int(x - ancho / 2))
            arr = max(0, int(y - alto / 2))
            pyautogui.screenshot(region=(izq, arr, ancho, alto)).save(ruta_plantilla(nombre))
            ESTADO["mensaje"] = f"Guardado ({x}, {y}) con foto del botón."
        except Exception as e:
            ESTADO["mensaje"] = f"Posición guardada, pero no pude guardar la foto: {e}"

    hilo(tarea)


def _localizar(ruta, confianza):
    try:
        return pyautogui.locateOnScreen(ruta, confidence=confianza, grayscale=True)
    except NotImplementedError:
        # sin OpenCV solo vale una coincidencia exacta de píxeles
        try:
            return pyautogui.locateOnScreen(ruta)
        except Exception:
            return None
    except Exception:  # ImageNotFoundException u otros: no está en pantalla
        return None


def buscar_en_pantalla(nombre):
    """Centro (x, y) del botón calibrado si se ve ahora en pantalla; si no, None."""
    ruta = ruta_plantilla(nombre)
    if not os.path.exists(ruta):
        return None
    for confianza in (0.7, 0.58):
        caja = _localizar(ruta, confianza)
        if caja is not None:
            centro = pyautogui.center(caja)
            return int(centro[0]), int(centro[1])
    return None


MAIN = {"hwnd": None}  # ventana principal de la app (la última vista sin emergentes)
NAVEGADORES = {"brave.exe", "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "vivaldi.exe"}


def ventanas_app():
    """Ventanas visibles cuyo título es exactamente el de la app."""
    import pygetwindow as gw

    resultado = []
    for w in gw.getAllWindows():
        titulo = (w.title or "").strip().lower()
        if titulo == TITULO_APP.lower() and w.width > 0 and w.height > 0 and not w.isMinimized:
            resultado.append(w)
    return resultado


def ventana_en_primer_plano():
    if SISTEMA != "Windows":
        return None
    import ctypes

    return ctypes.windll.user32.GetForegroundWindow() or None


def proceso_de_ventana(hwnd):
    """Nombre del .exe al que pertenece la ventana (solo Windows)."""
    if SISTEMA != "Windows" or not hwnd:
        return ""
    import ctypes
    from ctypes import wintypes

    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    manejador = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid.value)  # solo consultar
    if not manejador:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        largo = wintypes.DWORD(len(buf))
        if ctypes.windll.kernel32.QueryFullProcessImageNameW(manejador, 0, buf, ctypes.byref(largo)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        ctypes.windll.kernel32.CloseHandle(manejador)


def elegir_principal(ventanas):
    """La ventana principal: la recordada o, si no, la más grande.

    Si hay empate de tamaño (emergente a pantalla completa), la principal es la
    que NO está en primer plano, porque la emergente acaba de abrirse delante.
    """
    if not ventanas:
        return None
    por_id = {w._hWnd: w for w in ventanas}
    if MAIN["hwnd"] in por_id:
        return por_id[MAIN["hwnd"]]
    activa = ventana_en_primer_plano()
    return max(ventanas, key=lambda w: (round(w.width * w.height / 20000), w._hWnd != activa))


def ventana_principal():
    try:
        return elegir_principal(ventanas_app())
    except Exception:
        return None


def vigilar_ventana_principal():
    """Cada 2 s: si solo hay UNA ventana de la app, esa es la principal (sin emergentes)."""
    while True:
        try:
            ventanas = ventanas_app()
            if len(ventanas) == 1:
                MAIN["hwnd"] = ventanas[0]._hWnd
        except Exception:
            pass
        time.sleep(2)


def subir_pagina():
    """Sube la página hasta arriba, con el cursor en el margen izquierdo (fuera del vídeo)."""
    win = ventana_principal()
    if win is not None:
        x = win.left + int(win.width * 0.08)
        y = win.top + int(win.height * 0.5)
    else:
        pos = CONFIG.get("next")
        x, y = (pos["x"], pos["y"]) if pos else pyautogui.position()
    pyautogui.moveTo(x, y)
    for _ in range(12):
        pyautogui.scroll(1200)
        time.sleep(0.04)


def plantillas_reproductor():
    """Botones 'siguiente' dentro del reproductor, del perfil actual."""
    return (k("next2"), k("next3"))


def despertar_controles():
    """Mueve un poco el ratón: los reproductores ocultan sus botones si no te mueves."""
    pyautogui.moveRel(6, 6)
    time.sleep(0.15)
    pyautogui.moveRel(-6, -6)
    time.sleep(0.6)


def buscar_primera(nombres):
    """Centro del primer botón calibrado de la lista que se vea ahora en pantalla."""
    for nombre in nombres:
        if os.path.exists(ruta_plantilla(nombre)):
            punto = buscar_en_pantalla(nombre)
            if punto is not None:
                return punto
    return None


def hay_plantilla(nombres):
    return any(os.path.exists(ruta_plantilla(n)) for n in nombres)


def saltar_intro():
    """Pulsa el botón 'Saltar intro' si está calibrado y se ve; si no, usa la tecla del perfil."""
    skip = k("skip")
    if os.path.exists(ruta_plantilla(skip)):
        ESTADO["mensaje"] = "Buscando el botón Saltar..."
        despertar_controles()
        punto = buscar_en_pantalla(skip)
        if punto is not None:
            pyautogui.click(punto[0], punto[1])
            ESTADO["mensaje"] = "Saltar pulsado."
            return
    tecla = PERFILES[perfil_actual()]["tecla_saltar"]
    if tecla:
        pyautogui.press(tecla)
        ESTADO["mensaje"] = (
            f"No veo el botón Saltar: he probado la tecla {tecla.upper()} (atajo de Netflix)."
        )
    else:
        ESTADO["mensaje"] = "No veo el botón Saltar. Calibra 'Saltar intro' (ver abajo)."


def siguiente_episodio():
    """Sale de pantalla completa, sube la página arriba del todo y pulsa SIGUIENTE.

    Después hay que elegir el enlace y darle a reproducir (con el touchpad).
    """
    perfil = perfil_actual()
    reproductor = plantillas_reproductor()
    if perfil == "cinubo":
        if not hay_plantilla(("next",) + reproductor) and not CONFIG.get("next"):
            ESTADO["mensaje"] = "Primero calibra 'Siguiente episodio' (ver abajo)."
            return
    elif not hay_plantilla(reproductor):
        ESTADO["mensaje"] = "Primero calibra el 'Siguiente' del reproductor (ver abajo)."
        return
    # 1) Botones dentro del reproductor (Netflix, YouTube...): no se sale de pantalla completa
    if hay_plantilla(reproductor):
        ESTADO["mensaje"] = "Buscando el botón Siguiente en el reproductor..."
        despertar_controles()
        punto = buscar_primera(reproductor)
        if punto is not None:
            pyautogui.click(punto[0], punto[1])
            ESTADO["mensaje"] = "Siguiente pulsado en el reproductor."
            return
    if perfil != "cinubo":
        # Fuera de Cinubo no se sale de pantalla completa ni se sube la página
        ESTADO["mensaje"] = (
            "No veo el botón Siguiente (suele salir al final del episodio). "
            "Pruébalo en ese momento o recalíbralo."
        )
        return
    # 2) Botón de la ficha del capítulo (Cinubo)
    ESTADO["mensaje"] = "Saliendo de pantalla completa..."
    pyautogui.press("esc")  # salir de pantalla completa si estaba
    time.sleep(0.7)
    ESTADO["mensaje"] = "Buscando el botón Siguiente..."
    punto = buscar_en_pantalla("next")  # ¿ya se ve? (página arriba del todo)
    if punto is None:
        ESTADO["mensaje"] = "Subiendo la página..."
        subir_pagina()
        for _ in range(3):
            time.sleep(0.6)
            ESTADO["mensaje"] = "Buscando el botón Siguiente..."
            punto = buscar_en_pantalla("next")
            if punto is not None:
                break
    origen = "por imagen"
    if punto is None:
        pos = CONFIG.get("next")
        if not pos:
            ESTADO["mensaje"] = "No veo el botón Siguiente. Recalibra 'Siguiente episodio'."
            return
        punto = (pos["x"], pos["y"])
        origen = "por posición guardada (no lo veo en pantalla; recalibra)"
    ESTADO["mensaje"] = "Pulsando Siguiente..."
    pyautogui.click(punto[0], punto[1])
    ESTADO["mensaje"] = "Cargando el siguiente episodio..."
    time.sleep(3)  # la página tarda un poco en cargar
    ESTADO["mensaje"] = f"Siguiente pulsado {origen}. Elige enlace y dale a reproducir."


def cerrar_popups():
    """Cierra las ventanas emergentes de publicidad.

    1) Cualquier ventana de la app ("Cinubo") que no sea la principal, del tamaño que sea.
    2) Si la ventana activa es un navegador distinto de la app (emergente a pantalla
       completa), Ctrl+W: cierra su pestaña, o la ventana si solo tenía esa.
    """
    ESTADO["mensaje"] = "Buscando ventanas emergentes..."
    try:
        ventanas = ventanas_app()
    except Exception as e:
        ESTADO["mensaje"] = f"No puedo listar ventanas: {e}"
        return
    principal = elegir_principal(ventanas)
    id_principal = principal._hWnd if principal is not None else None
    cerradas = 0
    for w in ventanas:
        if id_principal is not None and w._hWnd != id_principal:
            try:
                w.close()
                cerradas += 1
            except Exception:
                pass
    if cerradas:
        time.sleep(0.5)  # dejar que Windows devuelva el foco
    navegador = None
    activa = ventana_en_primer_plano()
    # Solo si se identifica la app; así nunca se toca otra ventana por error
    if id_principal is not None and activa and activa != id_principal:
        exe = proceso_de_ventana(activa)
        if exe and (exe in NAVEGADORES or exe == proceso_de_ventana(id_principal)):
            pyautogui.hotkey("ctrl", "w")
            navegador = exe
    if cerradas or navegador:
        partes = []
        if cerradas:
            partes.append(f"{cerradas} ventana(s) de la app")
        if navegador:
            partes.append(f"una ventana o pestaña de {navegador}")
        ESTADO["mensaje"] = (
            "Cerrado: " + " y ".join(partes) + ". Toca el vídeo para devolverle el foco."
        )
    else:
        ESTADO["mensaje"] = "No he encontrado ventanas emergentes."


def ejecutar(accion):
    ESTADO["mensaje"] = ""
    if accion == "playpause":
        pyautogui.press("space")
    elif accion == "back5":
        pyautogui.press("left")
    elif accion == "fwd5":
        pyautogui.press("right")
    elif accion == "back25":
        for _ in range(5):
            pyautogui.press("left")
    elif accion == "fwd25":
        for _ in range(5):
            pyautogui.press("right")
    elif accion == "pvol_up":
        pyautogui.press("up")
    elif accion == "pvol_down":
        pyautogui.press("down")
    elif accion == "pmute":
        pyautogui.press("m")
    elif accion == "captions":
        pyautogui.press("c")
    elif accion in ("vol_up", "vol_down", "mute"):
        volumen(accion)
    elif accion == "fullscreen":
        pyautogui.press("f")
    elif accion == "next":
        hilo(tarea_ocupada, siguiente_episodio)
    elif accion == "closepopups":
        if perfil_actual() == "cinubo":
            hilo(tarea_ocupada, cerrar_popups)
        else:
            ESTADO["mensaje"] = "Cerrar emergentes solo se usa con Cinubo."
    elif accion == "extra":
        clic_guardado("extra")
    elif accion == "click":
        pyautogui.click()
    elif accion == "rclick":
        pyautogui.rightClick()
    elif accion == "scroll_up":
        pyautogui.scroll(360)
    elif accion == "scroll_down":
        pyautogui.scroll(-360)
    elif accion == "calibrate_next":
        calibrar("next", con_imagen=True)
    elif accion == "calibrate_extra":
        calibrar("extra")
    elif accion == "calibrate_next2":
        calibrar(k("next2"), con_imagen=True, ancho=90, alto=70)
    elif accion == "calibrate_next3":
        calibrar(k("next3"), con_imagen=True, ancho=90, alto=70)
    elif accion == "calibrate_skip":
        calibrar(k("skip"), con_imagen=True)
    elif accion == "skipintro":
        hilo(tarea_ocupada, saltar_intro)
    elif accion in ("seg5", "seg10"):
        segs = CONFIG.get("seg")
        if not isinstance(segs, dict):
            segs = CONFIG["seg"] = {}
        segs[perfil_actual()] = 10 if accion == "seg10" else 5
        guardar_config(CONFIG)
    elif accion.startswith("perfil_") and accion[len("perfil_"):] in PERFILES:
        CONFIG["perfil"] = accion[len("perfil_"):]
        guardar_config(CONFIG)
    elif accion == "esc":
        pyautogui.press("esc")
    else:
        return False
    return True


def acotar(valor, limite=3000):
    return max(-limite, min(limite, int(valor)))


def mover_raton(datos):
    dx = acotar(datos.get("dx", 0))
    dy = acotar(datos.get("dy", 0))
    sc = acotar(datos.get("sc", 0))
    if dx or dy:
        pyautogui.moveRel(dx, dy, _pause=False)
    if sc:
        pyautogui.scroll(sc, _pause=False)


# ---------- página web del mando ----------
HTML = """<!doctype html>
<html lang="es"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Mando</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  body { margin:0; background:#0f1115; color:#eee; font-family: system-ui, sans-serif;
         padding:16px; max-width:480px; margin:auto; }
  h1 { font-size:18px; margin:4px 0 14px; text-align:center; opacity:.8; }
  h2 { font-size:14px; margin:18px 0 8px; opacity:.6; font-weight:600; }
  .grid { display:grid; grid-template-columns:1fr 1fr 1fr; gap:10px; margin-bottom:10px; }
  button { background:#1f2430; color:#eee; border:0; border-radius:16px; font-size:17px;
           padding:22px 6px; touch-action:manipulation; }
  button:active { background:#3a4256; transform:scale(.97); }
  .big { grid-column: span 3; background:#2d6cdf; font-size:22px; padding:30px; }
  .wide2 { grid-column: span 2; }
  .wide3 { grid-column: span 3; }
  .small { font-size:14px; padding:14px 6px; background:#181c25; }
  .accent { background:#2a6b46; }
  #pad { height:230px; border-radius:16px; border:1px dashed #4a5470; background:#151922;
         display:flex; align-items:center; justify-content:center; text-align:center;
         color:#7d89a8; font-size:14px; padding:12px; touch-action:none; user-select:none;
         -webkit-user-select:none; margin-bottom:10px; }
  #msg { text-align:center; min-height:22px; color:#9bd; margin:8px 0; }
  #padmsg { color:#9bd; font-size:18px; font-weight:600; line-height:1.4; padding:8px; }
  details { margin-top:12px; opacity:.9; }
  summary { padding:8px 0; }
  .cat { background:#151922; border-radius:16px; padding:0 12px; margin:0 0 12px; opacity:1; }
  .cat[open] { padding-bottom:2px; }
  .cat summary { padding:16px 4px; font-size:17px; font-weight:600; cursor:pointer;
                 list-style:none; }
  .cat summary::-webkit-details-marker { display:none; }
  .cat summary::after { content:"▾"; float:right; opacity:.6; }
  .cat[open] summary::after { content:"▴"; }
  #login { text-align:center; padding-top:80px; }
  #login input { font-size:28px; width:190px; text-align:center; padding:10px;
                 border-radius:12px; border:1px solid #444; background:#181c25; color:#eee; }
  #loginmsg { color:#e99; min-height:20px; }
  body:not([data-perfil="cinubo"]) .solo-cinubo { display:none !important; }
  body[data-perfil="cinubo"] .no-cinubo { display:none !important; }
  body:not([data-perfil="cinubo"]) .esc-btn { grid-column: span 3; }
  #choose h1 { margin-top:36px; }
  .opcion { display:block; width:100%; text-align:left; padding:20px 18px; margin:0 0 12px;
            background:#181c25; border:1px solid #2c3446; }
  .opcion b { display:block; font-size:19px; margin-bottom:6px; }
  .opcion span { display:block; font-size:13px; opacity:.65; line-height:1.4; font-weight:400; }
  #apphead { display:flex; align-items:center; justify-content:space-between; gap:10px;
             margin:0 0 10px; }
  #apphead b { font-size:15px; }
  #apphead button { font-size:13px; padding:10px 14px; background:#181c25; }
</style></head><body data-perfil="cinubo">

<div id="login" style="display:none">
  <h1>Introduce el PIN</h1>
  <input id="pin" inputmode="numeric" maxlength="6" autofocus>
  <p id="loginmsg"></p>
  <p><button onclick="guardarPin()">Entrar</button></p>
</div>

<div id="choose" style="display:none">
  <h1>¿Qué app vas a usar?</h1>
  <button class="opcion" onclick="elegir('cinubo')"><b>Cinubo</b>
    <span>PowVideo en la app. Saltos de 5 s, siguiente episodio de la ficha y cierre de ventanas emergentes.</span></button>
  <button class="opcion" onclick="elegir('streaming')"><b>Netflix · Disney+ · Prime Video</b>
    <span>Mismos atajos: saltos de 10 s, volumen con flechas, siguiente y saltar intro (T en Netflix).</span></button>
  <button class="opcion" onclick="elegir('otras')"><b>HBO Max · DAZN · otras</b>
    <span>No documentan atajos de teclado: se prueban los estándar y el touchpad sirve de respaldo.</span></button>
</div>

<div id="app" style="display:none">
  <div id="apphead"><b id="appname"></b><button onclick="cambiarApp()">⇄ Cambiar app</button></div>
  <div id="msg"></div>

  <details class="cat" id="cat-player" open>
  <summary>🎬 Reproductor</summary>
  <div class="grid">
    <button class="big" onclick="a('playpause')">⏯ Play / Pausa</button>

    <button onclick="a('back5')">⏪ −<span class="s1">5</span>s</button>
    <button onclick="a('fullscreen')">⛶ Pantalla<br>completa</button>
    <button onclick="a('fwd5')">+<span class="s1">5</span>s ⏩</button>

    <button onclick="a('pvol_down')">🔉 Vol −</button>
    <button onclick="a('pmute')">🔇 Silenciar</button>
    <button onclick="a('pvol_up')">🔊 Vol +</button>

    <button class="wide3 accent" onclick="a('next')">⏭ Siguiente episodio</button>
    <button class="wide2 small solo-cinubo" onclick="a('closepopups')">🧹 Cerrar ventanas emergentes</button>
    <button class="small esc-btn" onclick="a('esc')">Esc</button>
    <button class="wide3 small no-cinubo" onclick="a('skipintro')">⏩ Saltar intro / resumen</button>
  </div>
  <div id="pad">
    <div id="padhint">Desliza para mover el ratón<br>Toca = clic · 2 dedos tocar = clic derecho<br>2 dedos deslizar = scroll</div>
    <div id="padmsg" style="display:none"></div>
  </div>
  <div class="grid">
    <button class="wide2 small" onclick="a('click')">Clic</button>
    <button class="small" onclick="a('rclick')">Clic dcho.</button>
    <button class="wide2 small" onclick="a('scroll_up')">▲ Subir página</button>
    <button class="small" onclick="a('scroll_down')">▼ Bajar</button>
  </div>
  </details>

  <details class="cat" id="cat-mas">
  <summary>➕ Más opciones</summary>
  <div class="grid">
    <button class="small" onclick="a('back25')">⏪⏪ −<span class="s5">25</span>s</button>
    <button class="small" onclick="a('captions')">💬 Subtítulos</button>
    <button class="small" onclick="a('fwd25')">+<span class="s5">25</span>s ⏩⏩</button>

    <button class="small" onclick="a('vol_down')">PC Vol −</button>
    <button class="small" onclick="a('mute')">PC Silenciar</button>
    <button class="small" onclick="a('vol_up')">PC Vol +</button>

    <button class="wide3 small" onclick="a('extra')">Botón extra (clic en punto calibrado)</button>

    <div class="wide3" style="font-size:14px; opacity:.8; padding:6px 2px 0">Cada flecha del reproductor salta:</div>
    <button class="small seg" id="seg5" onclick="a('seg5')">5 segundos</button>
    <button class="small seg" id="seg10" onclick="a('seg10')">10 segundos</button>
    <div id="segnota" style="font-size:12px; opacity:.6; align-self:center"></div>
  </div>
  </details>

  <details class="cat" id="cat-cal">
    <summary>🎯 Calibrar botones de clic</summary>
    <p style="font-size:14px">Pulsa un botón de aquí y, en los __SEGUNDOS__ segundos siguientes,
    coloca el ratón del ordenador encima del botón indicado.</p>
    <p class="solo-cinubo" style="font-size:14px"><b>Siguiente episodio:</b> con la ficha del capítulo
    arriba del todo, sobre el centro del botón "SIGUIENTE →". Se guarda una foto del
    botón y después lo encuentra aunque muevas o cambies el tamaño de la ventana.</p>
    <div class="grid solo-cinubo">
      <button class="wide3 small" onclick="calibrar(this, 'calibrate_next', __SEGUNDOS__)">Calibrar "Siguiente episodio"</button>
      <button class="wide3 small" onclick="calibrar(this, 'calibrate_extra', __SEGUNDOS__)">Calibrar "Botón extra"</button>
    </div>
    <p class="no-cinubo" style="font-size:14px"><b>Botones del reproductor:</b>
    con el vídeo en marcha, mueve el ratón para que se vean sus botones y colócalo sobre el
    centro del botón. Se guardan por separado para cada grupo de apps. Hasta dos botones
    "siguiente" distintos y uno de "saltar intro".</p>
    <div class="grid no-cinubo">
      <button class="wide3 small" onclick="calibrar(this, 'calibrate_next2', __SEGUNDOS__)">Calibrar "Siguiente" del reproductor 1</button>
      <button class="wide3 small" onclick="calibrar(this, 'calibrate_next3', __SEGUNDOS__)">Calibrar "Siguiente" del reproductor 2</button>
      <button class="wide3 small" onclick="calibrar(this, 'calibrate_skip', __SEGUNDOS__)">Calibrar "Saltar intro"</button>
    </div>
    <div id="calmsg" style="text-align:center; min-height:22px; color:#9bd; font-size:14px; padding-bottom:10px"></div>
  </details>
</div>

<script>
let pin = localStorage.getItem('pin') || '';
let perfil = null;  // app elegida en esta visita; se vuelve a preguntar tras el PIN
const NOMBRES = {cinubo: 'Cinubo', streaming: 'Netflix · Disney+ · Prime Video',
                 otras: 'HBO Max · DAZN · otras'};
const NOTAS_SEG = {cinubo: 'Cinubo (PowVideo) usa 5 s',
                   streaming: 'Netflix, Disney+ y Prime Video usan 10 s',
                   otras: 'Prueba cuál responde: 5 s o 10 s'};
function mostrar() {
  document.getElementById('login').style.display = pin ? 'none' : 'block';
  document.getElementById('choose').style.display = (pin && !perfil) ? 'block' : 'none';
  document.getElementById('app').style.display = (pin && perfil) ? 'block' : 'none';
}
async function elegir(id) {
  await post('perfil_' + id);
  if (!pin) return;  // el PIN fue rechazado
  perfil = id;
  document.body.dataset.perfil = id;
  document.getElementById('appname').textContent = NOMBRES[id];
  document.getElementById('segnota').textContent = NOTAS_SEG[id];
  mostrar();
  estado();
}
function cambiarApp() { perfil = null; mostrar(); }
function guardarPin() {
  pin = document.getElementById('pin').value;
  localStorage.setItem('pin', pin);
  document.getElementById('loginmsg').textContent = '';
  perfil = null;
  mostrar();
}
function sinPin() {
  localStorage.removeItem('pin');
  pin = '';
  perfil = null;
  document.getElementById('loginmsg').textContent =
    'PIN incorrecto (tras 5 fallos se bloquea 1 minuto).';
  mostrar();
}
async function post(accion) {
  try {
    const r = await fetch('/api/' + accion, {method:'POST', headers:{'X-Pin': pin}});
    if (r.status === 403) sinPin();
  } catch (e) { document.getElementById('msg').textContent = 'Sin conexión'; }
}
function a(accion) {
  if (navigator.vibrate) navigator.vibrate(15);
  post(accion).then(() => setTimeout(estado, 300));
}
async function estado() {
  try {
    const r = await fetch('/api/estado', {headers:{'X-Pin': pin}});
    if (r.status === 403) return sinPin();
    if (r.ok) mostrarEstado(await r.json());
  } catch (e) {}
}
// El mensaje sale también dentro de la zona del touchpad, que es lo que se ve en el móvil
function mostrarEstado(s) {
  const m = s.mensaje || '';
  document.getElementById('msg').textContent = m;
  const pm = document.getElementById('padmsg'), ph = document.getElementById('padhint');
  pm.textContent = (s.ocupado ? '⏳ ' : '') + m;
  pm.style.display = m ? 'block' : 'none';
  ph.style.display = m ? 'none' : 'block';
  if (s.seg) {
    document.querySelectorAll('.s1').forEach(e => e.textContent = s.seg);
    document.querySelectorAll('.s5').forEach(e => e.textContent = s.seg * 5);
    document.getElementById('seg5').style.background = s.seg === 5 ? '#2d6cdf' : '';
    document.getElementById('seg10').style.background = s.seg === 10 ? '#2d6cdf' : '';
  }
}
setInterval(() => { if (pin) estado(); }, 700);

// ---- calibrar: cuenta atrás en el propio botón ----
let calibrando = false;
function calibrar(btn, accion, segundos) {
  if (calibrando) return;
  calibrando = true;
  const original = btn.textContent;
  const calmsg = document.getElementById('calmsg');
  calmsg.textContent = '';
  a(accion);
  let s = segundos;
  const tick = () => {
    if (s > 0) {
      btn.textContent = 'Calibrando ' + s + (s === 1 ? ' segundo' : ' segundos') + '…';
      s--;
      setTimeout(tick, 1000);
    } else {
      btn.textContent = original;
      calibrando = false;
      // el resultado ("Guardado...") está listo un instante después
      setTimeout(async () => {
        await estado();
        calmsg.textContent = document.getElementById('msg').textContent;
      }, 1500);
    }
  };
  tick();
}

// ---- touchpad ----
const pad = document.getElementById('pad');
const acc = {dx:0, dy:0, sc:0};
let enviando = false, last = null, t0 = 0, moved = 0, fingers = 0, prevN = 0;

async function flush() {
  if (enviando) return;
  const dx = Math.trunc(acc.dx), dy = Math.trunc(acc.dy), sc = Math.trunc(acc.sc);
  if (!dx && !dy && !sc) return;
  acc.dx -= dx; acc.dy -= dy; acc.sc -= sc;
  enviando = true;
  // si una petición se atasca, se cancela a los 1,5 s para no dejar el cursor parado
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 1500);
  try {
    const r = await fetch('/api/mouse', {method:'POST',
      headers:{'X-Pin': pin, 'Content-Type':'application/json'},
      body: JSON.stringify({dx, dy, sc}), signal: ctl.signal});
    if (r.status === 403) sinPin();
  } catch (e) {}
  clearTimeout(timer);
  enviando = false;
  flush();
}
function centro(ts) {
  let x = 0, y = 0;
  for (const t of ts) { x += t.clientX; y += t.clientY; }
  return {x: x / ts.length, y: y / ts.length};
}
pad.addEventListener('touchstart', e => {
  e.preventDefault();
  if (e.touches.length === e.changedTouches.length) { t0 = Date.now(); moved = 0; fingers = 0; }
  fingers = Math.max(fingers, e.touches.length);
  prevN = e.touches.length;
  last = centro(e.touches);
}, {passive:false});
pad.addEventListener('touchmove', e => {
  e.preventDefault();
  const c = centro(e.touches);
  if (e.touches.length !== prevN || !last) { prevN = e.touches.length; last = c; return; }
  const dx = c.x - last.x, dy = c.y - last.y;
  last = c;
  moved += Math.abs(dx) + Math.abs(dy);
  if (e.touches.length >= 2) { acc.sc += dy * 4; }
  else {
    // aceleración suave: más rápido si deslizas rápido, preciso si vas despacio
    const g = Math.min(1.5 + Math.hypot(dx, dy) * 0.18, 5);
    acc.dx += dx * g; acc.dy += dy * g;
  }
  flush();
}, {passive:false});
pad.addEventListener('touchend', e => {
  e.preventDefault();
  prevN = e.touches.length;
  last = e.touches.length ? centro(e.touches) : null;
  if (e.touches.length === 0) {
    const tap = moved < 10 && (Date.now() - t0) < 300;
    if (tap && fingers === 1) post('click');
    else if (tap && fingers === 2) post('rclick');
    fingers = 0;
  }
}, {passive:false});

// recordar qué desplegables están abiertos
document.querySelectorAll('details.cat').forEach(d => {
  try { const s = localStorage.getItem('open-' + d.id); if (s !== null) d.open = (s === '1'); } catch (e) {}
  d.addEventListener('toggle', () => {
    try { localStorage.setItem('open-' + d.id, d.open ? '1' : '0'); } catch (e) {}
  });
});

mostrar();
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    # Conexión persistente y sin retardos de red: el touchpad va mucho más fluido
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 60

    def log_message(self, *args):
        pass

    def _responder(self, codigo, cuerpo, tipo="text/plain; charset=utf-8"):
        datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def _pin_ok(self):
        ip = self.client_address[0]
        ahora = time.time()
        fallos, bloqueado_hasta = FALLOS.get(ip, (0, 0.0))
        if ahora < bloqueado_hasta:
            return False
        if self.headers.get("X-Pin", "") == PIN:
            FALLOS.pop(ip, None)
            return True
        fallos += 1
        if fallos >= 5:
            FALLOS[ip] = (0, ahora + 60)
        else:
            FALLOS[ip] = (fallos, 0.0)
        return False

    def do_GET(self):
        ruta = urlparse(self.path).path
        if ruta == "/":
            pagina = HTML.replace("__SEGUNDOS__", str(SEGUNDOS_CALIBRAR))
            self._responder(200, pagina, "text/html; charset=utf-8")
        elif ruta == "/api/estado":
            if not self._pin_ok():
                return self._responder(403, "PIN incorrecto")
            self._responder(200, json.dumps(estado_actual()), "application/json")
        else:
            self._responder(404, "No encontrado")

    def do_POST(self):
        # Se lee siempre el cuerpo: con conexión persistente, si sobran bytes
        # se mezclarían con la siguiente petición.
        try:
            largo = int(self.headers.get("Content-Length", 0) or 0)
        except ValueError:
            largo = 0
        if largo > 8192:
            self.close_connection = True
            return self._responder(413, "demasiado grande")
        cuerpo = self.rfile.read(largo) if largo else b""
        ruta = urlparse(self.path).path
        if not ruta.startswith("/api/"):
            return self._responder(404, "No encontrado")
        if not self._pin_ok():
            return self._responder(403, "PIN incorrecto")
        try:
            if ruta == "/api/mouse":
                datos = json.loads(cuerpo or b"{}")
                mover_raton(datos)
                return self._responder(200, "ok")
            ok = ejecutar(ruta[len("/api/"):])
        except Exception as e:  # no tumbar el servidor por un fallo puntual
            ESTADO["mensaje"] = f"Error: {e}"
            return self._responder(500, "error")
        self._responder(200 if ok else 400, "ok" if ok else "acción desconocida")


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def ips_locales():
    """Todas las IPs IPv4 del PC (con VPN activa hay varias: la de la wifi y la de la VPN)."""
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except Exception:
        pass
    ips.append(ip_local())
    vistas = []
    for ip in ips:
        if ip.startswith(("127.", "169.254.")) or ip in vistas:
            continue
        vistas.append(ip)
    # primero las que parecen de la red doméstica
    vistas.sort(key=lambda ip: (not ip.startswith(("192.168.", "10.")), ip))
    return vistas or ["127.0.0.1"]


if __name__ == "__main__":
    faltan = []
    for modulo, paquete in (("PIL", "pillow"), ("cv2", "opencv-python")):
        try:
            __import__(modulo)
        except ImportError:
            faltan.append(paquete)
    if faltan:
        print(f"AVISO: faltan componentes: {', '.join(faltan)}.")
        print("       Sin ellos no se puede guardar ni reconocer la foto de los botones")
        print("       (Siguiente episodio, Saltar intro). El resto del mando funciona.")
        print(f"       Instálalos con:  py -m pip install {' '.join(faltan)}")
    print("=" * 60)
    print(" Mando a distancia en marcha")
    print(" En el móvil abre UNA de estas direcciones (prueba primero la 1ª):")
    for n, ip in enumerate(ips_locales(), 1):
        print(f"   {n}) http://{ip}:{PORT}")
    print(f" PIN: {PIN}")
    print(" Con VPN activa, la buena suele ser la que empieza por 192.168 o 10.")
    print(" (el móvil y el ordenador deben estar en la misma wifi)")
    print(" Ctrl+C para cerrar")
    print("=" * 60)
    if SISTEMA == "Windows":
        hilo(vigilar_ventana_principal)
    try:
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")
