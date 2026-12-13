import logging

import flet as ft
from flet import Icons

from app.rbac import has_permission
from app.services.study_space_service import create_space, list_spaces, update_space
from app.session import current_user_id
from components import (
    BG_WHITE,
    BORDER_COLOR,
    LIGHT_TEXT,
    PRIMARY_COLOR,
    TEXT_COLOR,
)
from layouts import create_card, create_main_layout


def settings_view(page: ft.Page):
    user_id = current_user_id(page)
    dark_mode = bool(page.session.store.get("dark_mode"))
    theme_switch = ft.Ref[ft.Switch]()

    def handle_theme_toggle(e):
        enabled = bool(theme_switch.current.value)
        page.session.store.set("dark_mode", enabled)
        page.theme_mode = ft.ThemeMode.DARK if enabled else ft.ThemeMode.LIGHT
        page.update()

    page.theme_mode = ft.ThemeMode.DARK if dark_mode else ft.ThemeMode.LIGHT
    content = [
        ft.Column(
            [
                ft.Text("Settings", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
                ft.Text("Manage your appearance and study-space options.", size=13, color=LIGHT_TEXT),
            ],
            spacing=4,
        ),
        create_card(
            "Appearance",
            ft.Row(
                [
                    ft.Row(
                        [
                            ft.Icon(Icons.DARK_MODE, color=PRIMARY_COLOR),
                            ft.Text("Dark Mode", color=TEXT_COLOR),
                        ]
                    ),
                    ft.Switch(ref=theme_switch, value=dark_mode, on_change=handle_theme_toggle),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            padding_val=16,
        ),
    ]

    if has_permission(user_id, "spaces:manage"):
        name = ft.TextField(label="Space name", max_length=120)
        capacity = ft.TextField(label="Capacity", keyboard_type=ft.KeyboardType.NUMBER, width=160)
        status = ft.Dropdown(
            label="Status",
            options=[ft.dropdown.Option("Open"), ft.dropdown.Option("Maintenance")],
            value="Open",
            width=200,
        )
        location = ft.TextField(label="Location", max_length=200)
        amenities = ft.TextField(
            label="Amenities (comma-separated)",
            hint_text="Power outlets, whiteboard, quiet area",
            max_length=1000,
        )
        selector = ft.Dropdown(label="Edit existing space", options=[], visible=False)
        listing = ft.Column(spacing=0)
        selected_space_id = {"value": None}
        save_button = ft.Button("Add study space", bgcolor=PRIMARY_COLOR, color=ft.Colors.WHITE)

        def notify(message, success):
            page.show_dialog(
                ft.SnackBar(
                    ft.Text(message),
                    bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
                )
            )
            page.update()

        def reset_form(e=None):
            selected_space_id["value"] = None
            name.value = ""
            capacity.value = ""
            status.value = "Open"
            location.value = ""
            amenities.value = ""
            selector.value = None
            save_button.content = "Add study space"
            page.update()

        def select_space(e):
            if not selector.value:
                return
            item = next(
                (space for space in list_spaces(user_id) if str(space["id"]) == selector.value),
                None,
            )
            if item is None:
                notify("That study space is no longer available.", False)
                refresh_spaces()
                return
            selected_space_id["value"] = item["id"]
            name.value = item["name"]
            capacity.value = str(item["capacity"])
            status.value = item["status"]
            location.value = item["location"]
            amenities.value = item["amenities"]
            save_button.content = "Save changes"
            page.update()

        def refresh_spaces():
            try:
                spaces = list_spaces(user_id)
            except Exception:
                logging.exception("Could not load study spaces for settings.")
                listing.controls = [ft.Text("Unable to load study spaces.")]
                page.update()
                return
            selector.options = [
                ft.dropdown.Option(key=str(space["id"]), text=space["name"])
                for space in spaces
            ]
            selector.visible = bool(spaces)
            listing.controls = [
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(space["name"], weight=ft.FontWeight.W_600, color=TEXT_COLOR),
                                    ft.Text(
                                        "{} | Capacity {} | {} occupied".format(
                                            space["location"] or "Location not set",
                                            space["capacity"],
                                            space["occupancy"],
                                        ),
                                        size=12,
                                        color=LIGHT_TEXT,
                                    ),
                                ],
                                expand=True,
                                spacing=4,
                            ),
                            ft.Text(space["status"], color=PRIMARY_COLOR),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                    bgcolor=BG_WHITE if index % 2 == 0 else "#F7F4FB",
                    border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
                )
                for index, space in enumerate(spaces)
            ] or [ft.Text("No study spaces have been added yet.", color=LIGHT_TEXT)]
            page.update()

        def save_space(e):
            try:
                capacity_value = int(capacity.value or "")
            except ValueError:
                notify("Capacity must be a whole number.", False)
                return
            try:
                if selected_space_id["value"] is None:
                    create_space(
                        user_id,
                        name.value or "",
                        capacity_value,
                        status.value or "",
                        location.value or "",
                        amenities.value or "",
                    )
                    notify("Study space added.", True)
                else:
                    update_space(
                        user_id,
                        selected_space_id["value"],
                        name.value or "",
                        capacity_value,
                        status.value or "",
                        location.value or "",
                        amenities.value or "",
                    )
                    notify("Study space updated.", True)
                reset_form()
                refresh_spaces()
            except (ValueError, PermissionError) as exc:
                notify(str(exc), False)
            except Exception:
                logging.exception("Study-space update failed.")
                notify("Unable to save study space.", False)

        selector.on_change = select_space
        save_button.on_click = save_space
        content.extend(
            [
                create_card(
                    "Study Space Management",
                    ft.Column(
                        [
                            selector,
                            ft.Row([name, capacity, status], wrap=True),
                            location,
                            amenities,
                            ft.Row(
                                [
                                    save_button,
                                    ft.TextButton("Clear form", on_click=reset_form),
                                ],
                                wrap=True,
                            ),
                        ],
                        spacing=12,
                    ),
                    subtitle="Add spaces or select an existing one to update its details and status",
                ),
                create_card("Current Study Spaces", listing, padding_val=0),
            ]
        )
        refresh_spaces()

    content.append(
        ft.Text(
            "Access and account status are revalidated for every protected action.",
            color=LIGHT_TEXT,
        )
    )
    return create_main_layout(
        page, ft.Column(content, spacing=18), "/settings", user_id
    )
