import flet as ft
from flet import Icons

PRIMARY_COLOR = "#6B4C9A"
SECONDARY_COLOR = "#8D72B4"
ACCENT_COLOR = "#E4D3FB"
TEXT_COLOR = "#1F1F1F"
LIGHT_TEXT = "#5A5A5A"
BG_WHITE = "#FFFFFF"
BG_LIGHT = "#E4D3FB"
BG_TINT = "#F9F5FD"
BORDER_COLOR = "#D4C5E2"
SUCCESS_COLOR = "#4CAF50"
WARNING_COLOR = "#FFA500"
DANGER_COLOR = "#E74C3C"
TABLE_HEADER_BG = "#F9F5FD"
TABLE_BORDER_COLOR = "#D4C5E2"
ADMIN_ROLE_COLOR = "#E74C3C"
USER_ROLE_COLOR = "#4CAF50"

SPACING_SM = 8
SPACING_MD = 12
SPACING_LG = 16
SPACING_XL = 24


def create_text_field(label: str, password=False, hint_text="", width=None, required=False):
    label_text = "{}{}".format(label, " *" if required else "")
    return ft.Column(
        spacing=6,
        controls=[
            ft.Text(label_text, weight=ft.FontWeight.W_600, size=13, color=LIGHT_TEXT),
            ft.TextField(
                hint_text=hint_text,
                border=ft.InputBorder.OUTLINE,
                text_style=ft.TextStyle(size=13, color=TEXT_COLOR),
                hint_style=ft.TextStyle(size=13, color=LIGHT_TEXT),
                content_padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                password=password,
                can_reveal_password=password,
                cursor_color=PRIMARY_COLOR,
                bgcolor=BG_WHITE,
                border_color=BORDER_COLOR,
                focused_border_color=PRIMARY_COLOR,
                border_radius=10,
                width=width,
            ),
        ],
        width=width,
    )


def create_button(
    text: str,
    on_click=None,
    is_primary=True,
    width=None,
    height=44,
    icon=None,
):
    content = ft.Row(
        [
            ft.Icon(icon, size=18, color=ft.Colors.WHITE if is_primary else PRIMARY_COLOR)
            if icon
            else ft.Container(),
            ft.Text(
                text,
                size=13,
                weight=ft.FontWeight.W_600,
                color=ft.Colors.WHITE if is_primary else PRIMARY_COLOR,
            ),
        ],
        spacing=8,
        alignment=ft.MainAxisAlignment.CENTER,
    )
    return ft.Container(
        content=content,
        padding=ft.Padding.symmetric(horizontal=18, vertical=10),
        alignment=ft.Alignment.CENTER,
        bgcolor=PRIMARY_COLOR if is_primary else BG_WHITE,
        border_radius=ft.BorderRadius.all(10),
        on_click=on_click,
        ink=True,
        width=width,
        height=height,
        border=ft.Border.all(1, PRIMARY_COLOR) if not is_primary else None,
        shadow=ft.BoxShadow(
            spread_radius=0,
            blur_radius=10,
            color=ft.Colors.with_opacity(0.16, PRIMARY_COLOR),
            offset=ft.Offset(0, 3),
        )
        if is_primary
        else None,
    )


def create_admin_button(text: str, is_primary=True, on_click=None, icon=None):
    return create_button(text, on_click, is_primary, width=200, height=44, icon=icon)


def create_info_card(
    title: str,
    value: str,
    icon=None,
    color_start=None,
    color_end=None,
):
    accent = color_start or PRIMARY_COLOR
    end = color_end or SECONDARY_COLOR
    return ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(icon, size=20, color=accent)
                        if icon
                        else ft.Icon(Icons.DASHBOARD_OUTLINED, size=20, color=accent),
                        ft.Text(title, size=12, color=LIGHT_TEXT, weight=ft.FontWeight.W_600),
                    ],
                    spacing=8,
                ),
                ft.Text(value, size=34, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
            ],
            spacing=12,
        ),
        width=220,
        height=140,
        padding=ft.Padding.all(20),
        bgcolor=BG_WHITE,
        border=ft.Border.all(1, BORDER_COLOR),
        border_radius=ft.BorderRadius.all(12),
        shadow=ft.BoxShadow(
            spread_radius=0,
            blur_radius=12,
            color=ft.Colors.with_opacity(0.08, ft.Colors.BLACK),
            offset=ft.Offset(0, 5),
        ),
    )


def create_dropdown(
    label: str,
    options: list,
    value: str = None,
    width=None,
    required=False,
    on_change=None,
):
    return ft.Column(
        spacing=6,
        controls=[
            ft.Text(
                "{}{}".format(label, " *" if required else ""),
                weight=ft.FontWeight.W_600,
                size=13,
                color=LIGHT_TEXT,
            ),
            ft.Dropdown(
                options=[ft.dropdown.Option(option) for option in options],
                value=value if value is not None else (options[0] if options else None),
                on_change=on_change,
                text_size=13,
                bgcolor=BG_WHITE,
                border_color=BORDER_COLOR,
                focused_border_color=PRIMARY_COLOR,
                border_radius=10,
                width=width,
            ),
        ],
        width=width,
    )


def create_table_row(cells: list, is_header=False, widths=None):
    controls = []
    for index, cell in enumerate(cells):
        width = widths[index] if widths and index < len(widths) else None
        controls.append(
            ft.Container(
                content=ft.Text(
                    str(cell),
                    weight=ft.FontWeight.W_600 if is_header else ft.FontWeight.NORMAL,
                    size=12,
                    color=LIGHT_TEXT if is_header else TEXT_COLOR,
                ),
                width=width,
                padding=ft.Padding.symmetric(horizontal=12, vertical=12),
            )
        )
    return ft.Container(
        content=ft.Row(controls, spacing=0),
        bgcolor=TABLE_HEADER_BG if is_header else BG_WHITE,
        border=ft.Border.only(bottom=ft.BorderSide(1, TABLE_BORDER_COLOR)),
        border_radius=ft.BorderRadius.only(
            top_left=8 if is_header else 0,
            top_right=8 if is_header else 0,
        ),
    )


def create_section_title(title: str, subtitle: str = None):
    controls = [
        ft.Text(title, size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
    ]
    if subtitle:
        controls.append(ft.Text(subtitle, size=13, color=LIGHT_TEXT))
    return ft.Column(controls, spacing=4)


def create_badge(
    text: str,
    color: str = PRIMARY_COLOR,
    text_color: str = ft.Colors.WHITE,
):
    return ft.Container(
        content=ft.Text(text, size=11, weight=ft.FontWeight.W_600, color=text_color),
        padding=ft.Padding.symmetric(horizontal=12, vertical=6),
        bgcolor=color,
        border_radius=ft.BorderRadius.all(20),
    )


def create_divider(height: int = 1, color: str = BORDER_COLOR):
    return ft.Container(height=height, bgcolor=color)


def create_action_button(
    label: str,
    icon: str = None,
    on_click=None,
    color: str = PRIMARY_COLOR,
):
    controls = []
    if icon:
        controls.append(ft.Icon(icon, size=18, color=ft.Colors.WHITE))
    controls.append(
        ft.Text(label, size=12, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
    )
    return ft.Button(
        content=ft.Row(controls, spacing=8),
        bgcolor=color,
        style=ft.ButtonStyle(
            padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            shape=ft.RoundedRectangleBorder(radius=10),
        ),
        on_click=on_click,
    )
