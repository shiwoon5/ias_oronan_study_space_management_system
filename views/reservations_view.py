import logging
from datetime import datetime

import flet as ft

from app.services.reservation_service import cancel, create, list_reservations
from app.rbac import has_permission
from app.session import current_user_id
from components import BG_WHITE, BORDER_COLOR, LIGHT_TEXT, PRIMARY_COLOR, TEXT_COLOR
from layouts import create_card, create_main_layout


def reservations_view(page: ft.Page):
    user_id = current_user_id(page)
    room = ft.TextField(
        label="Study space",
        hint_text="Example: Main Library Hall",
        max_length=120,
    )
    today = datetime.now().date()
    start_date = ft.TextField(
        label="Date",
        value=today.isoformat(),
        hint_text="YYYY-MM-DD",
        width=180,
    )
    time_options = [
        datetime.strptime(
            "{:02d}:{:02d}".format(hour, minute),
            "%H:%M",
        ).strftime("%I:%M %p")
        for hour in range(24)
        for minute in (0, 30)
    ]
    start_time = ft.Dropdown(
        label="Start time",
        options=[ft.dropdown.Option(value) for value in time_options],
        value="09:00 AM",
        width=160,
    )
    end_time = ft.Dropdown(
        label="End time",
        options=[ft.dropdown.Option(value) for value in time_options],
        value="10:00 AM",
        width=160,
    )
    listing = ft.Column()

    def format_datetime(value):
        try:
            return datetime.fromisoformat(value).strftime("%b %d, %Y at %I:%M %p")
        except (TypeError, ValueError):
            return str(value)

    def combine_datetime(date_value, time_value):
        date_text = (date_value or "").strip()
        time_text = (time_value or "").strip()
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Enter the date as YYYY-MM-DD, for example 2026-12-20.")
        if not time_text:
            raise ValueError("Choose both a start time and an end time.")
        try:
            time_object = datetime.strptime(time_text, "%I:%M %p")
        except ValueError:
            raise ValueError("Choose a valid time.")
        return "{}T{:02d}:{:02d}:00".format(
            date_text,
            time_object.hour,
            time_object.minute,
        )

    def notify(message, success):
        page.show_dialog(ft.SnackBar(
            ft.Text(message),
            bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
        ))
        page.update()

    def refresh():
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            all_users = has_permission(active_actor, "reservations:read_all")
            rows = list_reservations(active_actor, all_users=all_users)
            listing.controls = [
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(row["room"], weight=ft.FontWeight.W_600, color=TEXT_COLOR),
                                    ft.Text(
                                        "{} to {}".format(
                                            format_datetime(row["starts_at"]),
                                            format_datetime(row["ends_at"]),
                                        ),
                                        size=12,
                                        color=LIGHT_TEXT,
                                    ),
                                ],
                                expand=True,
                                spacing=4,
                            ),
                            ft.Text(row["status"].title(), size=12, color=PRIMARY_COLOR),
                            ft.TextButton(
                                "Cancel",
                                disabled=row["status"] != "active",
                                on_click=lambda e, reservation_id=row["id"]: cancel_reservation(reservation_id),
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                    bgcolor=BG_WHITE if index % 2 == 0 else "#F7F4FB",
                    border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
                )
                for index, row in enumerate(rows)
            ] or [ft.Text("No reservations yet.", color=LIGHT_TEXT)]
        except Exception:
            logging.exception("Reservation query failed.")
            listing.controls = [ft.Text("Unable to load reservations.")]
        page.update()

    def create_reservation(e):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            starts_at = combine_datetime(start_date.value, start_time.value)
            ends_at = combine_datetime(start_date.value, end_time.value)
            create(active_actor, room.value or "", starts_at, ends_at)
            notify("Reservation created.", True)
            refresh()
        except (ValueError, PermissionError) as exc:
            notify(str(exc), False)
        except Exception:
            logging.exception("Reservation creation failed.")
            notify("Unable to create reservation.", False)

    def cancel_reservation(reservation_id):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            cancel(active_actor, reservation_id)
            notify("Reservation cancelled.", True)
            refresh()
        except Exception:
            logging.exception("Reservation cancellation failed.")
            notify("Unable to cancel reservation.", False)

    content = ft.Column(
        [
            ft.Column(
                [
                    ft.Text("Reservations", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
                    ft.Text("Book a space and manage your upcoming reservations.", size=13, color=LIGHT_TEXT),
                ],
                spacing=4,
            ),
            create_card(
                "New Reservation",
                ft.Column(
                    [
                        room,
                        ft.Row(
                            [start_date, start_time, end_time],
                            wrap=True,
                            spacing=12,
                        ),
                        ft.Button(
                            "Reserve",
                            on_click=create_reservation,
                            bgcolor=PRIMARY_COLOR,
                            color=ft.Colors.WHITE,
                        ),
                    ],
                    spacing=12,
                ),
                subtitle="Choose the date and a simple start/end time",
            ),
            create_card("Your Reservations", listing, padding_val=0),
        ],
        spacing=18,
    )
    refresh()
    return create_main_layout(page, content, "/reservations", user_id)
