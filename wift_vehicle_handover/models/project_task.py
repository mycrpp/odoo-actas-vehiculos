from odoo import fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    handover_ids = fields.One2many("vehicle.handover", "task_id", "Actas")
    handover_count = fields.Integer("N° de actas", compute="_compute_handover_count")
    handover_vehicle_id = fields.Many2one(
        "fleet.vehicle", "Vehículo", help="Vehículo que se usará por defecto en las actas de esta tarea.")

    def _compute_handover_count(self):
        data = self.env["vehicle.handover"]._read_group(
            [("task_id", "in", self.ids)], ["task_id"], ["__count"])
        counts = {task.id: count for task, count in data}
        for task in self:
            task.handover_count = counts.get(task.id, 0)

    def _get_handover_sale_order(self):
        """Suscripción del contrato: la de la tarea o, si no tiene, la de su proyecto."""
        self.ensure_one()
        task = self.sudo()  # el equipo de terreno puede no tener permisos de Ventas
        project = task.project_id
        order = task.sale_order_id or project.sale_order_id or project.reinvoiced_sale_order_id
        return order.with_env(self.env)

    def _handover_default_context(self):
        self.ensure_one()
        return {
            "default_task_id": self.id,
            "default_vehicle_id": self.handover_vehicle_id.id,
            "default_odometer": self.handover_vehicle_id.odometer,
        }

    def action_create_handover(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Nueva acta",
            "res_model": "vehicle.handover",
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "current",
            "context": self._handover_default_context(),
        }

    def action_view_handovers(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("wift_vehicle_handover.action_vehicle_handover")
        action["domain"] = [("task_id", "=", self.id)]
        action["context"] = self._handover_default_context()
        return action
