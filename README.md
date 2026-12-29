# Administraciones AG SpA

## Tipografía y compilación local

Inter se incluye en `src/app/fonts/InterVariable.woff2` y se carga con
`next/font/local`: no requiere descargar Google Fonts durante el build ni
conectarse a Google para servir la tipografía. Se conserva `--font-inter` y
los pesos de diseño 400, 500 y 600. La licencia SIL OFL está en
`src/app/fonts/OFL.txt`. Fuente original:
https://github.com/rsms/inter/tree/master/docs/font-files (InterVariable.woff2).

Use Node.js oficial 24 (`node --version`) y npm; el Node integrado en VS Code
puede rechazar el compilador nativo SWC por las restricciones de firma de macOS.
Ejecute `npm ci`, `npm run lint`, `npm run typecheck` y `npm run build`.
El comando de build utiliza Webpack, incluido en Next.js, para evitar el fallo
de Turbopack al procesar CSS en este entorno. No añade dependencias y mantiene
Turbopack para desarrollo. Lint, TypeScript y build de producción verificados.

En el resumen diario del portal, el saldo estimado se presenta primero (a la
izquierda en escritorio y arriba en móvil), con peso tipográfico 600 para
destacar el saldo restante. El capital registrado ocupa la tarjeta central,
seguido de los intereses acumulados. Este orden no modifica los cálculos.

## Retiros parciales pagados contra capital de apertura

Aplicar como postgres `supabase/migrations/202612280002_retiros_capital_apertura.sql`
después de las migraciones anteriores. Conserva la apertura confirmada y registra
pagos inmutables por referencia única. Los retiros se asignan FIFO por fecha de
origen y orden del lote, reducen capital desde la fecha de pago y conservan los
intereses ya ganados. El cálculo integra capital por días ACT/365 y redondea
una sola vez por lote; los lotes agotados conservan sus intereses anteriores.
El portal muestra cada pago y el total retirado desde el corte, separado de los
intereses históricos. No representa solicitudes pendientes ni pagos de intereses.

Esta versión admite aperturas sin aportes ni capitalizaciones posteriores.
Bloquea sobregiros, pagos futuros, cambios de fuente y modificaciones de retiros.
RLS limita la lectura al titular activo y oculta el respaldo administrativo.
Las cargas personales deben permanecer fuera de Git y comprobar identidad,
documento original, apertura previa y referencias para evitar duplicaciones.
No sobrescribir aperturas existentes que difieran de la fuente.

El generador mensual exige ahora `retiros_capital_apertura` en las exportaciones
y en Supabase; ante pagos hasta el corte bloquea el PDF para evitar emitir saldos
que omitan retiros. Mantiene disponibles los informes anteriores a esos pagos.
Verificar con `npm run lint`, `npm run typecheck`, `npm run build`,
`python3 -m unittest discover -s tests -p 'test_*.py'` y la suite SQL, incluido
`supabase/tests/retiros-capital-apertura.sql`. Aplicar la carga administrativa
y publicar el portal son pasos separados; no se ejecutan automáticamente.

## Detalle acumulado de aportes

Aplicar como postgres `supabase/migrations/202611010003_detalle_acumulado.sql`
después de las anteriores. Añade `periodos_lotes_apertura` para documentar el
inicio del período de intereses de un lote confirmado, sin modificar sus
importes, fechas de origen ni tasas. La anotación exige respaldo, es inmutable
y su fecha debe quedar entre el origen del lote y el corte de apertura. El
respaldo administrativo no se expone al cliente; RLS limita la lectura de la
fecha al titular activo. No se conceden escrituras a clientes.

La función `resumen_diario_detallado_cliente()` enriquece el resultado del RPC
existente, conservando sus totales y bloqueos. Expone por lote la fecha del
aporte, el inicio del período, sus días transcurridos y los intereses acumulados
(importe impreso al cierre más intereses posteriores). No recalcula el pasado
ni capitaliza el neto. La fecha de origen no reemplaza una fecha de reinicio.
Si no hay fecha respaldada o desglose previo, el campo correspondiente queda
desconocido. Un aporte posterior conserva cero días e interés al inicio.

Las anotaciones de fechas de cada cliente deben cargarse mediante un script
privado fuera de Git. El portal utiliza el nuevo RPC y, solo si no existe en
PostgREST, consulta el anterior: para lotes históricos nunca presenta los días
desde el corte como si fueran los días acumulados del período. Los intereses
por fila conservan redondeos de fuente y pueden diferir del total del resumen.

Validación: lint, TypeScript y build aprobados; nueve migraciones y siete
archivos de pruebas SQL aprobados en PGlite temporal con Auth simulado. Las
pruebas incluyen período anterior al origen rechazado, historial acumulado,
fechas desconocidas, cero días e interés de aportes nuevos, totales financieros
idénticos, aislamiento y denegación de escritura. La anotación privada se probó
con identidad sintética, incluidos los 53 lotes y repetición sin duplicados.
Falta ejecutar la migración y las anotaciones en Supabase, y revisar la vista
autenticada. No se ha desplegado.

## Cortes documentales posteriores a septiembre

Aplicar `supabase/migrations/202611010002_cortes_documentales.sql` como postgres
después de las anteriores. Permite fechas de corte finitas adicionales sin
cambiar aperturas ya confirmadas. Admite inicio de operación en la fecha de
corte (cero días al corte, un día a la fecha siguiente) o al día siguiente,
manteniendo la convención de las cargas antiguas. El resumen diario existente
ya utiliza esa fecha por apertura; no requiere reemplazar su función.

Una apertura documental conserva el capital y el saldo del resumen de la
fuente, incluida la capitalización que ya integra el capital. No reconstruye
transferencias históricas ni vuelve a restar intereses capitalizados. Se añade
un campo opcional para el total capitalizado reportado y dos importes opcionales
por lote para conservar los intereses y totales impresos. No se ajustan las
fechas o tasas para forzar coincidencias de redondeo. El hash de la fuente y
las diferencias entre detalle y resumen se documentan en notas administrativas.
La confirmación existente comprueba la suma de capital y la conciliación del
resumen; después, tanto el corte como sus lotes permanecen inmutables.

El portal muestra «Total ganados», «Neto», «Capital más intereses netos» y el
capitalizado reportado cuando está disponible. Los nuevos campos se consultan
por separado para que la ausencia de esta migración no oculte los saldos
existentes. Solo los lotes con importes documentales muestran esas columnas,
con una nota de fechas inferidas y redondeos. Impuestos, pagos y cargos no
informados permanecen desconocidos. Las nuevas columnas heredan RLS y solo se
concede lectura al cliente activo titular.

Los aportes posteriores al corte se cargan en `inversiones` con su fecha y
tasa confirmadas. El resumen diario los suma una sola vez: el aporte tiene
cero días e intereses en su fecha inicial, aunque los lotes anteriores sigan
devengando. Los datos personales y scripts de carga se guardan fuera de Git.
No ejecutar cargas nuevas sobre cuentas que ya tengan inversiones o apertura
sin revisar primero su estado.

Validación local: lint, TypeScript y build aprobados; ocho migraciones y siete
archivos de pruebas SQL aprobados en PGlite temporal con Auth simulado. La
prueba `supabase/tests/cortes-documentales.sql` comprueba conservación de los
redondeos de fuente, capitalización incluida una sola vez, un día después del
corte, cero interés del aporte en su fecha inicial, inmutabilidad y aislamiento.
La carga privada se verificó con identidad sintética y rechazo de duplicados.
Falta aplicar la migración y ejecutar la carga en Supabase; revisar después el
portal con la sesión del titular. No se ha desplegado ni actualizado Next.js.

## Cierres de inversiones en el portal

Para cuentas sin apertura histórica confirmada, `/clientes` muestra el último
corte registrado en `valorizaciones_inversiones`, con una fila por inversión
valorizada en esa fecha. Incluye capital, tasa, días, intereses acumulados,
capitalizados, pendientes y total. No suma inversiones ni interpreta ese corte
como saldo consolidado o total histórico de intereses de la cuenta.
Las cuentas con apertura confirmada conservan su resumen existente.

`InvestmentClosings` consulta desde el servidor con la sesión del titular,
filtro explícito por cliente y RLS. No usa claves administrativas ni modifica
datos. Distingue consultas fallidas de ausencia de cierres. No requiere nuevas
migraciones ni dependencias. Los registros deben cargarse administrativamente;
no incluir datos personales en el repositorio.

Validación: `npm.cmd run lint`, `npm.cmd run typecheck` y `npm.cmd run build`.
Para aceptación en Supabase, revisar una cuenta sin apertura con un cierre,
una sin cierres, una con apertura confirmada y el aislamiento entre titulares.
No se publica ni se despliega automáticamente.

### Intereses anteriores pagados al reinicio

Aplicar como postgres `supabase/migrations/202611010001_intereses_previos_cierre.sql`
después de las migraciones anteriores. Añade a las valorizaciones un importe
opcional `intereses_pagados_al_reinicio`: intereses anteriores totalmente
liquidados al iniciar el período de esa inversión. No representa pagos contra
los intereses de ese nuevo período. Usarlo solo cuando ese reinicio completo
esté respaldado; no sirve para retiros, pagos posteriores o impuestos.

La columna generada `intereses_ganados_historicos` suma ese importe a los
intereses acumulados del período. No modifica el capital, la tasa, los días,
los intereses pendientes ni el saldo al corte. Un historial ausente sigue
siendo desconocido. El portal muestra ganados históricos, pagados al reinicio
y el neto por inversión, sin descontar los pagos otra vez. Las etiquetas del
resumen son «Total ganados», «Pagados», «Neto» y «Capital más intereses netos».
El neto usa los intereses del período después de capitalizaciones; no presume
deducciones por impuestos o cargos desconocidos. Las cuentas existentes
mantienen sus políticas RLS y permisos de lectura.
Si falta la migración, el cierre sigue visible con un aviso de historial no
disponible. La carga administrativa privada se conserva fuera del repositorio.

Comprobación local: lint, TypeScript y build aprobados. Las siete migraciones y
los seis archivos de pruebas SQL pasaron en PGlite temporal con Auth simulado.
`supabase/tests/intereses-previos-cierre.sql` comprueba historial desconocido,
conciliación sin doble descuento, pagos inválidos, lectura propia, aislamiento,
cuenta inactiva y denegación de escritura y acceso anónimo. La carga privada
también pasó con identidad sintética, incluida su repetición y el rechazo de
un historial previo distinto. Falta aplicar la migración y la carga en Supabase
y revisar la vista autenticada. No se despliega con estos pasos. El aviso de
seguridad de Next.js observado anteriormente sigue pendiente de revisión;
este build no implica que se haya actualizado la dependencia.

## Resumen diario de intereses

Aplicar manualmente como `postgres`, después de las migraciones anteriores,
`supabase/migrations/202610290001_resumen_diario.sql`. Luego ejecutar
`supabase/tests/resumen-diario.sql` en SQL Editor (datos sintéticos, rollback).
No se ha aplicado esta migración remota ni se han desplegado estos cambios.

El portal consulta `resumen_diario_cliente()` con la sesión del titular y RLS,
sin claves administrativas. La función es de solo lectura: usa la fecha de
`America/Santiago`, interés simple ACT/365 y redondeo acumulado por lote al peso.
La fecha inicial devenga cero días; el día siguiente devenga uno. No capitaliza
automáticamente ni suma intereses diarios previamente redondeados. Los cálculos
monetarios se realizan con `numeric` en PostgreSQL; llegan como texto al servidor.

Para clientes con apertura confirmada, utiliza sus lotes residuales desde el
01/10/2026 y añade solo aportes posteriores al corte, evitando contar nuevamente
las inversiones históricas. Conserva los ajustes y pendientes del saldo histórico.
El historial confirmado se muestra separado y no se modifica. Para cuentas sin
apertura usa sus aportes desde la fecha individual de inicio de intereses.
Los aportes futuros no entran en el capital ni en el interés de hoy.

El saldo diario es una estimación sobre registros existentes, antes de movimientos
o deducciones posteriores no registrados y conciliados; no acredita disponibilidad
de retiro. Si hay capitalizaciones posteriores al corte (o cualquier capitalización
en cuentas sin apertura), el cálculo se bloquea hasta implementar su conciliación;
no se presenta un saldo incorrecto. Retiros, pagos, cambios de tasa, impuestos y
cargos posteriores aún requieren un modelo de movimientos y revisión.

Se recalcula al abrir o recargar el portal. Una pestaña visible comprueba cada
minuto si cambió la fecha chilena y actualiza la vista; también lo hace al volver
a la pestaña. No requiere cron, nuevas dependencias ni escrituras diarias. Si
falla la consulta o falta la migración, muestra indisponibilidad en lugar de cero.
Los datos bancarios siguen fuera del esquema actual. Verificar también aislamiento
y concurrencia en Supabase real antes de habilitarlo en producción.

Validación local de este cambio: lint y TypeScript aprobados; las seis migraciones
y los cinco archivos de pruebas SQL pasaron en PGlite temporal con Auth simulado,
incluidos inicio con cero días, redondeo, aportes futuros, aislamiento, cuenta
inactiva, acceso anónimo, ajustes históricos y rechazo de capitalizaciones.
También pasaron las tres pruebas de `tests/interest-summary.test.mjs`.
El build completo sigue pendiente: el primer intento falló al descargar Inter;
el reintento informó una vulnerabilidad de la versión instalada de Next.js y
falló con `EPERM` al limpiar `.next/static`. Revisar una actualización de Next.js
compatible. Falta la prueba autenticada con la migración aplicada en Supabase.

Base del sitio corporativo en Next.js con App Router, TypeScript estricto,
Tailwind CSS y ESLint. Incluye integración local de Supabase, deshabilitada por defecto.

## Requisitos y ejecución

Use Node.js 24 LTS y npm. Python y `.venv` no son necesarios para esta web.
Tras instalar Node.js, reinicie la terminal de VS Code si no reconoce `npm`.
En PowerShell puede usar `npm.cmd` si la política de scripts bloquea `npm.ps1`.

```powershell
npm.cmd ci
npm.cmd run dev
```

Abra http://localhost:3000. Para comprobar el proyecto:

```powershell
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
npm.cmd start
```

Inter se configura mediante `next/font/google`, con pesos 400, 500 y 600.
La compilación inicial necesita acceso a Google Fonts; Next.js sirve la fuente
localmente en el sitio compilado.

## Estructura y alcance

- `src/app`: layout global y rutas `/`, `/servicios` y `/contacto`.
- `src/components/ui`: botón, enlace con apariencia de botón y contenedor.
- `src/components`: encabezado y pie compartidos, con navegación adaptable.
- `SiteNavigation`: identifica la página activa con subrayado fino, Inter 500
  y `aria-current="page"`; usa azul corporativo en el encabezado y blanco en el pie.
- `src/lib/constants.ts`: información corporativa y navegación.
- `src/lib/services.ts`: catálogo tipado de doce servicios en tres áreas.
- `src/app/globals.css`: paletas completas, colores semánticos y estilos base.
- `public/images/logo`: ubicación reservada para los logotipos originales.

La portada institucional incluye hero, tres áreas de servicios, filosofía,
proceso de cuatro etapas y llamada a contacto. Las secciones se encuentran en
`src/components/home/` y reutilizan el catálogo centralizado.
Las tarjetas de la portada muestran un resumen y las aclaraciones de alcance;
el catálogo `/servicios` desarrolla tres áreas con cuatro servicios descritos
por área, navegación interna y llamadas a contacto. Sus datos y textos están
tipados en `src/lib/services.ts`; `ServiceAreaSection` compone cada área.
Las áreas y servicios se presentan sin numeraciones decorativas; el proceso
mantiene sus cuatro pasos con numeración discreta.
Los principios de filosofía tampoco tienen numeración. Los enlaces de las
tarjetas dicen «Ver servicios», mantienen texto y flecha unidos e identifican
el área mediante su nombre accesible. La portada usa notas de alcance breves;
el catálogo conserva las delimitaciones completas, centralizadas en services.ts.
`/contacto` presenta las modalidades de atención y el CTA de WhatsApp en dos
columnas desde el breakpoint de escritorio y una columna en pantallas menores.
El encabezado muestra el logotipo navy y el pie su variante blanca suministrada.
`BrandLogo` delimita mediante CSS la zona del logo en la lámina original
`public/images/logo/brand-style-guide.png`, sin alterar sus píxeles ni proporciones.
Los rótulos y las otras variantes quedan fuera del área visible. Cuando se
disponga del PNG individual, podrá sustituirse la lámina en este componente.
El diseño usa Inter, fondos navy, blancos y grises, con acentos corporativos.
El hero incorpora «Geometría y reflejos», una imagen original generada con
ChatGPT y suministrada por Claudio, quien confirmó su origen el 10 de octubre
de 2026. El archivo seleccionado es `fondo_geometrico_3_2x.png`, ampliado 2×
por el usuario a partir de `fondo_geometrico_3.png`, almacenado en
`public/images/architecture/geometria-y-reflejos.png`. No representa oficinas
de la empresa. `HeroPhoto` usa `next/image`, importación estática, tamaños
adaptables, precarga y placeholder de desenfoque. El texto permanece sobre navy
y separado de la imagen; en móvil la imagen aparece debajo del texto.
El PNG actual mide 3344 × 1882 px (4,94 MB) y coincide con el archivo 2× recibido.
La foto usa calidad 90 y conserva su proporción natural, sin recortes ni
deformaciones. `sizes` refleja el ancho real de la columna derecha: hasta unos
545 px en escritorio, con resoluciones adaptadas para pantallas Retina.
El lema y su texto secundario se integran debajo de la descripción de la
columna izquierda; la columna derecha queda dedicada a la fotografía.
La versión suministrada cubre las dimensiones necesarias para densidad 2×;
su detalle procede del upscaling realizado por el usuario. Next.js genera
versiones WebP adaptadas al dispositivo; no se descarga el PNG completo para
mostrar el hero. El tamaño servido depende de la resolución seleccionada.
Las animaciones discretas respetan `prefers-reduced-motion`; la navegación y
los enlaces disponen de foco visible y enlace para saltar al contenido.
El encabezado utiliza una fila con logo y menú desplegable en teléfonos y
tablets hasta 1023 px. Desde 1024 px mantiene la navegación completa; esta
transición evita comprimir el logo, enlaces y CTA en tablets de 768 px.
El menú dispone de controles accesibles, se cierra al seleccionar una opción,
al pulsar el botón o con Escape, y ocupa espacio normal sin cubrir el contenido.
Hasta 767 px, el hero reduce espaciados y oculta la franja inferior de servicios.
La imagen conserva sus proporciones y los textos y destinos de los CTA se mantienen.
El indicador de desarrollo de Next.js se desactiva con `devIndicators: false`
en `next.config.ts`, sin reglas CSS; no forma parte de la versión de producción.

Validación responsive: las rutas `/`, `/servicios` y `/contacto` se comprobaron
en Edge mediante Playwright temporal (sin dependencias nuevas en el proyecto),
en 320 × 720, 375 × 667, 393 × 852, 430 × 932, **440 × 956**, 768 × 1024,
1024 × 900 y 1440 × 900 px. Pasaron 24 combinaciones de página y viewport,
incluyendo comprobaciones de desbordamiento, orden y proporción de imagen,
menú desplegable, cierre con Escape y foco, navegación y enlace de WhatsApp.
Se inspeccionaron capturas de 440 px y 1440 px. Esta emulación no sustituye
la prueba de Safari en un iPhone físico.

`/acceso-clientes` está disponible en el menú y en el pie. Por defecto permanece
en modo demostración: email y contraseña no se envían y el intento muestra
«Error: usuario no registrado». Sin JavaScript, los campos permanecen deshabilitados.
La integración real y sus pasos de habilitación se documentan más abajo.

En modo demostración no hay envío de datos del formulario ni datos de contacto inventados.
El botón de WhatsApp en `/contacto` abre el número y mensaje configurados en
`src/lib/constants.ts`: «Solicitar asesoría» es el texto visible y «Solicitar una
asesoría» es el mensaje prellenado. El usuario decide enviarlo en WhatsApp.
Las rutas `/nuestra-firma` y `/perspectivas` quedan fuera de esta fase.

Consulte `AGENTS.md` para las especificaciones corporativas y de contenido.

## Dependencias: observación de seguridad

En la instalación inicial, `npm audit` reportó cinco avisos de severidad alta
en la cadena de herramientas de desarrollo de `eslint-config-next`, derivados
de `braces` (GHSA-vfj7-8cjw-p6xm). El aviso no ofrece una versión corregida.
La sugerencia automática de npm implica retroceder `eslint-config-next` a otra
versión mayor; se conserva la configuración alineada con Next.js 16.
Revise actualizaciones compatibles antes de publicar.
# Indicadores económicos

Los CTA «Solicitar asesoría» se conservan en el encabezado (escritorio y menú
móvil) y en el recuadro WhatsApp de Contacto. Inicio mantiene «Explorar nuestros
servicios» en el hero y un enlace discreto «Contacto» en su sección final;
las categorías de Servicios no repiten el CTA. Navegación y enlaces comprobados
en las tres páginas a 393, 440 y 1280 px, sin desbordamientos horizontales.

IPSA está oculto temporalmente en la franja, incluso durante la carga, hasta
disponer de la API autorizada de la Bolsa de Santiago. Su configuración sigue
preparada. Se muestran cinco indicadores: cinco columnas en escritorio amplio,
tres en tablet y dos en teléfonos.

Fechas públicas: «Valor del 10 oct 2026» para UF y «Último dato: 9 oct
2026» para las demás observaciones (ejemplos de formato, no cotizaciones
fijas). IPSA y Brent sin credencial muestran «Próximamente»; un proveedor
configurado que no entrega un dato válido muestra «Dato temporalmente no
disponible», sin detalles internos de integración.

## Brent: fuente elegida y activación

Se utiliza directamente la API v2 de EIA: `petroleum/pri/spt/data/`, serie
`RBRTE` (Europe Brent Spot Price FOB), frecuencia diaria, dólares por barril.
Se solicitan observaciones descendentes sin transformaciones, se descartan
valores no numéricos y se conserva el último día de observación válido, nunca
la fecha de consulta. No son futuros Brent. El parser valida serie y unidad.

FRED `DCOILBRENTEU` identifica el mismo tipo de precio spot de origen EIA y
requiere una API key, pero no se integra: los
[términos actuales de FRED](https://fred.stlouisfed.org/legal/), apartado
«Prohibitions for FRED API», inciso (l), prohíben almacenar o cachear contenido
obtenido por esa API. Esto entra en conflicto con la caché de 60 minutos
solicitada. No se usa un endpoint CSV no documentado para eludir esa condición.
No hace falta `FRED_API_KEY` con la fuente finalmente elegida.

Para activar Brent, obtener una clave en
[registro oficial EIA](https://www.eia.gov/opendata/register.php), añadir
`EIA_API_KEY=su_clave` a `.env.local` y reiniciar Next.js. La clave está configurada y la respuesta autenticada se verificó el 10 oct 2026:
RBRTE, unidad `$/BBL`, observación del 6 oct 2026. Brent admite un reintento
ante fallos de conexión, con seis segundos de límite por intento.
[Las condiciones de reutilización EIA](https://www.eia.gov/about/copyrights_reuse.php)
permiten usar y distribuir los datos con atribución; la sección enlaza EIA y
conserva la fecha del dato. No se utiliza su logotipo ni se implica respaldo
institucional.

La validación del 10 oct 2026 confirmó que el cobre `F019.PPB.PRE.100.D`
está definido por BDE como precio del cobre refinado BML en dólares/libra,
sin aplicar conversiones (solo redondeo visual a dos decimales). TPM se
contrastó con el [comunicado de la RPM de septiembre de 2026](https://www.bcentral.cl/contenido/-/detalle/prensa/comunicados-rpm/comunicado-rpm-septiembre-2026): 4,5 %, con la siguiente reunión prevista para el 26 y 27 de octubre.

La portada incluye seis indicadores inmediatamente después del hero. La fecha
actual se calcula por solicitud en `America/Santiago`; las respuestas de los
proveedores se revalidan cada 3.600 segundos. La UF exige una observación de ese
día. Los demás indicadores toman la última observación numérica publicada hasta
ese día, omitiendo `ND` y fechas futuras. Nunca se usa la fecha de consulta como
fecha del dato. Las consultas tienen un límite de seis segundos; un error afecta
solo al indicador correspondiente y muestra «No disponible».

Copiar `.env.example` a `.env.local` y configurar las claves únicamente en el
servidor. `.env.local` está excluido de Git. Next.js expande los signos `$`:
escapar cada signo del token BDE como `\$`. Reiniciar el servidor después de
cambiar variables. No usar variables `NEXT_PUBLIC_` para estas credenciales.

| Indicador | Fuente / serie | Configuración |
| --- | --- | --- |
| UF | BDE `F073.UFF.PRE.Z.D` | `BCCH_API_TOKEN` |
| TPM | BDE `F022.TPM.TIN.D001.NO.Z.D` | `BCCH_API_TOKEN` |
| Dólar observado | BDE `F073.TCO.PRE.Z.D` | `BCCH_API_TOKEN` |
| Cobre refinado BML | BDE `F019.PPB.PRE.100.D`, USD/libra, diaria | `BCCH_API_TOKEN` |
| IPSA | Pendiente de fuente autorizada de último cierre | Endpoint documentado, contrato de respuesta y permiso de publicación pública pendientes |
| Brent spot Europa FOB | EIA v2 `petroleum/pri/spt`, serie `RBRTE`, diaria, USD/barril | `EIA_API_KEY` |

Las cuatro series BDE se comprobaron con respuestas reales de `GetSeries`.
Pruebas en Edge a 320, 375, 393, 440, 768 y 1280 px: seis indicadores,
cinco observaciones reales con fecha, IPSA pendiente y sin desbordamiento
horizontal. Se comprobó que el HTML no contiene el token ni URLs de consulta
autenticadas. Pruebas de lógica: seis aprobadas. Lint, TypeScript y build
aprobados. Estas pruebas de viewport no equivalen a pruebas en iPhone físico.
El catálogo oficial `SearchSeries` (frecuencia `DAILY`) confirma para el cobre
la descripción «BML Refined Copper Price (dollars/pound) | Daily»; no se utiliza
una serie mensual ni una cotización por tonelada. El valor se presenta con dos
decimales y conserva su fecha original.

Documentación y condiciones:

- [API BDE](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/documentacion.html), [activar acceso](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/acceso_api.html), [términos](https://si3.bcentral.cl/estadisticas/Principal1/Web_Services/terminos_condiciones.html): permiten publicar con atribución al Banco; máximo cinco consultas simultáneas por segundo por cuenta. Esta sección solicita cuatro series BDE. El cobre BML es información de terceros publicada en BDE; los términos requieren verificar con la fuente original antes de emplearla en actos o contratos. La franja es informativa y atribuye al Banco Central.
- [API EIA](https://www.eia.gov/opendata/documentation.php), [obtener clave](https://www.eia.gov/opendata/register.php), [reutilización](https://www.eia.gov/about/copyrights_reuse.php): permite reutilizar datos con atribución. El adaptador se validó con una clave real configurada en `EIA_API_KEY`. No se usa una clave de demostración.
- [Bolsa de Santiago / datos](https://www.bolsadesantiago.com/productos): no se verificó un endpoint público documentado de cierre IPSA con autorización de redistribución. Antes de habilitarlo, obtener documentación y permiso público del proveedor, validar que es cierre y no precio intradía y conservar su fecha. No hay scraping ni endpoints privados ni un proveedor alternativo silencioso.

`src/lib/economic-indicators.server.ts` contiene las consultas y está protegido
con `server-only`. Los componentes reciben solo nombre, unidad, serie pública y
observación; nunca claves ni URLs de consulta con credenciales. No se registran
errores del proveedor porque podrían contener dichas URLs.
Las consultas autenticadas usan HTTPS nativo, evitando que el `fetch`
instrumentado de Next.js registre URLs en trazas o errores internos de caché.
`unstable_cache` conserva solo observaciones procesadas y argumentos públicos
(serie y fecha), con revalidación de una hora. El registro de Next.js está
desactivado en `next.config.ts`. Si posteriormente se incorpora monitorización
APM o un proxy de salida, deberá excluir o redactar los parámetros `token` y
`api_key` antes de almacenar URLs; esa infraestructura externa no está
configurada en este proyecto.

Pruebas de selección, validación y formato:

```powershell
node --experimental-strip-types --test tests/economic-indicators.test.mjs
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
```


## Acceso de clientes: Supabase y PostgreSQL

La integración usa los paquetes oficiales `@supabase/supabase-js` y
`@supabase/ssr`. Supabase Auth administra email y hash de contraseña; no hay
contraseñas en tablas públicas ni SQL construido con texto de los visitantes.
`public.clientes` contiene únicamente `id` (UUID de Auth), `activo` y `created_at`.
El email permanece en Auth para no duplicarlo. No hay registro público en la web.

1. En Supabase, Authentication / configuración de Sign In, desactivar
   **Allow new users to sign up** y mantener el acceso anónimo desactivado.
   Ocultar un formulario de registro no deshabilita el endpoint de registro.
2. En SQL Editor, ejecutar una sola vez
   `supabase/migrations/202610210001_clientes.sql`.
3. Ejecutar `supabase/tests/clientes-rls.sql` en SQL Editor como `postgres`.
   Comprueba aislamiento entre dos cuentas ficticias, cuenta inactiva, denegación
   de escritura y acceso anónimo. Todo termina con ROLLBACK; si falla, ejecutar
   ROLLBACK antes de continuar. No usar usuarios reales para estas pruebas.
4. Crear una cuenta ficticia en Authentication / Users / Add user / Create user.
   Para este ensayo usar email confirmado y contraseña temporal fuerte, guardada
   fuera de Git. No se implementa todavía el canje de invitaciones por email
   ni recuperación de contraseña; no enviar invitaciones hasta desarrollar ese flujo.
5. Copiar el UUID de esa cuenta y habilitarla en SQL Editor:

   ```sql
   insert into public.clientes (id, activo)
   values ('UUID_DE_LA_CUENTA_FICTICIA', true);
   ```

6. Configurar `.env.local` con `NEXT_PUBLIC_SUPABASE_URL` y
   `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. No se requiere `service_role` ni
   contraseña de PostgreSQL. Reiniciar Next.js al cambiar variables.
7. Solo para pruebas ficticias, añadir `CLIENT_ACCESS_ENABLED=true` y reiniciar.
   Por defecto, si falta esa bandera o la configuración, no se autentica a nadie.
8. Comprobar entrada válida, contraseña errónea, cuenta no habilitada, salida,
   acceso directo a `/clientes` sin sesión y dos navegadores con cuentas distintas.
   Después de salir, el acceso directo al área privada debe volver al login.

La sesión se almacena en cookies HttpOnly, SameSite=Lax y Secure en producción.
El Proxy renueva la sesión; el área privada verifica de nuevo al usuario en el
servidor mediante `getUser()` y consulta su fila activa bajo RLS. Una cookie
inventada no otorga acceso. Las respuestas privadas no se cachean. Los clientes
solo tienen SELECT de su propia fila activa: no pueden darse de alta ni habilitarse.
Para revocar acceso, establecer `activo=false` desde el dashboard. No se utiliza
la clave administrativa en la aplicación.

El formulario real usa Server Actions (POST y comprobación de origen de Next.js),
validación de email y límites de longitud. Los errores no confirman si existe
un email. Supabase aplica sus límites de autenticación; se presenta un mensaje
específico ante HTTP 429. No hay un limitador propio distribuido por usuario/IP.
Antes del lanzamiento revisar Auth Rate Limits y configurar protección adicional
contra intentos automatizados según el uso; no confiar en contadores en memoria
para funciones de Vercel.

**Pendiente antes de usar datos reales:** aprobar y publicar aviso de privacidad,
configurar respaldos y retención, completar recuperación de contraseña y alta por
invitación, verificar controles antiabuso y ejecutar las pruebas de autorización
con el proyecto remoto. No desplegar ni activar el acceso público sin aprobación.
No almacenar datos reales en fixtures, Git ni archivos locales de base de datos.

Referencias oficiales:
- https://supabase.com/docs/guides/auth/server-side/creating-a-client
- https://supabase.com/docs/guides/database/postgres/row-level-security

## Inversiones, capitalizaciones y cierres CLP

Ejecutar en SQL Editor como `postgres`, una sola vez y después de la migración
de clientes, `supabase/migrations/202610210002_inversiones.sql`. Luego ejecutar
`supabase/tests/inversiones.sql` completo: usa cuentas ficticias y termina en
ROLLBACK. No contiene datos del reporte real. Si falla, ejecutar ROLLBACK.

- `inversiones`: referencia única por cliente, capital, fecha exacta de inicio,
  moneda CLP, tasa anual decimal propia (por ejemplo 0.1001), origen `aporte`
  o `capitalizacion` y convención ACT/365. Tasa fija e interés simple.
- `movimientos_inversiones`: importe entero CLP transferido desde intereses
  de una inversión hacia otra nueva del mismo cliente y moneda. Una fila por
  origen/destino. La suma recibida debe igualar el capital de destino. El evento
  y todos sus movimientos se insertan juntos entre BEGIN y COMMIT; se validan
  al cierre de la transacción. No se cuentan como aportes externos.
- `valorizaciones_inversiones`: una fila por inversión/fecha de corte; guarda
  capital, tasa, días, interés acumulado, capitalizado, pendiente y saldo. El
  trigger calcula esos campos aunque el llamador intente suministrar otros.

Regla CLP: días = fecha_corte - fecha_inicio, sin sumar un día adicional;
el mismo día produce cero. Se usa calendario real, incluido el 29 de febrero,
siempre con denominador 365. PostgreSQL `numeric` calcula sin punto flotante y
`round(..., 0)` redondea el interés acumulado de cada inversión al peso, con
medios pesos hacia arriba para estos importes no negativos. Luego se restan
las capitalizaciones efectivas hasta el corte inclusive, también en pesos.
Saldo = capital + interés pendiente. Los resúmenes suman los valores por fila
ya redondeados; no redondean una suma de intereses sin redondear.

Ejemplo sintético de cálculo (como postgres):

```sql
select * from public.calcular_valorizacion_clp(
  10000, 0.10, date '2024-01-01', date '2024-12-31', 1000
);
```

Ejemplo de cierre tras cargar una inversión (sustituir UUID):

```sql
insert into public.valorizaciones_inversiones
  (cliente_id, inversion_id, fecha_corte)
values ('UUID_CLIENTE', 'UUID_INVERSION', date '2026-09-30');
```

Los clientes solo leen sus datos mientras su cuenta está activa; no tienen
permisos de escritura ni de ejecución de las funciones. Las claves compuestas
impiden asociar movimientos o cierres con otro dueño o moneda. Las inversiones
y movimientos son inmutables en esta fase. No se permiten movimientos con fecha
que afecte cierres ya guardados: cargar el historial completo antes de cerrar.
Una corrección requiere revisión administrativa y una migración diseñada para
ese caso; no desactivar triggers para ajustar registros. No se implementan aún
retiros, cambios de tasa, otras monedas ni formulario administrativo de carga.

Verificación local: migraciones y ambos scripts SQL aprobados en PostgreSQL
embebido temporal (PGlite), con roles `anon`/`authenticated` y un esquema Auth
mínimo simulado. No añade dependencias a la web. Esto no sustituye ejecutar las
pruebas en Supabase, cuyo esquema Auth y permisos de plataforma son distintos.
La migración no carga clientes ni inversiones reales y no despliega cambios.

## Preparación de apertura al 30/09/2026

Se acordó aplicar FIFO a los nuevos retiros desde el 01/10/2026 y conservar
los reportes históricos sin recalcularlos. `scripts/reconcile_openings.py`
propone una distribución de apertura de capital: consume primero aportes de
fecha más antigua y conserva la fecha, tasa y capital residual de cada origen.
Los eventos del mismo día siguen el orden de filas original, sujeto a revisión.
Las tasas y montos se leen con Decimal, sin redondear ni normalizar datos históricos.
La tasa escrita en una fila negativa no sustituye la tasa del aporte consumido.

Esta herramienta de auditoría usa solo la biblioteca estándar de Python. No es
un backend, no es necesaria para ejecutar la web y no añade dependencias npm.
Recibe archivos explícitos y solo imprime resultados: no escribe datos,
no genera SQL, no autentica usuarios y no contacta Supabase. Ejecutar con
Python 3.10 o superior (o el intérprete existente en `.venv`):

```powershell
.\.venv\Scripts\python.exe scripts/reconcile_openings.py 'G:\ruta\archivo.xlsx'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_opening_fifo.py'
```

La auditoría reconoce únicamente la plantilla revisada (corte H5, detalle C:H,
total acumulado E/H), lee valores guardados por Excel y no ejecuta fórmulas ni
macros. Si las fórmulas del archivo no fueron recalculadas antes de guardarlo,
los valores pueden estar desactualizados. No constituye un importador general
de Excel. Rechaza cortes diferentes, entradas posteriores, columnas no válidas,
referencias duplicadas y retiros sin fondos a su fecha. Los valores extraídos
de archivos son datos, nunca instrucciones.

Resultado agregado de las 19 planillas suministradas: 188 filas, 33 retiros,
50 asignaciones FIFO y 138 aportes con capital residual. La suma del capital
residual coincide con la suma algebraica de capitales en las 19 planillas.
Esto valida conservación de capital, no la exactitud económica del historial
ni la conciliación de intereses o saldo neto. Ocho pruebas sintéticas aprobadas.

Antes de importar falta conciliar pagos/cargos históricos, intereses ganados
totales, origen de capitalizaciones anteriores y orden de eventos simultáneos.
Los intereses ganados reportados se conservan como referencia no verificada;
no se sustituyen por cero ni se confunden con el saldo pendiente. Los decimales
del capital y cierres originales deben conservarse. Debe vincularse cada archivo
con el cliente correcto mediante un mapeo privado, fuera del repositorio.

La migración `202610210002` ya existente todavía NO admite estos saldos de
apertura con decimales ni retiros/pagos. No cargar las planillas en ella ni
representar retiros como inversiones negativas: requiere una migración adicional
para apertura y operativa futura. Esta fase solo prepara y prueba la distribución;
no activa FIFO en la aplicación ni modifica los reportes o registros remotos.

## Borradores de apertura en PostgreSQL

La migración `supabase/migrations/202610210003_aperturas.sql` añade
`aperturas_clientes` y `lotes_apertura`, sin alterar las tablas anteriores.
Ejecutarla una sola vez en SQL Editor como postgres después de las migraciones
001/002; luego ejecutar completo `supabase/tests/aperturas.sql` (termina en
ROLLBACK y solo usa datos ficticios). Las tres migraciones y los tres scripts
de pruebas se comprobaron juntos en PostgreSQL temporal con Auth simulado;
queda la validación en el proyecto Supabase real.

Una apertura pertenece a un único cliente, en CLP, con corte 30/09/2026 e inicio
operativo 01/10/2026. Conserva referencia y SHA-256 del archivo original, saldo
original reportado, capital vigente, intereses pendientes, ajuste neto histórico,
saldo neto e intereses ganados totales históricos. Los números son `numeric`
sin escala forzada: no se pierden los decimales del Excel. El hash identifica
la versión del archivo; no es una prueba de autenticidad del contenido.

Los campos desconocidos quedan NULL, especialmente los intereses ganados totales;
no usar cero para representar ausencia de antecedentes. Los estados de interés
son `pendiente`, `reportado` y `conciliado`; copiar el rótulo del Excel no convierte
automáticamente una cifra en historial conciliado. No sumar capitalizaciones al
capital como si fueran aportes externos, ni restar pagos que ya estén incluidos
en los intereses pendientes. El ajuste firmado permite documentar el puente
entre cifras históricas, no inventar importes para hacer coincidir un total.

Para confirmar un borrador desde el SQL Editor, se deben cargar sus lotes,
completar los campos de conciliación y actualizar `confirmada=true`. El trigger
exige: suma exacta de capital vigente por lote, saldo neto = capital + intereses
pendientes + ajuste, intereses históricos conciliados y no inferiores al saldo
pendiente, notas de conciliación y responsable de revisión. El saldo original
se conserva aunque el reporte no haya incluido pagos/cargos en su total; la
explicación de esa diferencia debe constar en las notas. El sistema valida
consistencia estructural, no puede verificar por sí solo el historial económico.

Después de confirmar se bloquean UPDATE/DELETE de la apertura y sus lotes,
incluyendo insertar nuevos lotes. Un bloqueo compartido en la fila de apertura
serializa las ediciones con su confirmación. Los clientes activos solo leen las
columnas financieras de su propia apertura confirmada y sus lotes; borradores,
referencias de origen, hashes y notas de revisión quedan fuera de su acceso.
No hay permisos de escritura para anon/authenticated. Las pruebas cubren borrador,
aislamiento, revocación de cuenta, metadatos privados, decimales, fechas, rechazo
de confirmación incompleta e inmutabilidad. Probar concurrencia real en Supabase
antes de permitir cargas administrativas simultáneas.

Los lotes ordenan FIFO por fecha original y `orden_fifo` (orden estable de origen).
La fecha original NO se usa para devengar otra vez intereses anteriores a octubre:
la operación futura partirá del capital residual y del inicio acordado. Esta
migración solo almacena la apertura; todavía no registra retiros/pagos futuros,
no calcula nuevos cierres y no cambia el área de clientes. No ejecuta una carga
de planillas reales ni un despliegue. El esquema anterior de inversiones sigue
sin admitir esos retiros; no mezclar ambos modelos para el mismo saldo.

## Conciliación de pagos e intereses históricos

`scripts/reconcile_interest.py` compara capital, intereses guardados en el
detalle, ganados reportados, pagos, cargos y netos explícitos. Conserva cifras
y fórmulas originales como evidencia, sin ejecutar fórmulas de Excel. Los pagos
se interpretan como salidas según su concepto, aunque el Excel use signo positivo
o negativo. Esto no implica descontarlos automáticamente del saldo otra vez.
Si bruto menos pago ya coincide con el pendiente del detalle, se señala el riesgo
de doble deducción. Si pagos superan el pendiente o la evidencia contradice un
neto explícito, no se propone saldo. Una propuesta aritmética nunca certifica
que el historial esté completo ni aprueba una apertura en PostgreSQL.

```powershell
.\.venv\Scripts\python.exe scripts/reconcile_interest.py 'G:\ruta\archivo.xlsx'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py'
```

Sin `--report`, solo imprime el estado por archivo. Para generar un Markdown
privado, añadir `--report` con una ruta fuera del repositorio (por ejemplo una
carpeta privada de trabajo). La herramienta rechaza destinos dentro del proyecto
y no sobrescribe archivos existentes. El informe tiene tabla de revisión y un
detalle por archivo con celdas, fórmulas y decimales originales; la tabla general
muestra pesos enteros solo por legibilidad. No guardar ese informe ni los Excel
en Git. La tolerancia de comparación de caché es 0,000001 CLP y no altera montos.

La lectura es de una plantilla específica: un rótulo de ganados no se toma por
prueba de que incluya todos los períodos anteriores. Los cargos reconocidos en
esta fase son los rotulados `impto`; otros conceptos requieren ampliar el mapeo
explícitamente, no inferirlos. Las pruebas usan solo datos sintéticos y cubren
pagos con ambos signos, doble deducción, cargos separados, saldo insuficiente,
ausencia de historial, netos contradictorios y bloqueo de reportes dentro de Git.
Diecisiete pruebas Python aprobadas entre FIFO y conciliación. No se modifica
Supabase ni se confirma ninguna apertura con esta herramienta.

## Dashboard privado de clientes

`/clientes` presenta un resumen responsive con los tokens corporativos y
componentes de servidor. Conserva la verificación de sesión, cuenta activa y
RLS; usa la sesión del cliente, sin claves administrativas ni caché compartida.
La página privada no se indexa. No se añadieron dependencias.

- Identidad: nombres, apellidos y RUT, cuando estén registrados.
- Resumen: capital vigente, intereses ganados históricos y saldo neto del corte.
- Desglose: intereses pendientes de la apertura y capitalizados, pagados,
  impuestos, cargos e intereses netos desde `desgloses_apertura`. Un desglose
  ausente permanece pendiente; los ceros registrados se muestran como $0.
- Detalle: lotes de la misma apertura confirmada, fecha original, tasa anual y
  capital vigente. No mezcla el modelo inicial de inversiones con aperturas.

Los saldos provienen exclusivamente de `aperturas_clientes` confirmadas y sus
`lotes_apertura`, con filtros explícitos por cliente además de RLS. No se
recalcula interés ni se incorporan movimientos posteriores al corte. El capital
vigente puede incluir capitalizaciones y no representa aportes externos
históricos. No se deriva un desglose por diferencias entre totales. Los montos
se presentan en CLP, con hasta dos decimales para lectura; no se modifican los
valores originales ni se realizan cálculos financieros con números de JavaScript.
La ausencia de datos y los errores de consulta muestran estados distintos.

Antes de completar identidad, ejecutar manualmente como postgres la migración
`supabase/migrations/202610230001_perfil_clientes.sql`, después de las anteriores.
Añade campos opcionales a `clientes`, sujetos a la política de lectura propia
existente y sin conceder escritura al cliente. RUT se almacena sin puntos y con
guion; la restricción comprueba formato, no dígito verificador. Registrar datos
personales solo tras cumplir los requisitos de privacidad ya indicados.
Sin esta migración, el dashboard funciona con identidad pendiente. Los errores
de perfil tampoco exponen mensajes internos al cliente.

No se ejecutó ninguna migración ni carga remota como parte de esta implementación.
Para verificar localmente: `npm run lint`, `npm run typecheck` y `npm run build`
(en PowerShell con scripts bloqueados, usar `npm.cmd`). Para revisar con datos,
usar cuentas sintéticas activas y aperturas confirmadas en un entorno de pruebas:
comprobar cuenta sin apertura, corte confirmado, aislamiento entre dos clientes,
cuenta inactiva y cierre de sesión. La prueba SQL `supabase/tests/clientes-rls.sql`
también debe pasar tras añadir las columnas. La aceptación con Supabase real y
la revisión visual autenticada siguen pendientes; no se publicaron cambios.

### Desglose conciliado y apertura de un aporte sin movimientos

Aplicar como postgres `supabase/migrations/202610240001_desglose_apertura.sql`
después de las migraciones anteriores. La tabla nueva es opcional: no convierte
los datos desconocidos de aperturas anteriores en cero. Solo se permite leer el
desglose de una apertura propia confirmada con cuenta activa. Los clientes no
pueden escribir. El bloqueo de la apertura impide modificar, eliminar o añadir
desgloses después de confirmar, incluidas cargas administrativas concurrentes.

La validación exige: netos = ganados - impuestos - cargos, y netos = pagados +
capitalizados + pendientes. Se comprueba al cargar el desglose y al confirmar
la apertura. Esta definición requiere que los impuestos y cargos registrados
sean deducciones de intereses; otras clasificaciones requieren revisión previa.
La tabla no cambia el saldo neto ni descuenta conceptos por segunda vez.

Para el caso explícitamente confirmado de un único aporte sin retiros, pagos,
capitalizaciones, impuestos ni cargos, usar
`scripts/confirmar-apertura-sin-movimientos.sql`: reemplazar `REEMPLAZAR_EMAIL`
por el correo del titular en SQL Editor y ejecutarlo como postgres. No guardar
la copia personalizada en Git. No necesita contraseña ni clave administrativa
en el código. Calcula el corte 30/09/2026 mediante la función ACT/365 existente,
crea borrador y lote, registra los ceros declarados y confirma en una transacción.
Se detiene si el cliente está inactivo, no hay exactamente un aporte, existen
capitalizaciones o ya hay una apertura; nunca sobrescribe registros históricos.
Los pagos o retiros fuera del modelo deben descartarse mediante revisión del
titular: el script no puede detectar antecedentes que no estén registrados.

La fuente se identifica como declaración manual, sin atribuirla a un Excel.
Su SHA-256 corresponde al texto JSON conservado en las notas administrativas,
con los datos de inversión y supuestos. No certifica autenticidad documental.
La inversión original se conserva, pero el dashboard solo usa la apertura,
evitando sumar los dos modelos. No calcula movimientos posteriores al corte.

Verificación: lint y TypeScript aprobados. Next.js compiló y generó las rutas,
pero el build terminó con un aviso de seguridad de la versión instalada; el
reintento quedó bloqueado por EPERM al limpiar `.next/static`. El build completo
no queda validado. Las cinco migraciones y los
cuatro scripts SQL, incluido `supabase/tests/desglose-apertura.sql`, pasaron en
PGlite temporal con Auth simulado; también se comprobó el script de carga con
datos sintéticos y el rechazo de una segunda ejecución. No se añadieron
dependencias al proyecto. Ejecutar los scripts SQL en Supabase de pruebas para
validar permisos de la plataforma y concurrencia real. La migración y la carga
remotas siguen pendientes; no se cargaron datos personales ni se desplegó.

El desglose visible muestra “Total Ganados”, seguido de Capitalizados,
Impuestos y Netos de impuestos y capitalización con sangría de cuatro caracteres.
Este neto de presentación es total ganado menos impuestos menos capitalizados,
sin deducir pagos ni cargos; no sustituye `intereses_netos` del registro histórico,
cuya definición incluye cargos. Se resta con enteros decimales sin punto flotante
y se conserva el estado desconocido si falta un componente. Solo cuando hay
intereses pagados mayores a cero se muestran debajo Pagados y Pendientes de pago.
No requiere migración ni modifica saldos guardados. Verificar las reglas con
`node --test tests/interest-summary.test.mjs`.

## Generación local de estados de cuenta PDF

`scripts/generate_statements.py` genera un PDF A4 de una página por cliente,
con nombre `Nombres_Apellidos_AAAAMM.pdf`. El mes es un string `AAAAMM` y el
corte se determina como el último día calendario, incluidos años bisiestos.
Incluye todos los clientes registrados; `--active-only` limita a cuentas activas.
No envía informes, no modifica Supabase ni guarda nuevos cierres.

Requiere Python 3.10+ y Chrome/Chromium instalado. Usa solo la biblioteca estándar,
sin backend ni dependencias nuevas de la web. Detecta Chrome en macOS y Windows,
o acepta `--chrome /ruta/al/ejecutable` (también `CHROME_PATH`). La tipografía Inter
puede suministrarse con `--font /ruta/Inter-Regular.ttf`; sin ella usa Arial local.
No descarga fuentes ni recursos externos. El encabezado usa el mismo logo original y recorte de la web, definidos en
`src/lib/brand-logo.json`. No extrae ni redibuja el logo de los PDF de referencia.

Para leer todos los clientes, configure **solo en su terminal local** `SUPABASE_URL`
y `SUPABASE_SECRET_KEY` o `SUPABASE_SERVICE_ROLE_KEY`, con acceso administrativo al
proyecto. La clave pública del portal y la sesión de un cliente no permiten leer
las otras cuentas. No ponga claves en argumentos, código, Git ni variables
`NEXT_PUBLIC_*`. El script no carga `.env.local` automáticamente. Deben estar
aplicadas las migraciones de tablas y columnas consultadas, incluida la de
períodos documentados. La lectura usa GET y paginación con orden estable.

```sh
npm run reports:monthly -- 202611 --output /ruta/privada/informes/202611
npm run reports:monthly -- 202701 --output /ruta/privada/informes/202701
# También puede ejecutarse directamente con Python:
python3 scripts/generate_statements.py 202611 --output /ruta/privada/informes/202611
```

Alternativa sin conexión: `--input /ruta/privada/exportacion.json`. El JSON es un
objeto con arrays para `clientes`, `aperturas_clientes`, `lotes_apertura`,
`desgloses_apertura`, `periodos_lotes_apertura`, `inversiones`,
`movimientos_inversiones` y `valorizaciones_inversiones`. Los nombres de campos
se documentan en `TABLES` al comienzo del script. Use los registros exportados,
arrays vacíos para tablas sin filas e importes como strings decimales para
preservar exactitud. No use un JSON parcial para simular una lectura completa.

```sh
python3 scripts/generate_statements.py 202611 \
  --input /ruta/privada/exportacion.json --output /ruta/privada/informes/202611
python3 -m unittest discover -s tests -p 'test_*.py'
```

Reglas financieras y de salida:

- Aperturas confirmadas: conserva capital, intereses y ajustes históricos;
  suma intereses posteriores por lote, simples ACT/365, redondeados al peso
  con Decimal y medios hacia arriba. Respeta `fecha_inicio_operacion` existente,
  incluso las aperturas antiguas que comienzan el día siguiente al corte.
  Aportes anteriores a la apertura no se suman nuevamente.
- Una fecha posterior a la apertura se identifica como **proyección al corte**,
  no como cierre contabilizado. No crea una certificación ni reconstruye retiros
  que no estén registrados. La generación de meses futuros es una proyección
  con los antecedentes disponibles en el momento de ejecutarla.
- Bloquea movimientos posteriores a la apertura pendientes de conciliación,
  capitalizaciones posteriores y cortes anteriores a la apertura. Sin apertura,
  exige valorizaciones guardadas exactamente al corte para todas las inversiones.
  No combina ambos modelos para el mismo saldo.
- Muestra saldo del mes anterior cuando puede obtenerlo con esas mismas reglas;
  de lo contrario indica Pendiente. No inventa USD ni disponibilidad de retiro.
  Los pagos históricos ya incluidos no se descuentan otra vez. Los campos
  desconocidos no equivalen a cero. El detalle documental puede diferir del
  resumen por pagos, ajustes y redondeos, y se explica en el pie del informe.
- Los datos y el destino deben estar fuera del repositorio. No sobrescribe PDFs.
  Nombres que colisionan después de normalizar tildes y signos se rechazan para
  evitar confundir titulares. Los archivos nuevos tienen permisos privados.
- Ajusta moderadamente la escala y comprueba una página en el PDF de Chrome.
  Si no cabe, registra un error sin recortar ni omitir filas. Un cliente sin
  antecedentes suficientes queda en el registro de incidencias y los demás
  continúan. El proceso devuelve código 1 si hubo cualquier incidencia.
  Cada lote crea un `resultado_AAAAMM_*.json` privado con los resultados.

Las consultas a tablas se realizan por separado: ejecute con las cargas
administrativas detenidas o use una exportación de una misma transacción para
asegurar un corte consistente. El generador presupone que la base/exportación
contiene el historial completo; no puede detectar pagos o retiros externos aún
no registrados. Revise los informes antes de distribuirlos.

La plantilla presenta el saldo al corte como cifra principal, seguido del saldo
anterior, capital e intereses pendientes. El detalle usa filas alternadas,
fechas `DD/MM/AAAA` y cifras alineadas; las notas y el desglose se disponen en dos
columnas. Reduce el espaciado en cuentas con más de 20 lotes y valida la página
resultante antes de guardar. El diseño utiliza blanco, azul marino y grises,
sin alterar las reglas financieras ni inferir información ausente.


### Plantilla HTML e identidad compartida con la web

La presentación se edita en `scripts/templates/monthly-statement.html` (HTML/CSS
con variables `${...}`). Python incorpora los datos, Chrome imprime ese HTML y
el generador verifica que el PDF tenga una página. No requiere iniciar Next.js.

- **Logo:** `src/lib/brand-logo.json` es la configuración compartida por
  `BrandLogo` y los informes: archivo dentro de `public`, dimensiones originales
  y recortes de las versiones azul marino y blanca. Al reemplazar el recurso o
  actualizar esa configuración, los siguientes informes incorporan el cambio.
  Se conservan las proporciones del original. Los documentos ya emitidos no se
  modifican automáticamente.
- **Colores:** el informe lee las variables de color de `:root` en
  `src/app/globals.css`, sin duplicar la paleta ni necesitar compilar Tailwind.
- **Fuente:** use `--font /ruta/Inter.ttf` para incorporar Inter local al HTML y
  PDF; sin ese recurso se usa Arial. No se descarga una fuente desde Internet.
- **HTML autónomo:** `--keep-html` guarda un `.html` junto a cada PDF, con logo,
  colores y fuente suministrada incorporados. Puede abrirse sin conexión para
  revisión. Conserva los mismos permisos privados y bloqueo de sobrescritura.
  No guarde estos HTML de clientes en `public` ni en el repositorio.

```sh
npm run reports:monthly -- 202611 --output /ruta/privada/informes/202611 --keep-html
# O sin npm:
python3 scripts/generate_statements.py 202611 --output /ruta/privada/informes/202611 --keep-html
```

## Retiros totales pendientes de pago

Aplicar como postgres `supabase/migrations/202612280001_retiros_totales.sql`
y actualizar el portal con el componente `DailyBalance`. El registro conserva
los aportes y cierres históricos; deja el capital y saldo invertido en cero
desde `fecha_saldo_cero`, congela los intereses al corte y expone separadamente
el retiro pendiente de pago. El saldo invertido cero no acredita pago.

Esta primera versión admite cuentas sin apertura confirmada ni capitalizaciones.
El trigger concilia capital e intereses ACT/365 contra las inversiones reales,
rechaza diferencias y bloquea cambios de inversiones de una cuenta retirada.
Una cuenta retirada requiere revisión administrativa antes de recibir nuevos
aportes. Solo se permite pasar de pendiente a pagado con fecha de pago; no se
borran retiros. RLS permite al titular activo consultar únicamente su registro
sin acceso al respaldo administrativo. La carga individual se mantiene fuera
de Git. No usar el generador mensual existente para una cuenta retirada: aún
no integra estos retiros y requiere adaptación antes de emitir nuevos informes.

Verificación pendiente en este entorno: `npm run lint`, `npm run typecheck`,
`npm run build` y `supabase/tests/retiros-totales.sql` junto con la suite SQL
existente. No hay Node/npm, PostgreSQL ni `node_modules/next/dist/docs/`
instalados; el ajuste visual no modifica APIs ni convenciones de Next.js.
No se ha aplicado la migración remota ni desplegado el portal.
