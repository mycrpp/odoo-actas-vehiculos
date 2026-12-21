import base64

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.image import image_data_uri, image_process

CONDITIONS = [
    ("ok", "Sin daño"),
    ("dirty", "Sucio"),
    ("scratch", "Rayón"),
    ("dent", "Abolladura"),
    ("broken", "Roto / quebrado"),
    ("missing", "Faltante"),
    ("other", "Otro"),
]


class VehicleHandoverLine(models.Model):
    _name = "vehicle.handover.line"
    _description = "Zona inspeccionada en el acta"
    _order = "sequence, id"

    handover_id = fields.Many2one("vehicle.handover", "Acta", required=True, ondelete="cascade", index=True)
    state = fields.Selection(related="handover_id.state", string="Estado del acta")
    sequence = fields.Integer(default=10)
    zone_id = fields.Many2one("vehicle.handover.zone", "Zona", required=True)
    zone_instructions = fields.Char(related="zone_id.instructions")
    photo_required = fields.Boolean(related="zone_id.photo_required")
    condition = fields.Selection(CONDITIONS, "Estado", default="ok", required=True)
    comment = fields.Text("Comentario")
    photo_ids = fields.Many2many(
        "ir.attachment", "vehicle_handover_line_photo_rel", "line_id", "attachment_id", "Fotos")
    photo_count = fields.Integer("N° fotos", compute="_compute_photo_count")
    cover_photo_id = fields.Many2one("ir.attachment", "Foto principal", compute="_compute_photo_count")
    is_complete = fields.Boolean("Completa", compute="_compute_photo_count",
                                 help="Tiene fotos, o la zona no exige foto.")
    photo_preview = fields.Html("Vista previa", compute="_compute_photo_preview", sanitize=False)

    previous_line_id = fields.Many2one(
        "vehicle.handover.line", "Zona en acta anterior", compute="_compute_previous_line")
    previous_condition = fields.Selection(
        CONDITIONS, "Estado anterior", compute="_compute_previous_line")
    is_new_damage = fields.Boolean(
        "Daño nuevo", compute="_compute_previous_line",
        help="Se marca cuando quien inspecciona registró un daño en una zona que en el acta anterior estaba sin daño. "
             "Odoo no detecta daños en las fotos: solo compara lo que se marcó en cada acta.")

    @api.depends("photo_ids", "zone_id.photo_required")
    def _compute_photo_count(self):
        for line in self:
            images = line.photo_ids.filtered(lambda a: (a.mimetype or "").startswith("image/"))
            line.photo_count = len(line.photo_ids)
            line.cover_photo_id = images[:1]
            line.is_complete = bool(line.photo_ids) or not line.zone_id.photo_required

    @api.depends("photo_ids")
    def _compute_photo_preview(self):
        for line in self:
            images = line.photo_ids.filtered(lambda a: (a.mimetype or "").startswith("image/"))
            line.photo_preview = "".join(
                f'<a href="/web/image/{att.id}" target="_blank">'
                f'<img src="/web/image/{att.id}/480x320" class="img-thumbnail me-2 mb-2" '
                f'style="max-height: 160px;" alt="Foto"/></a>'
                for att in images if att.id
            ) or False

    @api.depends("zone_id", "condition", "handover_id.previous_handover_id")
    def _compute_previous_line(self):
        for line in self:
            previous = line.handover_id.previous_handover_id.line_ids.filtered(
                lambda l: l.zone_id == line.zone_id)[:1]
            line.previous_line_id = previous
            line.previous_condition = previous.condition if previous else False
            line.is_new_damage = bool(previous) and line.condition != "ok" and previous.condition == "ok"

    def _check_editable(self):
        if not self.env.context.get("handover_force_write") and any(
                l.handover_id.state == "signed" for l in self):
            raise UserError(_("Un acta firmada no se puede modificar."))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._check_editable()
        lines._link_photos()
        return lines

    def write(self, vals):
        self._check_editable()
        res = super().write(vals)
        if "photo_ids" in vals:
            self._link_photos()
        return res

    def unlink(self):
        self._check_editable()
        return super().unlink()

    def _link_photos(self):
        """Las fotos subidas quedan ligadas a la línea para que hereden sus permisos de acceso."""
        for line in self:
            orphans = line.photo_ids.sudo().filtered(
                lambda a: a.res_model != line._name or a.res_id != line.id)
            orphans.write({"res_model": line._name, "res_id": line.id})

    def _get_photo_data_uris(self, size=1024):
        """Fotos reducidas como data URI, para el PDF y el portal."""
        self.ensure_one()
        uris = []
        for attachment in self.sudo().photo_ids.filtered(lambda a: (a.mimetype or "").startswith("image/")):
            raw = attachment.raw
            if not raw:
                continue
            try:
                raw = image_process(raw, size=(size, size), quality=80)
            except (UserError, ValueError):
                continue
            uris.append(image_data_uri(base64.b64encode(raw)))
        return uris
