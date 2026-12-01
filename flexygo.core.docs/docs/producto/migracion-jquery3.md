# jQuery 3 (versión 10.1)

!!! danger "Antes de actualizar a la 10.1: esto se rompe desde el primer día y Migrate NO lo arregla"
    Las etiquetas HTML **no vacías** escritas como autocerradas — `<i class="x"/>`, `<span/>`, `<div class="col"/>`… — **seguidas de más contenido** en HTML que pinta jQuery (código, plantillas, módulos o ayuda guardados en la base) **se ven mal en cuanto actualizas a la 10.1**: lo que va detrás queda metido dentro (textos dentro de iconos, botones que desaparecen, filas descolocadas).

    **No esperes a la 10.2.** Corrígelo **antes** de actualizar: escribe la etiqueta con su cierre, `<i class="x"></i>`. El cambio funciona igual con jQuery 2, así que puedes hacerlo ya. Cómo encontrarlas: apartado **2.1** y el escáner del apartado **3**.

    Si un entorno ya actualizado se rompe y no da tiempo, el ajuste **`jQueryLegacy`** (apartado 5) vuelve a jQuery 2 como **emergencia**: es inseguro y desaparece en la 10.2.

A partir de la **versión 10.1** Flexygo Core sirve **jQuery 3.8.0** en lugar de jQuery 2.2.4, con **jQuery Migrate 3.6.0 en modo registro** hasta la versión 10.2. jQuery UI 1.14.2, jquery-validation 1.22.1 y Bootstrap 3.4.1 ya llegaron antes, compatibles con las dos.

Se cierran las cuatro vulnerabilidades conocidas de jQuery 2.2.4: **CVE-2020-11022** y **CVE-2020-11023** (esta última en el catálogo KEV de CISA: se está explotando), **CVE-2019-11358** y **CVE-2015-9251**.

El core ya está adaptado. Esta página es para el **código de un proyecto o producto**: el JavaScript propio, las plantillas y los scripts guardados en la base de configuración.

!!! warning "El código antiguo funciona hasta la versión 10.2"
    Con jQuery 3 se carga también **jQuery Migrate**, que devuelve lo que jQuery 3 quitó (`.size()`, `.bind()`, `xhr.success()`…) y **avisa en la consola del navegador** cada vez que se usa. Así el código antiguo sigue funcionando mientras se adapta.

    En la **versión 10.2** se quitan **jQuery Migrate** y el ajuste **`jQueryLegacy`**. A partir de ahí, lo que no se haya corregido deja de funcionar. Hay que corregirlo antes.

    Hay una sola cosa que Migrate **no** arregla: las etiquetas escritas como `<i class="x"/>` seguidas de más HTML (apartado 2.1). Esas se ven mal desde el primer día con jQuery 3.

[:fontawesome-solid-file-code: Descargar jquery3-scan.py](../files/jquery3-scan.py){ .md-button .md-button--primary }

---

## 1. Pasos

1. **Abrir la consola del navegador** en las pantallas propias (apartado 6): cada aviso `JQMIGRATE:` dice qué es antiguo y desde dónde se llama.
2. **Escanear** el proyecto con `jquery3-scan.py` (apartado 3) para encontrar también lo que no se ha visitado. Solo lee: no cambia nada.
3. **Corregir** con la tabla del apartado 2 (y la de avisos del apartado 6) y la receta git del apartado 4.
4. **Probar** las pantallas donde cuelga cada aviso, con la consola abierta: sin errores y sin avisos `JQMIGRATE` que vengan del código del proyecto.
5. Solo si algo se rompe en producción y no da tiempo a corregirlo: activar el ajuste **`jQueryLegacy`** (apartado 5) como **interruptor de emergencia**. Es inseguro y desaparece en la 10.2.

Lo que más se va a ver, con mucha diferencia, es **`<etiqueta/>` seguida de más HTML** (2.1). Lo demás es poco y está en la tabla.

---

## 2. Qué cambia y cómo se arregla

| Categoría | Qué es | Qué hacer |
|---|---|---|
| **A** | Se rompe con jQuery 3. Migrate lo sostiene hasta la 10.2, salvo `<etiqueta/>` (2.1), que se rompe ya | Corregirlo antes de la 10.2; `<etiqueta/>`, cuanto antes |
| **A2** | Funciona distinto con jQuery 3 | Probar la pantalla donde se usa |
| **B** | Obsoleto: funciona y Migrate avisa | Cambiarlo cuando se toque ese código |
| **C** | Solo importa para jQuery 4 (no en esta versión) | Inventario |
| **D** | jQuery UI 1.12+ | Revisar |
| **E** | jquery-validation: los mensajes propios salen como texto | Revisar los mensajes con etiquetas |
| **F** | Saneador de Bootstrap 3.4.1 en popovers y tooltips con `html: true` | Revisar |

| Antes | Ahora | Cat. |
|---|---|---|
| `'<i class="x"/> texto'`, `<div class="a"/><div class="b">` | `'<i class="x"></i> texto'`, `<div class="a"></div><div class="b">` | A |
| `$(document).on('ready', fn)` | `$(fn)` | A |
| `.size()` | `.length` | A |
| `.andSelf()` | `.addBack()` | A |
| `.load(fn)`, `.unload(fn)`, `.error(fn)` (como eventos) | `.on('load', fn)`… | A |
| `xhr.success(fn)` / `.error(fn)` / `.complete(fn)` | `.done(fn)` / `.fail(fn)` / `.always(fn)` | A |
| `$(sel).selector`, `.context` | Guardar el selector en una variable propia | A |
| `$.browser` | Detectar la función, no el navegador | A |
| `$('input').removeAttr('checked')` | `$('input').prop('checked', false)` | A |
| `$('flx-check').removeAttr('checked')` (o cualquier elemento que no sea un `<input>`) | Funciona igual; `.attr('checked', null)` evita el aviso de Migrate | A |
| `$(fn)` y `.ready(fn)` | Ahora siempre asíncronos: no contar con que se ejecutan en el momento | A2 |
| `$.Deferred().then(...)` | Asíncrono, como las promesas | A2 |
| `:visible` / `:hidden` | Un elemento sin caja (sin alto ni ancho) cuenta como oculto | A2 |
| `.removeAttr('disabled')`, `'required'`… | Mismo resultado; en un `<input>`, `.prop('disabled', false)` evita el aviso | B |
| `.bind` / `.unbind` / `.delegate` / `.undelegate` | `.on` / `.off` | B |
| `.hover(f, g)` | `.on('mouseenter', f).on('mouseleave', g)` | B |
| `deferred.pipe(...)` | `.then(...)` | B |
| `.click(fn)`, `$.trim`, `$.isNumeric`, `$.isArray`, `:first`, `:eq(n)`… | Siguen funcionando en jQuery 3. Se cambian con el paso a jQuery 4 | C |
| `dialogClass: 'x'` | Funciona (Flexygo deja `$.uiBackCompat` puesto). Para el futuro, añadir `classes: { 'ui-dialog': 'x' }` | D |
| `.zIndex()` de jQuery UI | Ya no existe: calcularlo o quitarlo | D |

### 2.1 `<etiqueta/>` seguida de más HTML

jQuery 2 convertía `<i class="x"/>` en `<i class="x"></i>` antes de pintar. jQuery 3 ya no lo hace (es justo la vulnerabilidad CVE-2020-11022/11023), y el navegador trata `<i class="x"/>` como una etiqueta **abierta**: todo lo que va detrás se mete dentro.

```html
<!-- plantilla -->
<div><i class="flx-icon icon-clock"/> {{Fecha}}</div>
<!-- jQuery 2 pintaba -->      <div><i class="flx-icon icon-clock"></i> 12/11/2026</div>
<!-- jQuery 3 pinta -->        <div><i class="flx-icon icon-clock"> 12/11/2026</i></div>
```

El texto queda dentro del icono y sale con la fuente de iconos; unas cabeceras de columnas con `<div class="col-2"/>` quedan anidadas una dentro de otra; una casilla `<flx-check …/>` se mete dentro de la anterior.

- Pasa en **cualquier sitio donde se escriba HTML**: plantillas de objeto (`Objects_Templates`, `Objects_Templates_Groups`), `HTMLText` de módulos, plantillas de kanban, timeline y planner, `DirectTemplate` de propiedades, ayuda, y el `.ts`/`.js` del proyecto.
- No pasa con una etiqueta sola (`$('<div/>')`), con las que no tienen cierre (`<br/>`, `<img …/>`, `<input …/>`), dentro de un `<svg>`, cuando detrás solo vienen cierres hasta el final (`<td><i class="x"/></td>`), ni cuando lo siguiente cierra al padre con otro nombre (`<flx-code><flx-map …/></flx-code>`).
- **Sí pasa** si el cierre que sigue es del mismo tipo (`<div><div style="clear:both"/></div><div>…`: ese `</div>` cierra la de dentro y lo que viene detrás se queda dentro del padre), con `<i/>`, `<b/>`, `<a/>`, `<small/>`, `<strong/>` y demás etiquetas de formato aunque luego cierre el padre (el navegador las reabre detrás), y siempre con `<iframe/>` o `<textarea/>` (lo que sigue pasa a ser su texto). También dentro de una plantilla (`{{IsDefault|bool:<i …/>}}`) o en una etiqueta repartida en varias líneas.
- **jQuery Migrate no avisa de esto por sí solo**: su único parche para ello devuelve el comportamiento inseguro. Flexygo añade un aviso propio, sin cambiar nada: `JQMIGRATE: HTML tags must be properly nested and closed: …`.
- El arreglo es siempre el mismo y no cambia nada con jQuery 2: cerrar la etiqueta, `<i class="x"></i>`.

---

## 3. El escáner

`jquery3-scan.py` (Python 3.8 o posterior, sin dependencias) lee el proyecto y deja un informe `.txt` y uno `.json` en la carpeta que se le diga. **No escribe en el repositorio ni en la base.** Termina con código 0 si no hay nada de la categoría A y con 1 si lo hay.

**Con proyecto** (repositorio git del producto o del cliente):

```bash
python jquery3-scan.py repo C:\repos\MiProducto --out C:\temp\jquery3
```

Lee el `.ts`/`.js` propio (salta la copia del core, las librerías de terceros y lo offline), las vistas `.cshtml`/`.html`, el C# que devuelve JavaScript (`JSCode`) y los guiones de `staticdata` de la base de configuración: los descodifica (también el `$` que los guiones escriben como `NCHAR(36)`) y revisa columna por columna las que llevan JavaScript o HTML. Las filas de origen 0 son del core y se saltan (`--include-origin0` para verlas). Los guiones `*_origin_0_system_customizations.sql` se leen como texto.

**Sin proyecto** (aplicación instalada; lo lanza quien tenga acceso a SQL Server):

```bash
set SQLCMDPASSWORD=...
python jquery3-scan.py db --server MISERVIDOR --database MiApp_IC --user flxuser --webroot D:\Sites\MiApp\wwwroot --data-database MiApp_Data --out C:\temp\jquery3
```

- Solo hace `SELECT`, con `sqlcmd` (tiene que estar en el `PATH`). Sin `--user` usa la autenticación de Windows. La contraseña se lee de `SQLCMDPASSWORD`, nunca de la línea de órdenes.
- Revisa las mismas columnas en las filas con origen distinto de 0, los ficheros JavaScript que el proyecto tiene registrados en `Plugins` e `Interfaces_Types_JS` (si se da `--webroot`), la carpeta `custom/` y el SQL de vistas y procedimientos que escribe `$(` en HTML.
- Una DLL de un proveedor con JavaScript dentro no se puede revisar ni corregir desde aquí: es de quien la compila.
- `--no-snippets` deja fuera las líneas de código, para poder pasar el informe a otra persona.

**Columnas que revisa:** `Processes.Code` y `JSforParams`; `Modules.ScriptText`, `JSAfterLoad`, `HTMLInit` y `HTMLText`; `Pages.Script`; `Skins.Script`; `Interfaces.Script`; `Objects_Templates.Body`, `Header`, `Footer` y `Empty`; `Objects_Templates_Groups.Header` y `Footer`; `OnChangeJsFunction`, `SearchFunction`, `AllowNewFunction` y `DirectTemplate` de `Objects_Properties`, `Objects_Properties_Templates`, `Processes_Params` y `Reports_Params`; `Scheduler.OnClickJS` y `OnClickDayJS`; las funciones y plantillas de `Timelines_Settings`, `PlannerModeCards`, `PlannerModesObjects` y `Kanban_Settings`; `Tours_Actions.EnterCode` y `LeaveCode`; `Notices.JavaFunction`; `Help.HTMLText` y `Help_Cultures.HTMLText`; `Modules_Containers.TemplateHtml` y `Layouts.LayoutTemplate`. Las tablas `Offline_*` no: la aplicación offline lleva su propio jQuery.

Cada aviso lleva categoría, patrón, dónde está (fichero y línea, o tabla, columna y clave de la fila) y la línea de código. Medido en siete productos, de 265 avisos solo 3 no eran un cambio real (un `removeAttr('checked')` sobre un elemento que no es un `<input>`, que el escáner no puede distinguir).

---

## 4. Con el proyecto en git

1. Rama propia desde la rama base del producto.
2. **Un commit por tipo de cambio**: etiquetas cerradas, `removeAttr`/`prop`, el resto de la tabla.
3. Los cambios de `staticdata` se hacen **en la base del producto** (o en el guion, con cuidado de no romper el JSON) y se vuelven a scriptar con el origen que tenga la fila.
4. Comprobar:
   - el escáner, a **0 avisos de la categoría A**;
   - el producto compila contra el core de la versión 10.1;
   - las pantallas de cada aviso, con la consola sin errores y sin `JQMIGRATE` del producto;
   - el `dotnet test` del producto.

Todos los arreglos de la categoría A funcionan igual con jQuery 2.2.4: se pueden entregar antes de actualizar el core.

---

## 5. El ajuste `jQueryLegacy` (interruptor de emergencia)

**Solo para una emergencia**: si al actualizar algo del proyecto deja de funcionar en producción y no se puede corregir en el momento. Es un ajuste de la base de configuración (grupo *System*) que, puesto a `true`, vuelve a servir **jQuery 2.2.4** en todas partes: la aplicación, las pantallas de inicio de sesión (contraseña olvidada, doble factor…) y el diseñador de informes. Se cambia desde la ficha del ajuste, sin reiniciar. Con él no se carga Migrate, que necesita jQuery 3, y por eso tampoco hay avisos en la consola.

!!! danger "Inseguro, y desaparece en la 10.2"
    - **Vuelve a abrir la CVE-2020-11023**, que se está explotando. Mientras está puesto, a los diseñadores les sale un aviso en cada carga de la aplicación.
    - **En la versión 10.2 se quita**, junto con jQuery 2.2.4 y jQuery Migrate. No es una forma de seguir con el código antiguo: es un parche de horas o días mientras se corrige.

- Tras cambiarlo, el inicio de sesión lo recoge en la siguiente visita a la pantalla de entrada o a la aplicación.
- El código adaptado (apartado 2) funciona con los dos, así que se puede corregir con el ajuste puesto y quitarlo en cuanto esté.

---

## 6. La consola del navegador: qué dice cada aviso

Abre la aplicación, pulsa **F12** (o clic derecho → **Inspeccionar**) y ve a la pestaña **Consola**. Recorre las pantallas del proyecto: cada vez que el código usa algo antiguo sale un aviso amarillo que empieza por **`JQMIGRATE:`**, una sola vez por mensaje, con la traza de quién lo llamó. Despliega la traza: la primera línea que no es de `jquery` ni de `jquery-migrate` es el código que hay que cambiar (un fichero del proyecto, una plantilla o un script de la base).

Para ver todos los avisos juntos, escribe en la consola `jQuery.migrateWarnings`.

| El aviso dice… | Qué es antiguo | Cómo se arregla |
|---|---|---|
| `HTML tags must be properly nested and closed: …` | Una etiqueta escrita `<i class="x"/>` seguida de más HTML. **Ya se ve mal** (apartado 2.1) | Cerrarla: `<i class="x"></i>` |
| `jQuery.fn.size() is deprecated and removed; use the .length property` | `.size()` | `.length` |
| `jQuery.fn.andSelf() is deprecated and removed, use jQuery.fn.addBack()` | `.andSelf()` | `.addBack()` |
| `'ready' event is deprecated` | `$(document).on('ready', fn)` | `$(fn)` |
| `jQuery.fn.load() is deprecated` (también `unload()`, `error()`) | `.load(fn)` como evento | `.on('load', fn)` |
| `jQXHR.success is deprecated and removed` (también `error`, `complete`) | `$.ajax(...).success(fn)` | `.done(fn)`, `.fail(fn)`, `.always(fn)` |
| `jQuery.fn.bind() is deprecated` (también `unbind`, `delegate`, `undelegate`) | `.bind` / `.unbind` / `.delegate` / `.undelegate` | `.on` / `.off` |
| `jQuery.fn.hover() is deprecated` | `.hover(f, g)` | `.on('mouseenter', f).on('mouseleave', g)` |
| `deferred.pipe() is deprecated` | `.pipe(...)` | `.then(...)` |
| `jQuery.fn.removeAttr no longer sets boolean properties: checked` (o `disabled`, `required`…) | `.removeAttr('checked')` en un `<input>` | `.prop('checked', false)`. En un elemento que no es `<input>` (`flx-check`, `flx-switch`), `.attr('checked', null)` |
| `jQuery.fn.toggleClass( boolean ) is deprecated` | `.toggleClass(true)` o `(false)` sin clase | Indicar la clase: `.toggleClass('x', estado)` |
| `jQuery( '#' ) is not a valid selector` | `$('#')` (por ejemplo con un id vacío) | Comprobar que el id no está vacío antes de buscar |
| `jQuery.fn.offset() requires a valid DOM element` | `.offset()` sobre nada o sobre `window` | Llamarlo solo sobre un elemento que exista |
| `JSON-to-JSONP auto-promotion is deprecated` | `$.ajax` con `dataType: 'json'` y `callback=?` en la URL | `dataType: 'jsonp'` |

Lo que **no** sale en la consola, a propósito:

- Lo que solo importa para jQuery 4: atajos de evento (`.click(fn)`…), `$.trim`, `$.isNumeric`, `$.isArray`, `$.isFunction`, `$.type`, `$.proxy`, `$.now`, `.css()` con números, `.attr(x, false)` y el valor de los atributos booleanos, entre otros. Siguen funcionando igual en jQuery 3; están callados para que no tapen lo de ahora. El escáner los lista como categoría C.
- Los avisos de una librería de terceros (`bind` de colResizable, mCustomScrollbar, touch-punch, are-you-sure…) son de la librería y no hay que hacer nada.
- El código de las pantallas de cuenta (entrada, contraseña olvidada) y del diseñador de informes: ahí no se carga Migrate. El escáner sí lo lee.

Los nombres de todos los avisos y su explicación: [warnings.md de jquery-migrate](https://github.com/jquery/jquery-migrate/blob/3.x-stable/warnings.md).
