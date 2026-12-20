import binascii

from odoo import _, http
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.tools import is_html_empty

from odoo.addons.portal.controllers.portal import CustomerPortal


class VehicleHandoverPortal(CustomerPortal):

    @http.route(["/my/handovers/<int:handover_id>"], type="http", auth="public", website=True)
    def portal_handover_page(self, handover_id, access_token=None, report_type=None, download=False, message=None, **kw):
        try:
            handover_sudo = self._document_check_access("vehicle.handover", handover_id, access_token=access_token)
        except (AccessError, MissingError):
            return request.redirect("/my")
        if report_type in ("html", "pdf", "text"):
            return self._show_report(
                model=handover_sudo, report_type=report_type,
                report_ref="wift_vehicle_handover.action_report_vehicle_handover", download=download)
        values = {
            "handover": handover_sudo,
            "page_name": "vehicle_handover",
            "conditions": dict(handover_sudo.line_ids._fields["condition"].selection),
            "type_label": dict(handover_sudo._fields["handover_type"].selection).get(handover_sudo.handover_type),
            "fuel_label": dict(handover_sudo._fields["fuel_level"].selection).get(handover_sudo.fuel_level),
            "report_url": handover_sudo.get_portal_url(report_type="pdf", download=True),
            "message": message,
            "no_breadcrumbs": True,
            "is_html_empty": is_html_empty,
        }
        return request.render("wift_vehicle_handover.portal_vehicle_handover_page", values)

    @http.route(["/my/handovers/<int:handover_id>/accept"], type="jsonrpc", auth="public", website=True)
    def portal_handover_accept(self, handover_id, access_token=None, name=None, signature=None):
        access_token = access_token or request.httprequest.args.get("access_token")
        try:
            handover_sudo = self._document_check_access("vehicle.handover", handover_id, access_token=access_token)
        except (AccessError, MissingError):
            return {"error": _("Acta no válida.")}
        if handover_sudo.state != "to_sign":
            return {"error": _("Esta acta no está pendiente de firma.")}
        if not signature:
            return {"error": _("Falta la firma.")}
        try:
            handover_sudo.write({
                "customer_signed_by": name,
                "customer_signature": signature,
            })
            request.env.cr.flush()
        except (TypeError, binascii.Error):
            return {"error": _("La firma no es válida.")}
        handover_sudo._action_signed(remote=True)
        return {
            "force_refresh": True,
            "redirect_url": handover_sudo.get_portal_url(query_string="&message=signed"),
        }
