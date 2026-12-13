import logging

import flet as ft
from flet import ControlState, Icons

from app.auth import login
from app.services.user_service import accept_invite, create_guest_session, register_guest
from app.session import set_session

APP_BG = "#E4D3FB"
PANEL_BG = "#FFFFFF"
PANEL_ALT_BG = "#F5F5F5"
BORDER = "#D4C5E2"
TEXT_PRIMARY = "#1F1F1F"
TEXT_SECONDARY = "#5A5A5A"
PRIMARY = "#6B4C9A"


def login_screen(page: ft.Page, is_login=True):
    def field(label, password=False, hint="", autofocus=False):
        return ft.TextField(
            label=label,
            hint_text=hint,
            password=password,
            can_reveal_password=password,
            bgcolor=PANEL_ALT_BG,
            border_color="#E0E0E0",
            color=TEXT_PRIMARY,
            label_style=ft.TextStyle(color=TEXT_SECONDARY, size=12),
            hint_style=ft.TextStyle(color=TEXT_SECONDARY, size=12),
            focused_border_color="#B8A8D8",
            cursor_color=PRIMARY,
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=14),
            border_radius=8,
            height=48,
            autofocus=autofocus,
            width=260,
        )

    username_field = field(
        "Email or Username",
        hint="Enter your username or email",
        autofocus=is_login,
    )
    password_field = field(
        "Password",
        password=True,
        hint="Enter your password",
    )
    email_field = field("Email", hint="Enter your email address")
    signup_username_field = field("Username", hint="Choose a username")
    signup_password_field = field(
        "Password",
        password=True,
        hint="Create a password",
    )
    invite_code_field = field(
        "Invitation code (optional)",
        hint="Enter a code from an administrator",
    )

    def show_snack(message: str, success=True):
        page.show_dialog(
            ft.SnackBar(
                ft.Text(message),
                bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
            )
        )
        page.update()

    def on_login(e):
        username = (username_field.value or "").strip()
        password = password_field.value or ""
        if not username or not password:
            show_snack("Please enter username and password.", False)
            return
        success, message, user_id, token = login(username, password)
        show_snack(message, success)
        if success:
            set_session(page, user_id, token)
            page.navigate("/dashboard")

    def on_signup(e):
        username = (signup_username_field.value or "").strip()
        password = signup_password_field.value or ""
        email = (email_field.value or "").strip()
        if not username or not password or not email:
            show_snack("Please fill in username, email and password.", False)
            return
        try:
            if (invite_code_field.value or "").strip():
                accept_invite(invite_code_field.value, username, password, email)
            else:
                register_guest(username, password, email)
        except ValueError as exc:
            show_snack(str(exc), False)
            return
        except Exception:
            logging.exception("Account registration failed.")
            show_snack("Unable to create account. Please try again.", False)
            return
        show_snack("Account created. You may now log in.")
        page.navigate("/login")

    def on_continue_as_guest(e):
        try:
            guest = create_guest_session()
        except Exception:
            logging.exception("Guest session creation failed.")
            show_snack("Unable to start a guest session.", False)
            return
        success, message, user_id, token = login(
            guest["username"],
            guest["password"],
        )
        if not success:
            show_snack(message, False)
            return
        set_session(page, user_id, token)
        show_snack("Guest session started.", True)
        page.navigate("/dashboard")

    def auth_button(text, on_click):
        return ft.Button(
            content=ft.Text(
                text,
                size=14,
                weight=ft.FontWeight.W_600,
                color=ft.Colors.WHITE,
            ),
            on_click=on_click,
            width=260,
            height=46,
            bgcolor=PRIMARY,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding.symmetric(horizontal=16, vertical=12),
            ),
        )

    if is_login:
        form = ft.Column(
            [
                username_field,
                password_field,
                auth_button("Log In", on_login),
                ft.OutlinedButton(
                    "Continue as Guest",
                    icon=Icons.PERSON_OUTLINE,
                    on_click=on_continue_as_guest,
                    width=260,
                    height=46,
                    style=ft.ButtonStyle(
                        color={ControlState.DEFAULT: PRIMARY},
                        shape=ft.RoundedRectangleBorder(radius=8),
                    ),
                ),
                ft.Row(
                    [
                        ft.Text("Don't have an account?", size=12, color=TEXT_SECONDARY),
                        ft.TextButton(
                            "Sign up",
                            on_click=lambda e: page.navigate("/signup"),
                            style=ft.ButtonStyle(color={ControlState.DEFAULT: PRIMARY}),
                        ),
                    ],
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            width=260,
        )
        title = "Welcome Back"
        subtitle = "Sign in to continue to your dashboard."
    else:
        form = ft.Column(
            [
                email_field,
                signup_username_field,
                signup_password_field,
                invite_code_field,
                auth_button("Sign Up", on_signup),
                ft.Row(
                    [
                        ft.Text("Already have an account?", size=12, color=TEXT_SECONDARY),
                        ft.TextButton(
                            "Go to login",
                            on_click=lambda e: page.navigate("/login"),
                            style=ft.ButtonStyle(color={ControlState.DEFAULT: PRIMARY}),
                        ),
                    ],
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            width=260,
        )
        title = "Create Account"
        subtitle = "Create a new student account to access the dashboard."

    auth_card = ft.Container(
        content=ft.Column(
            [
                ft.Icon(Icons.WORKSPACES_OUTLINED, size=38, color=PRIMARY),
                ft.Text(title, size=26, weight=ft.FontWeight.W_700, color=TEXT_PRIMARY),
                ft.Text(subtitle, size=13, color=TEXT_SECONDARY),
                ft.Container(height=8),
                form,
            ],
            spacing=8,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        width=350,
        padding=ft.Padding.symmetric(horizontal=28, vertical=28),
        bgcolor=PANEL_BG,
        border=ft.Border.all(1, BORDER),
        border_radius=ft.BorderRadius.all(16),
        shadow=ft.BoxShadow(blur_radius=15, color="#00000010"),
    )

    return ft.Container(
        content=ft.Column(
            [ft.ResponsiveRow(
                [
                    ft.Column(
                        col={"sm": 12, "md": 12, "lg": 12},
                        controls=[auth_card],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )],
            expand=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=ft.Padding.symmetric(horizontal=20, vertical=24),
        expand=True,
        bgcolor=APP_BG,
    )
