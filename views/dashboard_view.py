from datetime import datetime, timezone

import flet as ft
from flet import Icons

from app.services.dashboard_service import overview
from app.session import current_user_id
from app.rbac import has_permission
from layouts import create_card, create_main_layout

CANVAS_BG = "#E4D3FB"
PANEL_BG = "#FFFFFF"
ROW_BG = "#F9F5FD"
TEXT_PRIMARY = "#1F1F1F"
TEXT_SECONDARY = "#5A5A5A"
BORDER = "#D4C5E2"
PRIMARY = "#6B4C9A"
SUCCESS = "#4CAF50"


def _metric_card(title, value, icon, accent):
    return ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(icon, size=20, color=accent),
                        ft.Text(title, size=13, weight=ft.FontWeight.W_500, color=TEXT_SECONDARY),
                    ],
                    spacing=10,
                ),
                ft.Text(str(value), size=36, weight=ft.FontWeight.W_700, color=TEXT_PRIMARY),
            ],
            spacing=12,
        ),
        padding=ft.Padding.all(20),
        bgcolor=PANEL_BG,
        border=ft.Border.all(1, BORDER),
        border_radius=ft.BorderRadius.all(12),
        width=200,
        height=140,
    )


def dashboard_view(page: ft.Page):
    user_id = current_user_id(page)
    data = overview(user_id)
    is_admin = "admin_summary" in data
    summary = data.get("admin_summary", {})

    if is_admin:
        metrics = [
            _metric_card("Total Users", summary.get("total_users", 0), Icons.GROUPS_2_OUTLINED, SUCCESS),
            _metric_card("Active Accounts", summary.get("active_accounts", 0), Icons.PERSON_OUTLINED, PRIMARY),
            _metric_card("Active Sessions", summary.get("active_sessions", 0), Icons.TIMER_OUTLINED, PRIMARY),
            _metric_card("Study Spaces", summary.get("total_spaces", 0), Icons.MEETING_ROOM_OUTLINED, PRIMARY),
        ]
    else:
        metrics = [
            _metric_card("My Check-ins", data.get("my_checkins", 0), Icons.PERSON_OUTLINE, SUCCESS),
            _metric_card("Study Hours", "{:.1f}".format(data.get("my_hours", 0)), Icons.TIMER_OUTLINED, PRIMARY),
            _metric_card(
                "Active Sessions",
                1 if data.get("active_session") else 0,
                Icons.PLAY_CIRCLE_OUTLINE,
                PRIMARY,
            ),
        ]

    header_style = ft.TextStyle(
        size=12,
        color=TEXT_SECONDARY,
        weight=ft.FontWeight.W_600,
    )
    activity_header = ft.Container(
        content=ft.Row(
            [
                ft.Container(ft.Text("EVENT", style=header_style), width=150),
                ft.Container(ft.Text("USER", style=header_style), width=150),
                ft.Container(ft.Text("TIME", style=header_style), width=200),
                ft.Container(ft.Text("DETAILS", style=header_style), expand=True),
            ],
        ),
        padding=ft.Padding.only(left=0, right=0, bottom=10),
        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
    )

    activity_rows = []
    if is_admin:
        for index, session in enumerate(data.get("active_sessions", [])[:8]):
            row = ft.Container(
                content=ft.Row(
                    [
                        ft.Container(
                            ft.Text("Check-in", size=13, color=TEXT_PRIMARY, weight=ft.FontWeight.W_500),
                            width=150,
                        ),
                        ft.Container(ft.Text(session["username"], size=13, color=TEXT_SECONDARY), width=150),
                        ft.Container(ft.Text(session["checked_in_at"], size=12, color=TEXT_SECONDARY), width=200),
                        ft.Container(
                            ft.Text(
                                "{} - {} minute(s)".format(
                                    session.get("space_name") or "Unassigned",
                                    session["duration_minutes"],
                                ),
                                size=12,
                                color=TEXT_SECONDARY,
                            ),
                            expand=True,
                        ),
                    ],
                ),
                padding=ft.Padding.symmetric(horizontal=0, vertical=14),
                bgcolor=ROW_BG if index % 2 == 0 else PANEL_BG,
            )
            activity_rows.append(row)
    else:
        for index, recent in enumerate(data.get("recent_checkins", [])[:8]):
            row = ft.Container(
                content=ft.Row(
                    [
                        ft.Container(
                            ft.Text("Check-in", size=13, color=TEXT_PRIMARY, weight=ft.FontWeight.W_500),
                            width=150,
                        ),
                        ft.Container(ft.Text("Me", size=13, color=TEXT_SECONDARY), width=150),
                        ft.Container(ft.Text(recent["checked_in_at"], size=12, color=TEXT_SECONDARY), width=200),
                        ft.Container(
                            ft.Text(
                                recent.get("space_name") or "Legacy session",
                                size=12,
                                color=TEXT_SECONDARY,
                            ),
                            expand=True,
                        ),
                    ],
                ),
                padding=ft.Padding.symmetric(horizontal=0, vertical=14),
                bgcolor=ROW_BG if index % 2 == 0 else PANEL_BG,
            )
            activity_rows.append(row)

    activity_table = ft.Column(
        [activity_header] + (
            activity_rows
            or [
                ft.Container(
                    content=ft.Text(
                        "No recent activity found.",
                        size=13,
                        color=TEXT_SECONDARY,
                    ),
                    padding=ft.Padding.symmetric(vertical=18),
                )
            ]
        ),
        spacing=4,
        scroll=ft.ScrollMode.AUTO,
    )

    spaces = data.get("study_spaces", [])
    space_cards = []
    for space in spaces:
        open_status = space["status"] == "Open"
        available = open_status and space["occupancy"] < space["capacity"]
        status = "Open" if available else ("Maintenance" if not open_status else "Full")
        status_color = SUCCESS if available else ("#FFA500" if not open_status else "#E74C3C")
        space_cards.append(
            ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    space["name"],
                                    size=16,
                                    weight=ft.FontWeight.W_700,
                                    color=TEXT_PRIMARY,
                                    expand=True,
                                ),
                                ft.Text(status, size=12, weight=ft.FontWeight.W_600, color=status_color),
                            ],
                        ),
                        ft.Text(
                            "{} / {} occupied".format(space["occupancy"], space["capacity"]),
                            size=12,
                            color=TEXT_SECONDARY,
                        ),
                        ft.Text(space["location"] or "Location not set", size=12, color=TEXT_SECONDARY),
                    ],
                    spacing=8,
                ),
                width=260,
                padding=ft.Padding.all(16),
                bgcolor=PANEL_BG,
                border=ft.Border.all(1, BORDER),
                border_radius=ft.BorderRadius.all(12),
            )
        )

    content = ft.Container(
        content=ft.Column(
            [
                ft.Text(
                    "Admin Command Center" if is_admin else "Welcome to your dashboard",
                    size=28,
                    weight=ft.FontWeight.W_700,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    "System-wide operations and user visibility."
                    if is_admin
                    else "Your personal attendance and activity overview.",
                    size=13,
                    color=TEXT_SECONDARY,
                ),
                ft.Container(height=18),
                ft.Row(metrics, spacing=14, wrap=True),
                ft.Container(height=18),
                create_card(
                    "Study Spaces",
                    ft.Row(space_cards, spacing=14, run_spacing=14, wrap=True)
                    if space_cards
                    else ft.Text("No study spaces are configured.", color=TEXT_SECONDARY),
                    padding_val=16,
                    subtitle="Live occupancy and availability",
                ),
                ft.Container(height=18),
                create_card(
                    "Recent Activity",
                    activity_table,
                    padding_val=16,
                    subtitle="Latest 8 records",
                ),
            ],
            spacing=0,
            scroll=ft.ScrollMode.AUTO,
        ),
        bgcolor=CANVAS_BG,
        expand=True,
        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
    )
    return create_main_layout(page, content, "/dashboard", user_id)
