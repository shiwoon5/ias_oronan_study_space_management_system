import flet as ft
from flet import Icons

from app.services.checkin_service import check_in, check_out, current_status, list_checkins
from app.services.study_space_service import list_spaces
from app.session import current_user_id
from layouts import create_card, create_main_layout

CANVAS_BG = "#E4D3FB"
PANEL_BG = "#FFFFFF"
ROW_BG = "#F9F5FD"
TEXT_PRIMARY = "#1F1F1F"
TEXT_SECONDARY = "#5A5A5A"
BORDER = "#D4C5E2"
PRIMARY = "#6B4C9A"
SUCCESS = "#4CAF50"
ERROR = "#E74C3C"


def check_in_out_view(page: ft.Page):
    user_id = current_user_id(page)
    status_text = ft.Text("", size=28, weight=ft.FontWeight.W_700, color=TEXT_PRIMARY)
    sub_text = ft.Text("", size=13, color=TEXT_SECONDARY)
    status_icon = ft.Icon(Icons.CHECK_CIRCLE_OUTLINE, size=42, color=SUCCESS)
    action_loading = ft.ProgressRing(
        width=20,
        height=20,
        stroke_width=2,
        color=PRIMARY,
        visible=False,
    )
    action_button = ft.Button(
        content=ft.Text("", size=13, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
        color=ft.Colors.WHITE,
        bgcolor=SUCCESS,
        width=170,
        height=44,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
    )
    space_selector = ft.Dropdown(
        label="Study space",
        hint_text="Choose an open space",
        options=[],
        width=420,
        bgcolor=PANEL_BG,
        border_color=BORDER,
        focused_border_color=PRIMARY,
    )
    history_list = ft.Column(spacing=8)

    def show_message(message, success=True):
        page.show_dialog(
            ft.SnackBar(
                ft.Text(message),
                bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
            )
        )
        page.update()

    def refresh(e=None):
        actor_id = current_user_id(page)
        if actor_id is None:
            page.navigate("/login")
            return

        status = current_status(actor_id)
        checked_in = status is not None
        status_text.value = "Checked In" if checked_in else "Checked Out"
        sub_text.value = (
            "Since {}".format(status["checked_in_at"])
            if checked_in
            else "You are currently inactive."
        )
        status_icon.color = SUCCESS if checked_in else ERROR

        action_button.content = ft.Text(
            "Check Out" if checked_in else "Check In",
            size=13,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.WHITE,
        )
        action_button.bgcolor = ERROR if checked_in else SUCCESS

        spaces = list_spaces(actor_id)
        available_spaces = [
            space
            for space in spaces
            if space["status"] == "Open" and space["occupancy"] < space["capacity"]
        ]
        previous = space_selector.value
        space_selector.options = [
            ft.dropdown.Option(
                key=str(space["id"]),
                text="{} - {} available".format(
                    space["name"],
                    space["capacity"] - space["occupancy"],
                ),
            )
            for space in available_spaces
        ]
        available_ids = {str(space["id"]) for space in available_spaces}
        if previous not in available_ids:
            space_selector.value = None
        space_selector.visible = not checked_in
        action_button.disabled = not checked_in and not available_spaces

        rows = [
            ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(
                            Icons.CIRCLE,
                            size=10,
                            color=SUCCESS
                            if row["checked_out_at"] is None
                            else TEXT_SECONDARY,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    row.get("space_name") or "Legacy session",
                                    color=TEXT_PRIMARY,
                                    weight=ft.FontWeight.W_600,
                                    size=13,
                                ),
                                ft.Text(
                                    "{} - {}".format(
                                        row["checked_in_at"],
                                        row["checked_out_at"] or "Active",
                                    ),
                                    color=TEXT_SECONDARY,
                                    size=12,
                                ),
                            ],
                            spacing=2,
                        ),
                        ft.Container(expand=True),
                        ft.Text(
                            "Active" if row["checked_out_at"] is None else "Completed",
                            color=TEXT_SECONDARY,
                            size=12,
                        ),
                    ]
                ),
                padding=ft.Padding.all(14),
                bgcolor=ROW_BG,
                border=ft.Border.all(1, BORDER),
                border_radius=ft.BorderRadius.all(10),
            )
            for row in list_checkins(actor_id, limit=20)
        ]
        history_list.controls = rows or [
            ft.Container(
                content=ft.Text(
                    "No recent check-in activity.",
                    size=13,
                    color=TEXT_SECONDARY,
                ),
                padding=ft.Padding.all(16),
            )
        ]
        page.update()

    def do_action(e):
        actor_id = current_user_id(page)
        if actor_id is None:
            page.navigate("/login")
            return
        action_button.disabled = True
        action_loading.visible = True
        page.update()
        try:
            if current_status(actor_id):
                check_out(actor_id)
            else:
                selected_space = int(space_selector.value) if space_selector.value else None
                check_in(actor_id, selected_space)
            refresh()
        except (ValueError, PermissionError) as exc:
            show_message(str(exc), False)
        finally:
            action_loading.visible = False
            action_button.disabled = False
            page.update()

    action_button.on_click = do_action
    refresh()

    status_card = ft.Container(
        content=ft.Row(
            [
                status_icon,
                ft.Container(width=16),
                ft.Column(
                    [status_text, sub_text, space_selector],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=4,
                    expand=True,
                ),
                action_loading,
                action_button,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.all(18),
        bgcolor=PANEL_BG,
        border=ft.Border.all(1, BORDER),
        border_radius=ft.BorderRadius.all(14),
    )

    content = ft.Container(
        content=ft.Column(
            [
                ft.Text(
                    "Check In / Out",
                    size=28,
                    weight=ft.FontWeight.W_700,
                    color=TEXT_PRIMARY,
                ),
                ft.Text(
                    "Track your attendance status and review recent records.",
                    size=13,
                    color=TEXT_SECONDARY,
                ),
                ft.Container(height=18),
                status_card,
                ft.Container(height=24),
                create_card(
                    "Recent History",
                    history_list,
                    padding_val=12,
                ),
            ],
            spacing=0,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
        expand=True,
        bgcolor=CANVAS_BG,
    )
    return create_main_layout(page, content, "/checkinout", user_id)
