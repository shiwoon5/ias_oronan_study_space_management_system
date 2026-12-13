import flet as ft
from flet import Icons


def start_screen(page: ft.Page):
    app_bg = "#E4D3FB"
    panel_bg = "#FFFFFF"
    border = "#D4C5E2"
    text_primary = "#1F1F1F"
    text_secondary = "#5A5A5A"
    accent = "#6B4C9A"
    success = "#4CAF50"

    logo_block = ft.Container(
        content=ft.Image(
            src="logo.png",
            width=280,
            height=280,
            fit=ft.BoxFit.CONTAIN,
            error_content=ft.Icon(Icons.HOME, size=120, color=accent),
        ),
        width=280,
        height=280,
        border_radius=ft.BorderRadius.all(16),
        bgcolor=panel_bg,
    )

    headline = ft.Text(
        "Study Space Secured",
        size=36,
        weight=ft.FontWeight.W_700,
        color=text_primary,
    )
    subline = ft.Text(
        "A clean attendance and monitoring workspace for students and administrators.",
        size=14,
        color=text_secondary,
    )
    bullets = ft.Column(
        [
            ft.Row(
                [
                    ft.Icon(Icons.CHECK_CIRCLE, size=16, color=success),
                    ft.Text("Role-based dashboard views", size=13, color=text_secondary),
                ],
                spacing=8,
            ),
            ft.Row(
                [
                    ft.Icon(Icons.CHECK_CIRCLE, size=16, color=success),
                    ft.Text("Fast check-in and attendance tracking", size=13, color=text_secondary),
                ],
                spacing=8,
            ),
            ft.Row(
                [
                    ft.Icon(Icons.CHECK_CIRCLE, size=16, color=success),
                    ft.Text("Clear audit and user management tools", size=13, color=text_secondary),
                ],
                spacing=8,
            ),
        ],
        spacing=10,
    )
    start_button = ft.Button(
        content=ft.Text(
            "Launch Now",
            size=14,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.WHITE,
        ),
        on_click=lambda e: page.navigate("/login"),
        bgcolor=accent,
        style=ft.ButtonStyle(
            padding=ft.Padding.symmetric(horizontal=32, vertical=14),
            shape=ft.RoundedRectangleBorder(radius=8),
        ),
        height=44,
    )

    body = ft.Row(
        [
            ft.Column(
                [
                    headline,
                    subline,
                    ft.Container(height=10),
                    bullets,
                    ft.Container(height=14),
                    start_button,
                ],
                spacing=4,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.START,
                expand=True,
            ),
            ft.Container(width=30),
            logo_block,
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
    )

    surface = ft.Container(
        content=body,
        padding=ft.Padding.symmetric(horizontal=40, vertical=32),
        border_radius=ft.BorderRadius.all(20),
        bgcolor=panel_bg,
        border=ft.Border.all(1, border),
        width=750,
        height=400,
        shadow=ft.BoxShadow(blur_radius=20, color="#00000015"),
    )
    return ft.Container(
        content=ft.Row([surface], alignment=ft.MainAxisAlignment.CENTER),
        expand=True,
        bgcolor=app_bg,
        padding=ft.Padding.symmetric(horizontal=24, vertical=24),
    )
