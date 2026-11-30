# MD Marketing & Diseño

Aplicación interna para gestionar clientes, catálogo, cotizaciones, producción, inventario y movimientos financieros en USD. Usa React y TypeScript, una API REST con Django, PostgreSQL y Redis. El tablero recibe avisos por WebSocket y se actualiza periódicamente. Celery limpia los tokens caducados.

## Inicio local

Necesitas Docker con Compose v2. Abre una terminal en la carpeta del proyecto.

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec web python manage.py createsuperuser
```

El portal tiene un único formulario de inicio de sesión. Ingresa con tu usuario y contraseña: la aplicación muestra las áreas correspondientes a tus permisos. Un superusuario puede abrir **Administración** desde la cabecera y regresar al portal de trabajo desde Django Admin. Los enlaces locales antiguos del backend redirigen al portal. [Abrir el portal](http://localhost:5173/) El arranque aplica las migraciones y crea los grupos estándar. Para cambiar los puertos locales, ajusta `MD_FRONTEND_PORT`, `MD_API_PORT` y `DJANGO_CSRF_TRUSTED_ORIGINS` en `.env`.

| Grupo | Permisos iniciales |
| --- | --- |
| Gerencia | Supervisa los módulos de trabajo con los permisos operativos de las cuatro áreas |
| Comercial | Gestiona clientes, catálogo, cotizaciones, líneas y estados de órdenes |
| Producción | Consulta órdenes, cambia sus estados y registra consumos |
| Inventario | Gestiona insumos, registra ajustes y consumos y consulta órdenes |
| Finanzas | Registra y anula transacciones, gestiona categorías y consulta reportes |

Puedes combinar grupos. Los cambios en sus permisos se conservan al reiniciar. Ejecuta `python manage.py setup_roles --sync` si quieres restablecer los permisos estándar.

### Cuentas ficticias para probar el sistema

Ejecuta el siguiente comando desde la carpeta del proyecto.

```bash
docker compose -p md_limpio exec -T web python manage.py cuentas_demo
```

Las claves iniciales aparecen en tu terminal. Cada usuario recibe una clave aleatoria individual. Al volver a ejecutar el comando, verás el estado de las cuentas existentes. El comando conserva sus claves. Para reactivarlas o generar claves nuevas usa `cuentas_demo --renovar-claves`. Para retirarlas usa `cuentas_demo --desactivar`. El arranque con el Compose de producción desactiva las cuentas identificadas como ficticias, incluso al restaurar una copia de pruebas antes de arrancar el servicio. Una base nueva de producción solo recibe los grupos.

| Acceso de trabajo | Primera pantalla | Prueba |
| --- | --- | --- |
| `demo.comercial` | Órdenes | Crea una cotización con un producto, descarga su proforma y confirma el pedido. |
| `demo.finanzas` | Finanzas | Registra el anticipo y vincúlalo con la orden. En Facturas XML puedes revisar el registro mensual. |
| `demo.inventario` | Inventario | Registra la entrada del insumo y consulta sus existencias. |
| `demo.produccion` | Producción | Tras confirmar el pago, avanza el pedido a diseño y producción, registra el consumo y completa la entrega. |
| `demo.gerencia` | Panel de control | Consulta los indicadores, abre la orden y revisa su historial. |

Para practicar la administración de usuarios, inicia sesión con tu cuenta administrativa de Django y abre **Administración** desde la cabecera. Django exige que la cuenta esté activa y tenga los indicadores de personal y superusuario. El ZIP de la muestra sigue disponible para el superusuario desde su portal de trabajo. Las cuentas de trabajo operan con permisos de grupo.

La orden empieza a diseñarse tras la confirmación manual del pago. Comercial y Producción comparten el permiso de transición, y las acciones disponibles dependen del estado actual de la orden. Antes de abrir a personal real, acuerda quién puede confirmar pagos y entregas. La exportación analítica disponible contiene la muestra SIM2. Facturas XML permite exportar el registro de facturas importadas del mes.

### Proformas para clientes

En el detalle de una orden cotizada, Comercial puede guardar una proforma con las líneas de la orden, IVA por tarifa y condiciones de pago, entrega e instalación. **Descargar PDF** permite compartir cada versión guardada. Al editar la cotización y guardar otra vez, las versiones anteriores conservan sus importes y condiciones. La vigencia inicial sugerida es de 15 días y se puede editar.

Las versiones nuevas usan la plantilla A4 de MD basada en su proforma de Ibarra. Las versiones previas conservan su diseño. El RUC, la dirección, el correo y los teléfonos proceden del membrete de referencia. Para cambiarlos usa `MD_PROFORMA_RUC`, `MD_PROFORMA_DIRECCION`, `MD_PROFORMA_CIUDAD`, `MD_PROFORMA_TELEFONO`, `MD_PROFORMA_CELULARES` (separados con /) y `MD_PROFORMA_CORREO` en el archivo de entorno correspondiente y recrea el servicio web.

### Muestra de dos años y exportación

En la instalación local de demostración, ejecuta `docker compose -p md_limpio exec -T web python manage.py cargar_demo_ampliada`. El comando agrega una cohorte de 720 órdenes y 120 clientes ficticios en una sola transacción. Admite la demo anterior. Repetirlo conserva los registros. Puedes fijar la fecha de referencia con `--corte AAAA-MM-DD` en la primera carga. Los datos generados se identifican con el prefijo SIM2. Usa una instalación de pruebas para mantenerlos separados de las operaciones reales.

Con una cuenta de superusuario, abre **Panel de control → Descargar datos (ZIP)**. El archivo incluye doce CSV y una guía de columnas para analizar aceptación, tiempos de entrega o segmentos de clientes. Los casos sin resultado conocido tienen etiquetas vacías.

### Revisión de facturas ecuatorianas

En **Finanzas → Facturas XML**, importa el XML de una factura con su sobre de autorización. La aplicación compara el RUC del negocio, la fecha, la serie, el ambiente y la clave, conserva el XML original y agrupa el IVA de compras y ventas por mes. El CSV exporta el detalle de impuestos de cada factura. Al abrirlo en una hoja de cálculo, importa clave, RUC y serie como texto para conservar dígitos y ceros iniciales.

Los archivos de pruebas tienen su propio filtro. Para declarar, Contabilidad debe contrastar en el SRI las autorizaciones y anulaciones, conciliar notas de crédito, retenciones y crédito tributario aplicable. La aplicación registra facturas procedentes de un emisor externo. La firma electrónica, la transmisión al SRI y la presentación de declaraciones requieren el proceso de facturación de la empresa. [Facturación electrónica del SRI](https://www.sri.gob.ec/facturacion-electronica)

### Recorrido para la entrega del curso

1. Crea un cliente ficticio y un producto o servicio en el catálogo.
2. En **Órdenes**, crea una cotización, añade una línea y revisa el total antes de confirmar el pedido.
3. Abre **Producción** en otra pestaña. Avanza la orden hasta **En producción** y comprueba el cambio de columna y el historial. La recepción del pago se confirma manualmente.
4. En **Inventario**, crea un insumo con stock inicial y registra un consumo para la orden. Ajusta el saldo con un motivo y consulta el historial.
5. En **Finanzas**, crea una categoría y registra un ingreso. Comprueba el total en el panel y exporta el resumen del período como CSV. Abre el gráfico mensual y selecciona un mes para ver sus importes. Anula el ingreso de prueba para ver el contra-asiento. Cada asiento afecta el período de su fecha.
6. Prueba una cuenta del grupo Comercial y comprueba que sus permisos restringen el acceso a Finanzas.

El PDF del curso se usó como referencia para HTTP, APIs REST, bases de datos, pruebas y Docker.

## Pruebas

```bash
docker compose exec web pytest -q
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec frontend npm run lint
docker compose exec frontend npm run build
```

Las pruebas de API usan SQLite en memoria por defecto. Para incluir la comprobación concurrente, usa `MD_TEST_POSTGRES=1` y variables `POSTGRES_*` de una instancia independiente de pruebas. Django creará la base temporal `test_<POSTGRES_DB>` con una cuenta autorizada para crear bases de datos.

El navegador usa una cookie de sesión HttpOnly y protección CSRF. Los endpoints JWT siguen disponibles para clientes de API. Django comprueba los permisos en ambos casos.

## Preparación para producción

El archivo `compose.production.yml` sirve el frontend compilado con Caddy y enruta la API, el panel de administración y WebSockets al backend. Solo Caddy publica puertos. PostgreSQL, Redis, el trabajador y el planificador permanecen en la red privada de Compose.

1. Haz la primera instalación en un servidor de pruebas. Copia `.env.production.example` a `.env.production` y configura el dominio y los orígenes reales. Conserva `localhost` en `DJANGO_ALLOWED_HOSTS` para el chequeo interno. Genera dos secretos independientes con `python -c "import secrets; print(secrets.token_urlsafe(64))"` y limita el acceso al archivo de entorno.
2. Configura el DNS del dominio hacia el servidor y habilita los puertos 80 y 443 para HTTPS. Ejecuta los comandos siguientes desde la raíz del proyecto.

```bash
docker compose --env-file .env.production -f compose.production.yml up -d --build --wait
docker compose --env-file .env.production -f compose.production.yml exec web python manage.py check --deploy --fail-level WARNING
docker compose --env-file .env.production -f compose.production.yml exec web python manage.py createsuperuser
```

3. Si ya existe una base de la versión anterior, crea un respaldo y restaura una copia en pruebas antes de aplicar las migraciones. Los datos de una instalación anterior se deben transferir mediante un respaldo de PostgreSQL. El arranque aplica las migraciones pendientes.
4. Confirma con la empresa los permisos de cada puesto, el proceso de confirmación de pagos y el tratamiento de IVA, retenciones y anulaciones con Contabilidad. Los reportes sirven para control interno. La emisión de comprobantes electrónicos y el envío de declaraciones al SRI requieren su propia integración.
5. Antes de dar acceso a usuarios, comprueba la restauración de un respaldo, las alertas de disponibilidad y los flujos críticos con sus cuentas definitivas. Rota las credenciales del archivo original si se usaron en algún entorno.

El proyecto conserva el paquete `django-fsm` para el flujo de órdenes. El paquete anuncia el fin de su mantenimiento. Registra su reemplazo en el plan de actualizaciones de la empresa.

## Identidad visual

La interfaz utiliza el isotipo incluido en el proyecto y la paleta de la referencia de MD. El rojo anaranjado identifica las acciones principales. El azul, el magenta y el amarillo se usan en indicadores y estados con etiquetas de texto. El chárter académico v0.3 orientó el recorrido de uso y la verificación del alcance.

## Seguridad y configuración local

Antes de iniciar el proyecto, copiar `.env.example` a `.env`
y sustituir los marcadores de DJANGO_SECRET_KEY y
POSTGRES_PASSWORD por valores propios y seguros.

El repositorio no incluye bases de datos respaldadas,
contraseñas de demostración ni credenciales privadas.

La entrega académica portable se distribuye por separado.
