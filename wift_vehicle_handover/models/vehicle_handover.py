import base64

from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError, ValidationError

HANDOVER_TYPES = [
    ("general", "Acta general"),
    ("delivery_link", "Acta de entrega de vehículo de enlace"),
    ("delivery_replacement", "Acta de entrega de vehículo de reemplazo"),
    ("delivery_main", "Acta de entrega de vehículo titular"),
    ("return_link", "Acta de devolución de vehículo de enlace"),
    ("return_replacement", "Acta de devolución de vehículo de reemplazo"),
    ("return_main", "Acta de devolución de vehículo titular"),
]

DIRECTIONS = [("general", "General"), ("delivery", "Entrega"), ("return", "Devolución")]
VEHICLE_ROLES = [("link", "Enlace"), ("replacement", "Reemplazo"), ("main", "Titular")]

FUEL_LEVELS = [
    ("0", "Vacío"),
    ("25", "1/4"),
    ("50", "1/2"),
    ("75", "3/4"),
    ("100", "Lleno"),
]

# Campos que se pueden seguir escribiendo con el acta ya firmada (chatter, portal, etc.).
WRITABLE_WHEN_LOCKED = {
    "message_main_attachment_id", "access_token", "activity_ids", "message_follower_ids",
    "signed_pdf", "signed_pdf_name", "state",
}


class VehicleHandover(models.Model):
    _name = "vehicle.handover"
    _description = "Acta de vehículo"
    _inherit = ["portal.mixin", "mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    def _default_line_ids(self):
        zones = self.env["vehicle.handover.zone"].search([])
        return [Command.create({"zone_id": zone.id, "sequence": zone.sequence}) for zone in zones]

    name = fields.Char("Número", default=lambda self: _("Nueva"), copy=False, readonly=True)
    handover_type = fields.Selection(
        HANDOVER_TYPES, "Tipo de acta", required=True, tracking=True)
    direction = fields.Selection(
        DIRECTIONS, "Movimiento", compute="_compute_type_parts", store=True)
    vehicle_role = fields.Selection(
        VEHICLE_ROLES, "Tipo de vehículo", compute="_compute_type_parts", store=True)
    state = fields.Selection([
        ("draft", "Borrador"),
        ("to_sign", "Por firmar"),
        ("signed", "Firmada"),
        ("cancel", "Anulada"),
    ], "Estado", default="draft", required=True, copy=False, tracking=True)
    date = fields.Datetime("Fecha y hora", default=fields.Datetime.now, required=True, tracking=True)
    company_id = fields.Many2one(
        "res.company", "Compañía", required=True, default=lambda self: self.env.company)
    user_id = fields.Many2one(
        "res.users", "Responsable", default=lambda self: self.env.user, tracking=True)
    partner_id = fields.Many2one(
        "res.partner", "Cliente", required=True, tracking=True,
        compute="_compute_partner_id", store=True, readonly=False, precompute=True)

    # Vínculos: proyecto (contrato) > tarea (auto) > actas
    task_id = fields.Many2one("project.task", "Tarea", index=True, tracking=True)
    project_id = fields.Many2one(
        "project.project", "Proyecto", related="task_id.project_id", store=True, index=True)
    sale_order_id = fields.Many2one(
        "sale.order", "Suscripción", index=True, tracking=True,
        compute="_compute_sale_order_id", store=True, readonly=False, precompute=True,
        help="Suscripción del contrato. Se toma de la tarea o de su proyecto.")
    vehicle_id = fields.Many2one("fleet.vehicle", "Vehículo", required=True, tracking=True)
    license_plate = fields.Char(related="vehicle_id.license_plate", string="Patente")
    vin_sn = fields.Char(related="vehicle_id.vin_sn", string="N° de chasis")
    vehicle_fuel_type = fields.Selection(related="vehicle_id.fuel_type")
    replaced_vehicle_id = fields.Many2one(
        "fleet.vehicle", "Vehículo titular",
        help="En actas de vehículos de enlace o de reemplazo, el vehículo titular del contrato.")

    # Estado del vehículo
    odometer = fields.Float("Kilometraje", digits=(16, 0), aggregator=False, tracking=True)
    odometer_unit = fields.Selection(related="vehicle_id.odometer_unit")
    fuel_level = fields.Selection(FUEL_LEVELS, "Combustible")
    battery_level = fields.Integer("Batería (%)")
    keys_count = fields.Integer("Llaves entregadas", default=1)
    has_spare_tire = fields.Boolean("Rueda de repuesto")
    has_jack = fields.Boolean("Gata y llave de ruedas")
    has_safety_kit = fields.Boolean("Botiquín y triángulos")
    has_documents = fields.Boolean("Documentos (padrón, permiso de circulación, SOAP)")
    notes = fields.Html("Observaciones generales")
    line_ids = fields.One2many(
        "vehicle.handover.line", "handover_id", "Zonas inspeccionadas",
        default=_default_line_ids, copy=True)
    photo_count = fields.Integer("Fotos", compute="_compute_photo_count")
    zones_done_count = fields.Integer("Zonas completas", compute="_compute_photo_count")
    zones_total_count = fields.Integer("Zonas", compute="_compute_photo_count")
    progress = fields.Float("Avance", compute="_compute_photo_count",
                            help="Porcentaje de zonas con sus fotos obligatorias.")
    damage_count = fields.Integer("Zonas con daño", compute="_compute_damage")
    new_damage_count = fields.Integer("Daños nuevos", compute="_compute_damage")

    # Comparación con el acta anterior del mismo vehículo
    previous_handover_id = fields.Many2one(
        "vehicle.handover", "Acta anterior", compute="_compute_previous_handover", store=True,
        readonly=False, help="Acta firmada anterior del mismo vehículo, usada para detectar daños nuevos.")
    previous_odometer = fields.Float(related="previous_handover_id.odometer", string="Km acta anterior", digits=(16, 0))
    distance_since_previous = fields.Float("Km recorridos", compute="_compute_distance", digits=(16, 0))

    # Firmas
    customer_signature = fields.Image("Firma del cliente", max_width=1024, max_height=1024, copy=False)
    customer_signed_by = fields.Char("Firmado por", copy=False)
    customer_signed_on = fields.Datetime("Fecha de firma", copy=False, readonly=True)
    customer_signed_remotely = fields.Boolean("Firmada a distancia", copy=False, readonly=True)
    user_signature = fields.Image("Firma del responsable", max_width=1024, max_height=1024, copy=False)
    signed_pdf = fields.Binary("Acta firmada (PDF)", attachment=True, copy=False, readonly=True)
    signed_pdf_name = fields.Char(copy=False)

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends("task_id")
    def _compute_sale_order_id(self):
        for handover in self:
            order = handover.task_id and handover.task_id._get_handover_sale_order()
            if order:
                handover.sale_order_id = order

    @api.depends("task_id", "sale_order_id")
    def _compute_partner_id(self):
        for handover in self:
            if handover.partner_id:
                continue
            task = handover.task_id
            handover.partner_id = (task.partner_id or task.project_id.partner_id
                                   or handover.sale_order_id.partner_id)

    @api.depends("line_ids.photo_ids", "line_ids.zone_id.photo_required")
    def _compute_photo_count(self):
        for handover in self:
            lines = handover.line_ids
            done = lines.filtered("is_complete")
            handover.photo_count = len(lines.photo_ids)
            handover.zones_done_count = len(done)
            handover.zones_total_count = len(lines)
            handover.progress = 100.0 * len(done) / len(lines) if lines else 0.0

    @api.depends("line_ids.condition", "line_ids.is_new_damage")
    def _compute_damage(self):
        for handover in self:
            handover.damage_count = len(handover.line_ids.filtered(lambda l: l.condition != "ok"))
            handover.new_damage_count = len(handover.line_ids.filtered("is_new_damage"))

    @api.depends("handover_type")
    def _compute_type_parts(self):
        for handover in self:
            direction, _sep, role = (handover.handover_type or "").partition("_")
            handover.direction = direction or False
            handover.vehicle_role = role or False

    @api.depends("vehicle_id", "direction", "date")
    def _compute_previous_handover(self):
        for handover in self:
            if handover.direction not in ("return", "general") or not handover.vehicle_id:
                handover.previous_handover_id = False
                continue
            domain = [
                ("vehicle_id", "=", handover.vehicle_id.id),
                ("state", "=", "signed"),
            ]
            if handover.direction == "return":
                # Una devolución se compara con la última entrega firmada del mismo vehículo.
                domain.append(("direction", "=", "delivery"))
            if handover.date:
                domain.append(("date", "<=", handover.date))
            if handover._origin.id:
                domain.append(("id", "!=", handover._origin.id))
            handover.previous_handover_id = self.search(domain, order="date desc, id desc", limit=1)

    @api.depends("odometer", "previous_handover_id.odometer")
    def _compute_distance(self):
        for handover in self:
            previous = handover.previous_handover_id.odometer
            handover.distance_since_previous = handover.odometer - previous if previous else 0.0

    def _compute_access_url(self):
        super()._compute_access_url()
        for handover in self:
            handover.access_url = f"/my/handovers/{handover.id}"

    # ------------------------------------------------------------------
    # Onchanges y valores por defecto
    # ------------------------------------------------------------------
    @api.onchange("vehicle_id")
    def _onchange_vehicle_id(self):
        if self.vehicle_id and not self.odometer:
            self.odometer = self.vehicle_id.odometer

    @api.onchange("task_id")
    def _onchange_task_id(self):
        if self.task_id.handover_vehicle_id and not self.vehicle_id:
            self.vehicle_id = self.task_id.handover_vehicle_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Nueva")) == _("Nueva"):
                vals["name"] = self.env["ir.sequence"].next_by_code("vehicle.handover") or _("Nueva")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get("handover_force_write") and set(vals) - WRITABLE_WHEN_LOCKED:
            if any(h.state == "signed" for h in self):
                raise UserError(_("Un acta firmada no se puede modificar. Anúlela y cree una nueva."))
        return super().write(vals)

    def unlink(self):
        if any(h.state == "signed" for h in self):
            raise UserError(_("No se puede eliminar un acta firmada."))
        return super().unlink()

    @api.constrains("battery_level")
    def _check_battery_level(self):
        for handover in self:
            if not 0 <= handover.battery_level <= 100:
                raise ValidationError(_("El nivel de batería debe estar entre 0 y 100."))

    # ------------------------------------------------------------------
    # Flujo
    # ------------------------------------------------------------------
    def _check_ready_to_sign(self):
        for handover in self:
            errors = []
            if handover.odometer <= 0:
                errors.append(_("Ingrese el kilometraje."))
            missing = handover.line_ids.filtered(lambda l: l.zone_id.photo_required and not l.photo_ids)
            if missing:
                errors.append(_("Faltan fotos en: %s.", ", ".join(missing.mapped("zone_id.name"))))
            if errors:
                raise UserError(_("El acta %s no está completa:\n- %s", handover.name, "\n- ".join(errors)))

    def action_confirm(self):
        """Borrador -> Por firmar: valida datos y fotos obligatorias."""
        self._check_ready_to_sign()
        self.filtered(lambda h: h.state == "draft").write({"state": "to_sign"})
        return True

    def action_back_to_draft(self):
        self.filtered(lambda h: h.state in ("to_sign", "cancel")).write({"state": "draft"})
        return True

    def action_cancel(self):
        for handover in self:
            handover.with_context(handover_force_write=True).write({"state": "cancel"})
        return True

    def action_sign_onsite(self):
        """Firma en el momento (tablet / celular) con el widget de firma."""
        self.ensure_one()
        if self.state == "draft":
            self.action_confirm()
        if not self.customer_signature:
            raise UserError(_("Falta la firma del cliente."))
        if not self.customer_signed_by:
            self.customer_signed_by = self.partner_id.name
        self._action_signed()
        return True

    def action_send_for_signature(self):
        """Envía al cliente un correo con el enlace al portal para firmar a distancia."""
        self.ensure_one()
        if self.state == "draft":
            self.action_confirm()
        if self.state != "to_sign":
            raise UserError(_("Solo se pueden enviar a firma actas en estado 'Por firmar'."))
        template = self.env.ref("wift_vehicle_handover.mail_template_handover_sign_request")
        return {
            "type": "ir.actions.act_window",
            "res_model": "mail.compose.message",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": {
                "default_model": self._name,
                "default_res_ids": self.ids,
                "default_template_id": template.id,
                "default_composition_mode": "comment",
                "default_email_layout_xmlid": "mail.mail_notification_light",
                "mark_so_as_sent": False,
                "force_email": True,
            },
        }

    def action_view_task(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "project.task",
            "res_id": self.task_id.id,
            "view_mode": "form",
            "views": [(False, "form")],
        }

    def action_preview_portal(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "target": "new",
            "url": self.get_portal_url(),
        }

    def _get_report_filename(self):
        self.ensure_one()
        plate = self.license_plate or ""
        return f"{self.name} {plate}".strip().replace("/", "-") + ".pdf"

    def _action_signed(self, remote=False):
        """Marca el acta como firmada, genera el PDF, lo archiva y lo envía al cliente."""
        for handover in self:
            handover.with_context(handover_force_write=True).write({
                "state": "signed",
                "customer_signed_on": fields.Datetime.now(),
                "customer_signed_remotely": remote,
            })
            handover._update_vehicle_odometer()
            pdf, _fmt = self.env["ir.actions.report"].sudo()._render_qweb_pdf(
                "wift_vehicle_handover.action_report_vehicle_handover", res_ids=handover.ids)
            filename = handover._get_report_filename()
            handover.with_context(handover_force_write=True).write({
                "signed_pdf": base64.b64encode(pdf),
                "signed_pdf_name": filename,
            })
            handover._post_signed_pdf(pdf, filename)

    def _update_vehicle_odometer(self):
        self.ensure_one()
        vehicle = self.vehicle_id
        if self.odometer and self.odometer > vehicle.odometer:
            self.env["fleet.vehicle.odometer"].sudo().create({
                "vehicle_id": vehicle.id,
                "value": self.odometer,
                "date": fields.Date.to_date(self.date) or fields.Date.today(),
            })
            vehicle.invalidate_recordset(["odometer"])

    def _post_signed_pdf(self, pdf, filename):
        self.ensure_one()
        type_label = dict(HANDOVER_TYPES)[self.handover_type]
        body = _("%(type)s %(name)s firmada por %(who)s.",
                 type=type_label, name=self.name, who=self.customer_signed_by or self.partner_id.name)
        # 1) En el acta: se envía por correo al cliente con el PDF adjunto.
        self.sudo().message_post(
            body=_("%s Se adjunta el acta firmada.", body),
            attachments=[(filename, pdf)],
            partner_ids=self.partner_id.ids,
            subtype_xmlid="mail.mt_comment",
            message_type="comment",
        )
        # 2) En la tarea y el contrato: queda como nota interna con el PDF.
        for record in (self.task_id, self.sale_order_id):
            if record:
                record.sudo().message_post(
                    body=body,
                    attachments=[(filename, pdf)],
                    subtype_xmlid="mail.mt_note",
                    message_type="comment",
                )

    # ------------------------------------------------------------------
    # Portal
    # ------------------------------------------------------------------
    def _get_portal_return_action(self):
        return self.env.ref("wift_vehicle_handover.action_vehicle_handover")

    def _compute_display_name(self):
        type_labels = dict(HANDOVER_TYPES)
        for handover in self:
            plate = handover.license_plate or handover.vehicle_id.display_name or ""
            type_label = type_labels.get(handover.handover_type, "").removeprefix("Acta ")
            handover.display_name = f"{handover.name} - {type_label} {plate}".strip()
