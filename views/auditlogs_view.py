import logging

import flet as ft

from app.services.audit_service import read_log, verify
from app.session import current_user_id
from components import BG_WHITE, BORDER_COLOR, LIGHT_TEXT, TABLE_HEADER_BG, TEXT_COLOR
from layouts import create_card, create_main_layout


def audit_logs_view(page: ft.Page):
    user_id = current_user_id(page)
    rows = read_log(user_id)
    actions = sorted({str(row["action"]) for row in rows})
    action_filter = ft.Dropdown(
        label="Action type",
        options=[ft.dropdown.Option("All actions")]
        + [ft.dropdown.Option(action) for action in actions],
        value="All actions",
        width=260,
    )
    search = ft.TextField(
        label="Search",
        hint_text="Search action, target, or outcome",
        width=320,
    )
    result = ft.Text("Audit integrity has not been checked.", color=LIGHT_TEXT)
    table = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO)

    def render_table(e=None):
        query = (search.value or "").strip().casefold()
        selected_action = action_filter.value or "All actions"
        filtered_rows = [
            row
            for row in rows
            if (selected_action == "All actions" or row["action"] == selected_action)
            and (
                not query
                or query
                in " ".join(
                    str(row[key] or "")
                    for key in ("stamp", "actor_id", "action", "target", "outcome")
                ).casefold()
            )
        ]
        header = ft.Container(
            content=ft.Row(
                [
                    ft.Text("Timestamp", width=250, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Actor", width=80, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Action", width=180, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Target", width=180, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Outcome", width=100, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                ],
                spacing=0,
            ),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            bgcolor=TABLE_HEADER_BG,
        )
        rendered = [
            ft.Container(
                content=ft.Row(
                    [
                        ft.Text(str(row["stamp"]), width=250, size=12, color=TEXT_COLOR),
                        ft.Text(str(row["actor_id"] or "system"), width=80, size=12, color=TEXT_COLOR),
                        ft.Text(str(row["action"]), width=180, size=12, color=TEXT_COLOR),
                        ft.Text(str(row["target"]), width=180, size=12, color=TEXT_COLOR),
                        ft.Text(
                            str(row["outcome"]),
                            width=100,
                            size=12,
                            color=ft.Colors.GREEN_700
                            if row["outcome"] == "SUCCESS"
                            else ft.Colors.RED_700,
                        ),
                    ],
                    spacing=0,
                ),
                padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                bgcolor=BG_WHITE if index % 2 == 0 else "#F7F4FB",
                border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
            )
            for index, row in enumerate(filtered_rows)
        ]
        if not rendered:
            rendered = [
                ft.Container(
                    content=ft.Text("No audit events match these filters.", color=LIGHT_TEXT),
                    padding=ft.Padding.all(20),
                    bgcolor=BG_WHITE,
                )
            ]
        table.controls = [header, *rendered]
        page.update()

    def verify_chain(e):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            verification = verify(active_actor)
            result.value = (
                "Chain valid."
                if verification["valid"]
                else "Chain invalid at entry {}.".format(verification["first_bad_entry"])
            )
            result.color = (
                ft.Colors.GREEN_700 if verification["valid"] else ft.Colors.RED_700
            )
        except Exception:
            logging.exception("Audit chain verification failed.")
            result.value = "Unable to verify audit chain."
            result.color = ft.Colors.RED_700
        page.update()

    action_filter.on_change = render_table
    search.on_change = render_table
    render_table()
    content = ft.Column(
        [
            ft.Column(
                [
                    ft.Text("Audit Logs", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
                    ft.Text(
                        "Search protected system events and verify log integrity.",
                        size=13,
                        color=LIGHT_TEXT,
                    ),
                ],
                spacing=4,
            ),
            create_card(
                "Integrity Verification",
                ft.Row(
                    [
                        ft.Button(
                            "Verify chain",
                            on_click=verify_chain,
                            bgcolor=TABLE_HEADER_BG,
                            color=ft.Colors.WHITE,
                        ),
                        result,
                    ],
                    wrap=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding_val=16,
            ),
            create_card(
                "Filter Events",
                ft.Row([action_filter, search], wrap=True, spacing=16),
                padding_val=16,
            ),
            create_card("Recent Events", table, padding_val=0),
        ],
        spacing=18,
    )
    return create_main_layout(page, content, "/auditlogs", user_id)
