https://github.com/Jesus1fs/mando-universal/releases/latest/download/mando_remoto.py
# Tutorial de instalación: mando a distancia para el móvil

Con este mando controlas desde el móvil el reproductor que tienes abierto en el PC: play/pausa, saltos, volumen, pantalla completa, siguiente episodio y un touchpad para mover el ratón. Está pensado para Cinubo y se adapta a Netflix, Disney+, Prime Video, HBO Max y DAZN.

Tiempo estimado: 10 minutos la primera vez.

## Antes de empezar

Necesitas:
- Un PC con **Windows 11**.
- Un móvil con navegador (Chrome, por ejemplo).
- Que el PC y el móvil estén en **la misma red**. Vale la zona Wi-Fi (punto de acceso) del móvil.
- El archivo `mando_remoto.py`.

---

## Paso 1. Instalar Python

1. Abre una consola: pulsa la tecla Windows, escribe `cmd` y pulsa Enter.
2. Escribe `py --version` y pulsa Enter.
   - Si sale algo como `Python 3.x.x`, ya lo tienes: ve al **Paso 2**.
   - Si da error, sigue con los puntos siguientes.
3. Descarga Python desde **python.org** (botón "Download Python").
4. Ejecuta el instalador y marca la casilla **"Add Python to PATH"** antes de pulsar "Install Now".
5. Cierra la consola, ábrela de nuevo y repite `py --version` para comprobarlo.

> Si escribes `python` y Windows abre la Microsoft Store, es un acceso directo falso. En este tutorial se usa siempre **`py`**, que evita ese problema.

## Paso 2. Preparar la carpeta

1. Crea una carpeta, por ejemplo `Documentos\Mando`.
2. Guarda dentro `mando_remoto.py`.
3. Abre la carpeta, haz clic en la barra de direcciones del explorador, escribe `cmd` y pulsa Enter. Se abre una consola **ya situada en esa carpeta**.

## Paso 3. Instalar los componentes

En esa consola, escribe:

```
py -m pip install pyautogui pillow opencv-python
```

Qué hace cada uno:

| Paquete | Para qué sirve |
|---|---|
| `pyautogui` | Pulsa teclas y mueve el ratón del PC |
| `pillow` | Hace la foto del botón al calibrar |
| `opencv-python` | Reconoce el botón en pantalla aunque cambies la ventana de sitio |

Puede tardar un minuto. Cuando termine, comprueba que todo quedó bien:

```
py -c "import pyautogui, PIL, cv2; print('Todo OK')"
```

Debe responder `Todo OK`. Si da `No module named ...`, repite el comando de instalación.

> **Importante: usa siempre `py` para instalar y para ejecutar.** En un mismo PC puede haber varios Pythons (por ejemplo 3.13 y 3.15), y cada uno tiene sus propios paquetes. Si instalas con uno y ejecutas con otro, el programa no los encuentra.

> **Sobre Pillow:** el usuario que escribió este tutorial **nunca instaló Pillow por su cuenta**. En su primera instalación solo había `pyautogui`. Sin Pillow y sin OpenCV el mando sigue funcionando, pero "Siguiente episodio" y "Saltar intro" no pueden reconocer el botón por imagen. Por eso este paso los incluye.

## Paso 4. Arrancar el mando

Hay dos formas de abrirlo.

**Opción A: desde la consola**

```
py mando_remoto.py
```

**Opción B: con doble clic**

Abre la carpeta en el explorador de archivos y haz **doble clic en `mando_remoto.py`**. Se abre una ventana negra con las direcciones y el PIN, igual que en la opción A. Es la forma más cómoda para el día a día.

Dos cosas a tener en cuenta con el doble clic:
- Se ejecuta con el Python que Windows tenga asociado a los archivos `.py`, que puede no ser el mismo que usa `py` en la consola. Si tienes varios Pythons y los componentes del Paso 3 están en otro, no los encontrará.
- Si hay un error, la ventana puede cerrarse en seguida y no verás el motivo. En ese caso, abre el programa con la Opción A, que deja el mensaje a la vista.

Con cualquiera de las dos formas, si Windows muestra el aviso del **Firewall**, pulsa **"Permitir acceso"** en **redes privadas**. Sin esto, el móvil no podrá conectarse.

La consola mostrará algo así:

```
Mando a distancia en marcha
 1) http://192.168.1.35:8765
 PIN: 483920
```

- Si aparece un aviso de componentes que faltan, vuelve al Paso 3.
- **No cierres esta ventana** mientras uses el mando.
- El PIN cambia cada vez que arrancas el programa.

## Paso 5. Conectar el móvil

1. Conecta el móvil a la **misma red** que el PC.
2. Abre el navegador del móvil y escribe la dirección que empiece por **`192.168.`** o **`10.`**, con `:8765` al final. Por ejemplo: `http://192.168.1.35:8765`.
3. Escribe el **PIN** de la consola.
4. Elige la app que vas a usar:
   - **Cinubo**
   - **Netflix · Disney+ · Prime Video**
   - **HBO Max · DAZN · otras**

Consejo: en el menú de Chrome, "Añadir a pantalla de inicio" te deja un acceso directo.

Si la consola muestra varias direcciones, prueba con la primera. Con una VPN activa, evita la dirección del adaptador de la VPN.

## Paso 6. Calibrar "Siguiente episodio"

Este paso se hace **una sola vez** por app y sirve para que el mando sepa cómo es el botón.

**En Cinubo**
1. En el PC, abre la ficha de un capítulo, con la página arriba del todo, para que se vea el botón **SIGUIENTE →**.
2. En el móvil, abre el desplegable **"Calibrar botones de clic"** y pulsa **"Calibrar Siguiente episodio"**.
3. El botón mostrará **"Calibrando 5 segundos…"**. En ese tiempo, coloca el ratón del PC sobre el **centro** del botón SIGUIENTE →.
4. Espera el mensaje **"Guardado … con foto del botón"**.

**En Netflix, Disney+, Prime Video y otras**
1. Abre un vídeo y mueve el ratón para que se vean los botones del reproductor.
2. En el móvil, pulsa **"Calibrar Siguiente del reproductor 1"** (o **"Saltar intro"**).
3. En los 5 segundos siguientes, coloca el ratón sobre el centro del botón.

La calibración se guarda en el archivo `mando_config.json` y en archivos `plantilla_*.png`, dentro de la misma carpeta. No hace falta repetirla cada día, pero **no los borres**. Hay que recalibrar si cambias el zoom de la app o la escala de Windows.

## Paso 7. Usarlo

1. En el PC, abre la serie o película.
2. **Haz clic una vez sobre el vídeo** para que reciba las teclas.
3. Controla desde el móvil.

| Control | Qué hace |
|---|---|
| ⏯ Play / Pausa | Pausa o reanuda |
| ⏪ / ⏩ | Salta 5 o 10 segundos, según la app |
| ⛶ Pantalla completa | Entra o sale de pantalla completa |
| Vol − / Silenciar / Vol + | Volumen del reproductor |
| ⏭ Siguiente episodio | Pasa al siguiente capítulo |
| 🧹 Cerrar ventanas emergentes | Cierra las ventanas de publicidad (solo en Cinubo) |
| ⏩ Saltar intro | Salta la intro (en las apps que no son Cinubo) |
| Touchpad | Un dedo: mover. Toque: clic. Dos dedos: clic derecho o scroll |
| ➕ Más opciones | Saltos largos, subtítulos, volumen de Windows y segundos por flecha |
| ⇄ Cambiar app | Vuelve a la pantalla de elegir app |

Para cerrar el mando, cierra la ventana de la consola o pulsa `Ctrl+C`.

---

## Si algo falla

| Problema | Qué hacer |
|---|---|
| `No module named 'pyautogui'` | Instala con `py -m pip install pyautogui pillow opencv-python`. Usa siempre `py` |
| Al escribir `python` se abre la Microsoft Store | Usa `py` en su lugar |
| Con doble clic la ventana se abre y se cierra al instante | Hay un error que no da tiempo a leer. Ábrelo con `py mando_remoto.py` desde la consola para verlo. Suele ser que faltan paquetes en ese Python |
| El móvil no conecta | Prueba la dirección que empiece por `192.168.` o `10.`. Comprueba que Windows tenga la red como **Privada** y que permitiste el Firewall |
| No conecta y tienes una VPN | Apágala un momento y prueba. Si así funciona, excluye tu red local (`192.168.0.0/16`) en los ajustes de la VPN |
| "PIN incorrecto" | El PIN cambia en cada arranque. Tras 5 fallos se bloquea 1 minuto |
| Al calibrar sale "no pude guardar la foto" | Falta Pillow. Repite el Paso 3 |
| "Siguiente episodio" pulsa en el sitio equivocado | Falta OpenCV o la ventana ha cambiado. Repite el Paso 3 y recalibra |
| Las teclas no responden | Haz clic una vez sobre el vídeo en el PC |
| Ves una versión antigua del mando | El programa viejo sigue abierto. Ciérralo y arranca de nuevo |

## Actualizar el programa

1. Cierra la consola del mando.
2. Sustituye `mando_remoto.py` por la versión nueva, en la misma carpeta. Deja los archivos `mando_config.json` y `plantilla_*.png`.
3. Arranca con `py mando_remoto.py` y recarga la página del móvil.

## Seguridad

- Úsalo solo en tu red local. **No abras el puerto 8765 en el router.**
- El PIN tiene 6 cifras, pero la conexión no va cifrada. Cualquiera de tu red que lo adivine podría controlar el ratón y el teclado del PC.

## Qué está comprobado

- **En uso real:** la conexión desde el móvil con la VPN activa y los controles de teclado con PowVideo.
- **Solo con simulaciones:** el reconocimiento de botones por imagen, "Siguiente episodio", el cierre de ventanas emergentes y los perfiles. Aún no hay confirmación de que acierten siempre en el PC real.
- **Sin probar:** Netflix, Disney+, Prime Video, HBO Max y DAZN. Los atajos de Netflix y Prime Video salen de sus páginas de ayuda; los de Disney+, de una guía de 2019; HBO Max y DAZN no documentan ninguno.
