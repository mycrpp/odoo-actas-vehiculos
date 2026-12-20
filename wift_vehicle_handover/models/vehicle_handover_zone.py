from odoo import fields, models


class VehicleHandoverZone(models.Model):
    _name = "vehicle.handover.zone"
    _description = "Zona del vehículo a inspeccionar"
    _order = "sequence, id"

    name = fields.Char("Zona", required=True, translate=True)
    sequence = fields.Integer(default=10)
    photo_required = fields.Boolean(
        "Foto obligatoria", default=True,
        help="El acta no se puede enviar a firma si esta zona no tiene al menos una foto.")
    instructions = fields.Char("Instrucciones", help="Qué debe fotografiar el responsable.")
    active = fields.Boolean(default=True)
