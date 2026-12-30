# bot-brechas

Vigila el feed RSS de [brechas.es](https://brechas.es/rss.xml) y avisa por Telegram de cada brecha nueva. Revisa el feed cada 15 minutos.

Todos los comandos son para PowerShell, desde la carpeta del proyecto. Necesitas Python 3.

## 1. Instalar dependencias

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Configurar el `.env`

```powershell
Copy-Item .env.example .env
notepad .env
```

Pega en `TELEGRAM_TOKEN` el token que te dio [@BotFather](https://t.me/BotFather) y guarda. No subas `.env` a ningún repositorio.

## 3. Sacar el chat ID

Después de haber escrito algún mensaje a tu bot:

```powershell
.\.venv\Scripts\python.exe get_chat_id.py
```

Copia el número en `TELEGRAM_CHAT_ID` dentro de `.env`. Si no aparece nada, escribe otra vez al bot (Telegram solo guarda los mensajes 24 horas).

## 4. Ejecutar

```powershell
.\.venv\Scripts\python.exe bot.py
```

Para pararlo, pulsa `Ctrl+C`. En local solo avisa mientras esté en marcha y el equipo no esté suspendido.

La primera vez no envía nada: apunta las entradas actuales en `seen.json` como ya vistas.

Para hacer una sola revisión y terminar:

```powershell
.\.venv\Scripts\python.exe bot.py --once
```

## Guiones de TikTok

Cuando llega una brecha de riesgo **Alto** o **Muy alto**, el bot envía primero el aviso y después, como respuesta a ese mensaje, un guion de 30-35 segundos escrito por Claude a partir de la ficha.

1. Crea una clave en [platform.claude.com](https://platform.claude.com/settings/keys). La API se paga aparte de la suscripción a Claude y necesita saldo.
2. Añádela a tu `.env`:

   ```
   ANTHROPIC_API_KEY=tu-clave
   ```

3. Instala las librerías nuevas:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

Para usarlo en GitHub Actions, añade también el Secret `ANTHROPIC_API_KEY`.

**Arranque del vídeo:** los 2 primeros segundos muestran un móvil que recibe un SMS, un correo o una llamada falsos, con la etiqueta «EJEMPLO DE ESTAFA». El mensaje se lo inventa Claude (`notificacion_ejemplo`) y el bot rechaza los que lleven enlaces, correos o teléfonos. El texto grande es `gancho_corto`. Los guiones anteriores a este cambio no los tienen y empiezan en el gancho: pulsa 🔄 para generar uno nuevo.

**Cierre del vídeo:** es la constante `CIERRE`, al principio de `guion.py` (los clips de `/noticia` tienen el suyo en `noticia.py`). Ahora invita a seguir a **Brechazo**; la versión para cuando haya vídeos en YouTube está comentada justo debajo.

**Modelo:** por defecto `claude-sonnet-5-6`. Para cambiarlo, usa `ANTHROPIC_MODEL` en `.env`; en GitHub, créalo en **Settings → Secrets and variables → Actions → Variables**.

**Gasto:** como mucho 5 guiones por revisión, con 4.000 tokens de salida cada uno (unos céntimos por guion con el modelo por defecto). Conviene fijar además un límite mensual en la consola de Claude.

**Si falla Claude**, el aviso ya está enviado: el error queda en el log (en GitHub la ejecución sigue en verde) y ese guion no se reintenta. Sin clave, el bot funciona igual, solo sin guiones.

**Revisa cada guion con la ficha antes de grabar**: lo escribe una IA y puede equivocarse.

## Revisar los guiones desde Telegram

Cada guion llega con tres botones:

| Acción | Qué hace |
| --- | --- |
| **✅ Hacer clip** | Lo pone en la cola (`approved.json`) y responde «Aprobado, en cola para montar el clip». Después te llega el vídeo. |
| **🔄 Otro guion** | Genera otra versión, con los mismos botones. |
| **❌ Descartar** | Lo descarta y borra del chat el aviso, el guion, sus versiones anteriores y tus respuestas. No envía ningún mensaje: verás que desaparecen. |
| **Responder con texto** | Tu texto pasa a ser la locución, y su primera frase, el gancho en pantalla. Después pulsa ✅ para ponerlo en cola (si ya estaba aprobado, se actualiza solo). |

El bot solo hace caso al chat de `TELEGRAM_CHAT_ID`.

**Al escribir tu propia locución:** separa con una línea en blanco el gancho, qué ha pasado, qué hacer y el cierre, para que el vídeo cambie de escena donde quieres. Sin párrafos, el bot reparte las frases de forma aproximada. Si no nombras a Brechazo en la última frase, añade el cierre habitual. Tu primera frase (hasta el primer punto, `?` o `!`) es también el gancho que se ve en pantalla; si pasa de 14 palabras, el bot te avisa pero lo usa igual. El móvil del principio, los datos y los consejos **que se ven en pantalla** no cambian: si hay un error en ellos, pide otro guion con 🔄.

**Limpieza del chat** (`limpieza.py`):

- Al enviar el clip se borran las confirmaciones y las versiones que no elegiste. Quedan el aviso, el guion final (con tu texto, si lo cambiaste) y el vídeo.
- Los mensajes de brechas descartadas o con el clip enviado se borran al cumplir 40 horas (`HORAS_LIMPIEZA`), **incluido el vídeo: guárdalo antes**. Los de brechas pendientes o en cola no se tocan.
- Telegram no deja borrar mensajes de más de 48 horas. Si pasa, queda en el log; en un guion descartado, además, se quitan los botones.
- Los avisos sin guion (riesgo bajo o medio) no se borran.

**Incidentes que no están en brechas.es:** envía `/noticia <url>` con el enlace de un artículo. Llega un guion con los mismos botones, escrito solo con los hechos del artículo. En el vídeo, la etiqueta es «NOTICIA» y la fuente, el medio. Si no hay datos de usuarios afectados, el guion trata del riesgo indirecto (por ejemplo, correos falsos) y muestra lo que la empresa dice que no se vio afectado. Si la web bloquea al bot o el artículo es de pago, te lo dice.

Para probar un artículo en tu PC sin usar Telegram (gasta una llamada a Claude):

```powershell
.\.venv\Scripts\python.exe noticia.py https://ejemplo.com/articulo
```

**No es instantáneo.** Las pulsaciones se leen en cada ejecución: como pronto tardan hasta 15 minutos, y más si GitHub se retrasa. Pulsa una vez y espera el mensaje de respuesta. Telegram solo guarda las pulsaciones 24 horas.

**Usa un solo sitio a la vez.** Si ejecutas el bot en tu PC mientras está activo en GitHub, cada uno se queda con parte de las pulsaciones.

**Privacidad:** si el repositorio es público, cualquiera puede leer `approved.json` y `state.json`, incluidos los textos que escribas.

## Clips automáticos

Cuando apruebas un guion, `clips.py` genera la voz con ElevenLabs, monta el vídeo con Remotion (1080x1920, sin música) y te lo envía como respuesta al guion.

- **Voz:** necesita `ELEVENLABS_API_KEY` y `ELEVENLABS_VOICE_ID`. A la clave le basta el permiso de texto a voz. Las voces de la biblioteca de ElevenLabs no funcionan por API con el plan gratuito, y ese plan tampoco permite uso comercial. Cada clip gasta unos 800 créditos.
- **Modelo:** por defecto `eleven_multilingual_v2`; se cambia con `ELEVENLABS_MODEL`. La velocidad (`SPEED`, de 0.7 a 1.2) y la estabilidad están en `voz.py`; los modelos v3 ignoran la velocidad.
- **Pausas:** `pausas.py` recorta los silencios de más de 0,25 s (`PAUSA_MAXIMA`), quita el del principio y ajusta los subtítulos.
- **Límites:** 2 clips por ejecución y 3 intentos por guion. Si algo falla, te avisa por Telegram y lo reintenta; cada reintento en GitHub vuelve a gastar créditos si la voz ya se había generado. Tras el tercer fallo, pulsa ✅ otra vez para volver a ponerlo en cola.
- **Diseño:** está en `video/src`. Los colores y la zona segura, en `tema.ts`.

Para montar en tu PC los clips en cola (hace falta [Node](https://nodejs.org)):

```powershell
cd video
npm ci
cd ..
.\.venv\Scripts\python.exe clips.py
```

Para ver y retocar el diseño con datos de muestra: `npm run studio` dentro de `video`.

Remotion es gratis para particulares y equipos de hasta 3 personas ([licencia](https://www.remotion.dev/docs/license)). Las fuentes incluidas son libres (licencia OFL, en `video/public/fonts`).

## Despliegue en GitHub Actions

Así GitHub revisa el feed cada 15 minutos, aunque tu ordenador esté apagado.

**Antes de empezar:** si tienes el bot en marcha en tu PC, páralo con `Ctrl+C`. Con los dos a la vez recibirías avisos repetidos.

### 1. Crear el repositorio

Entra en [github.com/new](https://github.com/new), ponle el nombre `bot-brechas` y **no** marques la opción de añadir README, `.gitignore` ni licencia.

Elige la visibilidad teniendo en cuenta los minutos:

| Repositorio | Coste de ejecutarlo cada 15 minutos |
| --- | --- |
| **Public** | Gratis. Cualquiera puede ver el código, `seen.json` y los logs, pero no los Secrets. |
| **Private** | Con la cuenta gratuita hay unos 2.000 minutos al mes y este bot gasta unos 3.000: se pararía hacia el día 20. |

Si lo quieres privado, cambia el cron en `.github/workflows/check-brechas.yml` a `"7,37 * * * *"` (cada 30 minutos, unos 1.500 minutos al mes).

### 2. Subir el proyecto

Cambia `TU_USUARIO` por tu usuario de GitHub:

```powershell
git init -b main
git add .
git status
```

Comprueba en la lista que **no** aparece `.env` y que sí aparece `seen.json`. Después:

```powershell
git commit -m "Bot de brechas"
git remote add origin https://github.com/TU_USUARIO/bot-brechas.git
git push -u origin main
```

Si es la primera vez que usas git, el `commit` te pedirá identificarte. Ejecuta esto y repítelo:

```powershell
git config --global user.name "Tu nombre"
git config --global user.email "tu-correo@ejemplo.com"
```

El correo queda visible en los commits. Para ocultar el tuyo, usa la dirección `noreply` que aparece en [Settings → Emails](https://github.com/settings/emails).

### 3. Añadir los Secrets

En el repositorio: **Settings → Secrets and variables → Actions → New repository secret**. Crea estos, con los mismos valores que tienes en `.env` (sin comillas ni espacios):

- `TELEGRAM_TOKEN`
- `TELEGRAM_CHAT_ID`
- `ANTHROPIC_API_KEY` (solo si quieres guiones)
- `ELEVENLABS_API_KEY` y `ELEVENLABS_VOICE_ID` (solo si quieres clips)

El token y las claves solo van en tu `.env` y en los Secrets: no los escribas en ningún otro archivo.

### 4. Primera ejecución a mano

1. Abre la pestaña **Actions** y elige **check-brechas** en la columna izquierda.
2. Pulsa **Run workflow → Run workflow**.
3. Entra en la ejecución y abre el paso **Revisar el feed**. Debe salir en verde.

Como subes tu `seen.json`, lo normal es ver `0 nuevas` y no recibir nada. Para comprobar que los Secrets funcionan:

1. En la web de GitHub, abre `seen.json`, pulsa el lápiz, borra una línea con un enlace (que no sea la última) y haz commit.
2. Lanza el workflow otra vez.
3. Debe llegarte esa brecha por Telegram, y en el repositorio aparecerá un commit `chore: actualizar estado del bot`.

### Después del despliegue

- El workflow sube commits al repositorio. Antes de cambiar algo en tu PC, ejecuta `git pull`. Si has ejecutado el bot en local y `git pull` se queja de `seen.json`, `state.json` o `approved.json`, descarta tu copia con `git restore` seguido del nombre del archivo y repite.
- GitHub no garantiza la hora exacta: las ejecuciones programadas pueden retrasarse o saltarse alguna.
- Si una ejecución falla, sale en rojo en **Actions**. Lo que no se haya podido enviar se reintenta en la siguiente.
- Para pararlo: **Actions → check-brechas → ··· → Disable workflow**.

## Probar que llegan los avisos

1. Ejecuta el bot una vez para que se cree `seen.json` y páralo.
2. Abre `seen.json` y borra una línea con un enlace (que no sea la última, para que siga siendo JSON válido).
3. Vuelve a ejecutar el bot: te llegará esa brecha por Telegram.

## A tener en cuenta

- El feed solo incluye las 20 entradas más recientes. Si el bot está parado mucho tiempo, puede perderse alguna.
- El feed se ordena por la última revisión editorial: una brecha antigua que se revise puede volver a aparecer y avisarse como nueva. La fecha del aviso original suele venir en el resumen.
