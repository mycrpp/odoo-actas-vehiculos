# Actas de vehículos (wift_vehicle_handover)

Módulo para Odoo 19 que reemplaza las actas de ClearQuote: actas de vehículos
con fotos por zona, kilometraje, combustible o batería, accesorios, observaciones y firma del cliente.

## Qué hace

- **7 tipos de acta**, a elegir al crearla: acta general; acta de entrega de vehículo de enlace, de
  reemplazo o titular; y acta de devolución de vehículo de enlace, de reemplazo o titular. Se puede
  filtrar y agrupar por movimiento (general, entrega, devolución) y por tipo de vehículo (enlace,
  reemplazo, titular). En las actas de enlace y reemplazo se indica también el vehículo titular.

- **Estructura**: cada contrato es un **proyecto** de Odoo y cada auto es una **tarea** de ese proyecto
  (con su campo *Vehículo*). Las actas se crean desde la tarea del auto con "Nueva acta".
- **Acta** (`vehicle.handover`), con número correlativo `ACTA/AAAA/00001`, ligada a la tarea, al
  proyecto, a la **suscripción** y al vehículo de Flota. La suscripción y el cliente se completan solos
  desde la tarea o su proyecto.
- **Zonas con fotos**: al crear el acta se cargan las zonas configuradas (frontal, laterales, trasera,
  interior, tablero, maletero, etc.). Cada zona tiene estado (sin daño, rayón, abolladura...),
  comentario y varias fotos (desde el celular se abre la cámara). Las zonas y cuáles exigen foto se
  configuran en *Actas > Configuración > Zonas del vehículo*. **Los daños los marca a mano quien inspecciona**:
  Odoo no analiza las fotos.
- **Estados**: Borrador → Por firmar → Firmada (bloqueada) / Anulada. "Listo para firmar" valida que
  haya kilometraje y las fotos obligatorias.
- **Firma en sitio**: pestaña *Firmas*, el cliente firma en la tablet o celular y se presiona
  "Registrar firma en sitio".
- **Firma a distancia**: "Enviar a firma por correo" manda al cliente un enlace al portal de Odoo
  (el mismo mecanismo de firma de cotizaciones; no requiere la app Sign). El cliente ve datos y fotos,
  descarga el PDF y firma desde su celular.
- **Al firmar**: se genera el PDF del acta con fotos y firmas, se envía por correo al cliente, queda
  como nota con el PDF en el chatter de la **tarea** y del **contrato**, y se actualiza el odómetro del
  vehículo.
- **Comparación**: en devoluciones se busca la última entrega firmada del mismo vehículo (en actas
  generales, la última acta firmada),
  se calculan los km recorridos y se destacan en rojo los **daños nuevos**: zonas que quien inspecciona marcó con daño y que en la entrega estaban marcadas sin daño.
- **Botones**: "Nueva acta" y contador de actas en la tarea; contador en el proyecto (actas de todos
  sus autos, agrupadas por vehículo), en la suscripción y en el vehículo.
  La tarea tiene un campo *Vehículo* que se usa por defecto en sus actas.
- **Permisos**: grupo *Actas de vehículos / Usuario* (crea y firma actas) y *Administrador*
  (configura zonas y elimina borradores).

## Instalación en Odoo.sh

1. Copiar la carpeta `wift_vehicle_handover` a la raíz del repositorio de Odoo.sh (o a la carpeta de
   addons que use el proyecto), en una rama de **desarrollo o staging**.
2. Hacer commit y push. Odoo.sh construye la rama.
3. En esa base: *Aplicaciones > Actualizar lista de aplicaciones*, buscar "Actas de vehículos" e instalar.
4. Asignar a los usuarios de terreno el grupo *Actas de vehículos / Usuario* (Ajustes > Usuarios).
5. Probar el flujo completo en staging y luego hacer merge a producción.

Pruebas automáticas incluidas: `--test-tags /wift_vehicle_handover`.

## Supuestos a confirmar

- Versión **Odoo 19**.
- La suscripción se busca en este orden: la de la tarea, la del proyecto (línea de venta) o el pedido
  de venta configurado en el proyecto.
