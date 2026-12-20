from odoo import fields, models


class FleetVehicle(models.Model):
    _inherit = "fleet.vehicle"

    handover_ids = fields.One2many("vehicle.handover", "vehicle_id", "Actas")
    handover_count = fields.Integer("N° de actas", compute="_compute_handover_count")

    def _compute_handover_count(self):
        data = self.env["vehicle.handover"]._read_group(
            [("vehicle_id", "in", self.ids)], ["vehicle_id"], ["__count"])
        counts = {vehicle.id: count for vehicle, count in data}
        for vehicle in self:
            vehicle.handover_count = counts.get(vehicle.id, 0)

    def action_view_handovers(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("wift_vehicle_handover.action_vehicle_handover")
        action["domain"] = [("vehicle_id", "=", self.id)]
        action["context"] = {"default_vehicle_id": self.id, "default_odometer": self.odometer}
        return action
