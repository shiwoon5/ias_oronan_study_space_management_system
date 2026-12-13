import logging

import flet as ft

from app.rbac import has_permission
from app.services.incident_service import create, read, resolve
from app.session import current_user_id
from components import LIGHT_TEXT, PRIMARY_COLOR, TEXT_COLOR
from layouts import create_card, create_main_layout


def incidents_view(page: ft.Page):
    user_id = current_user_id(page)
    narrative = ft.TextField(label="Incident narrative", multiline=True, min_lines=4, max_length=5000)
    content_controls = [
        ft.Column(
            [
                ft.Text("Incident Reports", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
                ft.Text("Submit and track reports for study-space incidents.", size=13, color=LIGHT_TEXT),
            ],
            spacing=4,
        ),
    ]

    def notify(message, success):
        page.show_dialog(ft.SnackBar(
            ft.Text(message),
            bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
        ))
        page.update()

    def create_report(e):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            create(active_actor, narrative.value or "")
            narrative.value = ""
            notify("Incident report submitted.", True)
            page.update()
        except (ValueError, PermissionError) as exc:
            notify(str(exc), False)
        except Exception:
            logging.exception("Incident submission failed.")
            notify("Unable to submit incident report.", False)

    if has_permission(user_id, "incidents:create"):
        content_controls.append(
            create_card(
                "Submit a Report",
                ft.Column(
                    [
                        narrative,
                        ft.Button(
                            "Submit report",
                            on_click=create_report,
                            bgcolor=PRIMARY_COLOR,
                            color=ft.Colors.WHITE,
                        ),
                    ],
                    spacing=12,
                ),
                subtitle="Incident narratives are encrypted before storage",
            )
        )
    if has_permission(user_id, "incidents:read"):
        try:
            reports = read(user_id)
        except Exception:
            logging.exception("Incident query failed.")
            reports = []
            content_controls.append(ft.Text("Unable to load incident reports."))
        if reports:
            content_controls.append(
                ft.Text("Submitted Reports", size=18, weight=ft.FontWeight.BOLD, color=TEXT_COLOR)
            )
        for report in reports:
            content_controls.append(
                create_card(
                    "Report #{} - {}".format(report["id"], report["status"].title()),
                    ft.Column(
                        [
                            ft.Text("Reporter: " + report["reporter"], color=LIGHT_TEXT, size=12),
                            ft.Text(report["narrative"], color=TEXT_COLOR),
                            ft.Button(
                                "Resolve",
                                disabled=report["status"] != "open" or not has_permission(user_id, "incidents:resolve"),
                                on_click=lambda e, incident_id=report["id"]: resolve_report(incident_id),
                                bgcolor=PRIMARY_COLOR,
                                color=ft.Colors.WHITE,
                            ),
                        ],
                        spacing=12,
                    ),
                    padding_val=16,
                )
            )

    def resolve_report(incident_id):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            resolve(active_actor, incident_id)
            notify("Incident resolved.", True)
            page.navigate("/incidents")
        except Exception:
            logging.exception("Incident resolution failed.")
            notify("Unable to resolve incident.", False)

    return create_main_layout(
        page, ft.Column(content_controls, spacing=18), "/incidents", user_id
    )
