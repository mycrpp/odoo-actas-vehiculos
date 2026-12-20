from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    handover_ids = fields.One2many("vehicle.handover", "sale_order_id", "Actas")
    handover_count = fields.Integer("N° de actas", compute="_compute_handover_count")

    def _compute_handover_count(self):
        data = self.env["vehicle.handover"]._read_group(
            [("sale_order_id", "in", self.ids)], ["sale_order_id"], ["__count"])
        counts = {order.id: count for order, count in data}
        for order in self:
            order.handover_count = counts.get(order.id, 0)

    def action_view_handovers(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("wift_vehicle_handover.action_vehicle_handover")
        action["domain"] = [("sale_order_id", "=", self.id)]
        action["context"] = {
            "default_sale_order_id": self.id,
            "default_partner_id": self.partner_id.id,
        }
        return action
