{
    "name": "Actas de vehículos (entrega, devolución y reemplazo)",
    "version": "19.0.1.0.0",
    "category": "Human Resources/Fleet",
    "summary": "Actas de entrega y devolución con fotos por zona, firma del cliente, "
               "PDF y vínculo a tareas, contratos y vehículos",
    "author": "Wift",
    "license": "LGPL-3",
    "depends": ["mail", "portal", "fleet", "project", "sale", "sale_project"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "data/vehicle_handover_zone_data.xml",
        "report/vehicle_handover_report.xml",
        "data/mail_template_data.xml",
        "views/vehicle_handover_zone_views.xml",
        "views/vehicle_handover_views.xml",
        "views/project_task_views.xml",
        "views/project_project_views.xml",
        "views/sale_order_views.xml",
        "views/fleet_vehicle_views.xml",
        "views/vehicle_handover_portal_templates.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "wift_vehicle_handover/static/src/scss/handover.scss",
        ],
    },
    "application": True,
    "installable": True,
}
