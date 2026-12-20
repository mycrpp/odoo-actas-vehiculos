from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = "project.project"

    handover_count = fields.Integer("N° de actas", compute="_compute_handover_count")

    def _compute_handover_count(self):
        data = self.env["vehicle.handover"]._read_group(
            [("project_id", "in", self.ids)], ["project_id"], ["__count"])
        counts = {project.id: count for project, count in data}
        for project in self:
            project.handover_count = counts.get(project.id, 0)

    def action_view_handovers(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("wift_vehicle_handover.action_vehicle_handover")
        action["domain"] = [("project_id", "=", self.id)]
        action["context"] = {"search_default_group_vehicle": 1, "create": False}
        return action
