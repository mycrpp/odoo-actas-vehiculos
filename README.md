# Actas de vehículos para Odoo 19

Módulo de Odoo 19 (`wift_vehicle_handover`) para reemplazar las actas de ClearQuote: actas de entrega y
devolución de vehículos con fotos por zona, kilometraje, combustible, firma del cliente (en sitio o a
distancia desde el celular), PDF firmado y archivo automático en la tarea del auto y en la suscripción.

**Demo con capturas reales:** abrir [`docs/index.html`](docs/index.html) (o la página de GitHub Pages, si
está activada para este repositorio). PDF de ejemplo: [`docs/ejemplo-acta-devolucion-firmada.pdf`](docs/ejemplo-acta-devolucion-firmada.pdf).

| Acta en el escritorio | En el celular | Firma del cliente |
|---|---|---|
| ![Acta](docs/img/04_acta_borrador.jpg) | ![Celular](docs/img/04m_acta_movil.jpg) | ![Firma](docs/img/10_portal_firma.jpg) |

## Flujo

1. Cada contrato es un **proyecto** y cada auto es una **tarea** con su vehículo.
2. Desde la tarea, **Nueva acta**: se elige uno de los 7 tipos (general; entrega o devolución de vehículo
   de enlace, de reemplazo o titular). El auto, el kilometraje, el cliente y la suscripción se completan solos.
3. Se marca el estado de cada zona, con fotos y comentario. Las devoluciones se comparan con la última
   entrega y los daños nuevos quedan en rojo.
4. El cliente firma en la tablet o recibe un correo y firma desde su celular (portal de Odoo, sin la app Sign).
5. Al firmar se genera el PDF, se envía al cliente, queda en el chatter de la tarea y de la suscripción,
   se actualiza el odómetro y el acta queda bloqueada.

## Instalación en Odoo.sh

1. Copiar la carpeta `wift_vehicle_handover` a la raíz del repositorio de Odoo.sh, en una rama de staging.
2. Commit y push; en la base de staging: *Aplicaciones > Actualizar lista* e instalar "Actas de vehículos".
3. Dar a los usuarios de terreno el grupo *Actas de vehículos / Usuario*.
4. Probar el flujo completo y luego pasar a producción.

Más detalle en [`wift_vehicle_handover/README.md`](wift_vehicle_handover/README.md). Pruebas automáticas:
`--test-tags /wift_vehicle_handover`.

> Los datos y fotos de la demo son ficticios.
