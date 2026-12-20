import base64
import io

from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


def _png(color="red"):
    buf = io.BytesIO()
    Image.new("RGB", (200, 120), color).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue())


class HandoverCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Cliente Prueba", "email": "cliente@example.com"})
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "Marca"})
        model = cls.env["fleet.vehicle.model"].create({"name": "Modelo", "brand_id": brand.id})
        cls.vehicle = cls.env["fleet.vehicle"].create({"model_id": model.id, "license_plate": "ABCD12"})
        project = cls.env["project.project"].create({"name": "Entregas"})
        cls.task = cls.env["project.task"].create({
            "name": "Entrega ABCD12", "project_id": project.id,
            "partner_id": cls.partner.id, "handover_vehicle_id": cls.vehicle.id,
        })
        cls.order = cls.env["sale.order"].create({"partner_id": cls.partner.id})

    def _new_handover(self, handover_type="delivery_main", odometer=1000, condition="ok"):
        handover = self.env["vehicle.handover"].create({
            "handover_type": handover_type,
            "vehicle_id": self.vehicle.id,
            "partner_id": self.partner.id,
            "task_id": self.task.id,
            "sale_order_id": self.order.id,
            "odometer": odometer,
            "fuel_level": "75",
        })
        for line in handover.line_ids:
            photo = self.env["ir.attachment"].create({
                "name": "foto.png", "datas": _png(), "mimetype": "image/png",
            })
            line.write({"photo_ids": [(4, photo.id)], "condition": condition if line.zone_id.name == "Frontal" else "ok"})
        return handover


@tagged("post_install", "-at_install")
class TestVehicleHandover(HandoverCommon):

    def test_default_zones_and_sequence(self):
        handover = self.env["vehicle.handover"].create({
            "handover_type": "general", "vehicle_id": self.vehicle.id, "partner_id": self.partner.id})
        self.assertTrue(handover.name.startswith("ACTA/"))
        self.assertEqual(len(handover.line_ids), self.env["vehicle.handover.zone"].search_count([]))
        with self.assertRaises(UserError):
            handover.action_confirm()  # sin km ni fotos

    def test_full_flow_onsite(self):
        handover = self._new_handover()
        self.assertTrue(all(l.res_model == "vehicle.handover.line" for l in handover.line_ids.photo_ids))
        handover.action_confirm()
        self.assertEqual(handover.state, "to_sign")
        handover.customer_signature = _png("white")
        handover.action_sign_onsite()
        self.assertEqual(handover.state, "signed")
        self.assertTrue(handover.signed_pdf)
        self.assertEqual(self.vehicle.odometer, 1000)
        self.assertEqual(self.task.handover_count, 1)
        self.assertEqual(self.order.handover_count, 1)
        self.assertTrue(self.task.message_ids.filtered(lambda m: m.attachment_ids))
        self.assertTrue(self.order.message_ids.filtered(lambda m: m.attachment_ids))
        with self.assertRaises(UserError):
            handover.odometer = 5
        with self.assertRaises(UserError):
            handover.line_ids[0].comment = "cambio"

        # Devolución: detecta acta anterior, km recorridos y daño nuevo
        ret = self._new_handover("return_main", odometer=2500, condition="dent")
        self.assertEqual(ret.previous_handover_id, handover)
        self.assertEqual(ret.distance_since_previous, 1500)
        self.assertEqual(ret.new_damage_count, 1)
        self.assertEqual((ret.direction, ret.vehicle_role), ("return", "main"))

    def test_project_contract_flow(self):
        """Contrato = proyecto con su suscripción; cada auto = una tarea del proyecto."""
        customer = self.env["res.partner"].create({"name": "Empresa Contrato"})
        subscription = self.env["sale.order"].create({"partner_id": customer.id})
        project = self.env["project.project"].create({
            "name": "Contrato Empresa", "partner_id": customer.id,
            "reinvoiced_sale_order_id": subscription.id,
        })
        car_task = self.env["project.task"].create({
            "name": "Auto ABCD12", "project_id": project.id, "handover_vehicle_id": self.vehicle.id,
        })
        action = car_task.action_create_handover()
        handover = self.env["vehicle.handover"].with_context(action["context"]).create({
            "handover_type": "delivery_replacement", "odometer": 10})
        self.assertEqual((handover.direction, handover.vehicle_role), ("delivery", "replacement"))
        self.assertEqual(handover.vehicle_id, self.vehicle)
        self.assertEqual(handover.project_id, project)
        self.assertEqual(handover.partner_id, customer)
        self.assertEqual(handover.sale_order_id, subscription)
        self.assertEqual(project.handover_count, 1)
        self.assertEqual(car_task.handover_count, 1)

    def test_send_for_signature_action(self):
        handover = self._new_handover()
        action = handover.action_send_for_signature()
        self.assertEqual(handover.state, "to_sign")
        self.assertEqual(action["res_model"], "mail.compose.message")
        composer = self.env["mail.compose.message"].with_context(action["context"]).create({})
        self.assertIn("/my/handovers/", composer.body)
        composer._action_send_mail()

    def test_report_renders(self):
        handover = self._new_handover()
        html = self.env["ir.actions.report"]._render_qweb_html(
            "wift_vehicle_handover.action_report_vehicle_handover", handover.ids)[0]
        self.assertIn(b"ABCD12", html)
        self.assertIn(b"data:image/", html)


@tagged("post_install", "-at_install")
class TestVehicleHandoverPortal(HttpCase, HandoverCommon):

    def test_portal_sign(self):
        handover = self._new_handover()
        handover.action_confirm()
        url = handover.get_portal_url()
        res = self.url_open(url)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Firmar acta", res.text)
        res = self.make_jsonrpc_request(handover.get_portal_url(suffix="/accept"), {
            "name": "Cliente Prueba", "signature": _png("white").decode(),
        })
        self.assertTrue(res.get("force_refresh"), res)
        self.assertEqual(handover.state, "signed")
        self.assertTrue(handover.customer_signed_remotely)
        # PDF por portal
        res = self.url_open(handover.get_portal_url(report_type="html"))
        self.assertEqual(res.status_code, 200)
