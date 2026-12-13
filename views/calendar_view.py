import logging
from datetime import date, datetime, timedelta

import flet as ft
from flet import Icons

from app.services.study_space_service import weekly_occupancy
from app.session import current_user_id
from components import BG_WHITE, BORDER_COLOR, LIGHT_TEXT, TEXT_COLOR
from layouts import create_card, create_main_layout


def _occupancy_color(occupancy, capacity):
    if occupancy <= 0:
        return "#EEF2F5"
    ratio = occupancy / capacity
    if ratio >= 1:
        return "#F8D7DA"
    if ratio >= 0.7:
        return "#FFF1C2"
    return "#DDF2E1"


def calendar_view(page: ft.Page):
    user_id = current_user_id(page)
    today = date.today()
    selected_week = {"value": today - timedelta(days=today.weekday())}
    week_label = ft.Text(size=14, weight=ft.FontWeight.W_600, color=TEXT_COLOR)
    calendar_content = ft.Column(spacing=16)

    def refresh(e=None):
        actor_id = current_user_id(page)
        if actor_id is None:
            page.navigate("/login")
            return
        try:
            data = weekly_occupancy(actor_id, selected_week["value"].isoformat())
        except ValueError as exc:
            calendar_content.controls = [ft.Text(str(exc), color=ft.Colors.RED_700)]
            page.update()
            return
        except Exception:
            logging.exception("Weekly occupancy query failed.")
            calendar_content.controls = [
                ft.Text("Unable to load weekly occupancy.", color=ft.Colors.RED_700)
            ]
            page.update()
            return

        week_start = date.fromisoformat(data["week_start"])
        week_end = week_start + timedelta(days=6)
        week_label.value = "{} - {}".format(
            week_start.strftime("%b %d, %Y"), week_end.strftime("%b %d, %Y")
        )
        cards = []
        for space in data["spaces"]:
            days = space["days"]
            header = ft.Container(
                content=ft.Row(
                    [
                        ft.Container(width=52, content=ft.Text("Hour", size=11, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)),
                        *[
                            ft.Container(
                                width=82,
                                alignment=ft.Alignment.CENTER,
                                content=ft.Text(
                                    datetime.fromisoformat(day["date"]).strftime("%a %d"),
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.Colors.WHITE,
                                    text_align=ft.TextAlign.CENTER,
                                ),
                            )
                            for day in days
                        ],
                    ],
                    spacing=2,
                ),
                padding=ft.Padding.symmetric(horizontal=8, vertical=10),
                bgcolor="#9B7CB5",
            )
            rows = [header]
            for hour in range(24):
                cells = [
                    ft.Container(
                        width=52,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Text("{:02d}:00".format(hour), size=10, color=LIGHT_TEXT),
                    )
                ]
                for day in days:
                    slot = day["slots"][hour]
                    occupancy = slot["occupancy"]
                    cells.append(
                        ft.Container(
                            width=82,
                            height=26,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=_occupancy_color(occupancy, space["capacity"]),
                            border_radius=ft.BorderRadius.all(4),
                            tooltip="{} of {} occupied".format(occupancy, space["capacity"]),
                            content=ft.Text(
                                "{}/{}".format(occupancy, space["capacity"]),
                                size=10,
                                color=TEXT_COLOR,
                            ),
                        )
                    )
                rows.append(
                    ft.Container(
                        content=ft.Row(cells, spacing=2),
                        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                        bgcolor=BG_WHITE,
                        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
                    )
                )
            cards.append(
                create_card(
                    "{} | {} | Capacity {}".format(
                        space["name"], space["status"], space["capacity"]
                    ),
                    ft.Column(rows, spacing=0, scroll=ft.ScrollMode.AUTO),
                    padding_val=0,
                    subtitle="Peak occupancy per hour; no student identities are shown",
                )
            )
        calendar_content.controls = cards or [
            create_card(
                "No study spaces",
                ft.Text("Add a study space in Settings to begin tracking occupancy."),
                padding_val=16,
            )
        ]
        page.update()

    def move_week(amount):
        selected_week["value"] += timedelta(days=7 * amount)
        refresh()

    header = ft.Column(
        [
            ft.Text("Weekly Occupancy", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
            ft.Text(
                "View peak hourly occupancy by study space. Individual sessions are not shown.",
                size=13,
                color=LIGHT_TEXT,
            ),
        ],
        spacing=4,
    )
    controls = ft.Row(
        [
            ft.IconButton(Icons.ARROW_BACK, tooltip="Previous week", on_click=lambda e: move_week(-1)),
            week_label,
            ft.IconButton(Icons.ARROW_FORWARD, tooltip="Next week", on_click=lambda e: move_week(1)),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
    )
    refresh()
    return create_main_layout(
        page,
        ft.Column([header, controls, calendar_content], spacing=18),
        "/calendar",
        user_id,
    )
