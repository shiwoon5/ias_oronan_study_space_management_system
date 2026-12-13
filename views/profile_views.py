import logging

import flet as ft

from app.auth import logout
from app.services.user_service import get_profile, reset_password, update_profile
from app.session import clear_session, current_user_id
from components import (
    PRIMARY_COLOR,
    TEXT_COLOR,
    LIGHT_TEXT,
    BG_WHITE,
    BORDER_COLOR,
)
from layouts import create_card, create_main_layout


def profile_view(page: ft.Page, is_admin_view=False):
    user_id = current_user_id(page)
    profile = get_profile(user_id)
    field_style = {
        "filled": True,
        "fill_color": BG_WHITE,
        "border": ft.InputBorder.OUTLINE,
        "border_color": BORDER_COLOR,
        "content_padding": ft.Padding.symmetric(horizontal=14, vertical=10),
        "text_style": ft.TextStyle(size=13, color=TEXT_COLOR),
    }
    username = ft.TextField(label="Username", value=profile["username"], **field_style)
    email = ft.TextField(label="Email", value=profile["email"], **field_style)
    student_id = ft.TextField(
        label="Student ID",
        value=profile["student_id"],
        max_length=80,
        **field_style,
    )
    department = ft.TextField(
        label="Department",
        value=profile["department"],
        max_length=120,
        **field_style,
    )
    phone = ft.TextField(
        label="Phone",
        value=profile["phone"],
        max_length=40,
        **field_style,
    )
    bio = ft.TextField(
        label="Bio",
        value=profile["bio"],
        max_length=500,
        multiline=True,
        min_lines=3,
        max_lines=5,
        **field_style,
    )
    current_password = ft.TextField(
        label="Current password",
        password=True,
        can_reveal_password=True,
        **field_style,
    )
    new_password = ft.TextField(
        label="New password",
        password=True,
        can_reveal_password=True,
        **field_style,
    )

    def notify(message, success):
        page.show_dialog(ft.SnackBar(
            ft.Text(message),
            bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
        ))
        page.update()

    def save_profile(e):
        actor_id = current_user_id(page)
        if actor_id is None:
            page.navigate("/login")
            return
        try:
            update_profile(
                actor_id,
                username.value or "",
                email.value or "",
                student_id.value or "",
                department.value or "",
                phone.value or "",
                bio.value or "",
            )
            notify("Profile updated.", True)
        except Exception:
            logging.exception("Profile update failed.")
            notify("Unable to update profile.", False)

    def change_password(e):
        actor_id = current_user_id(page)
        if actor_id is None:
            page.navigate("/login")
            return
        try:
            reset_password(actor_id, actor_id, new_password.value or "", current_password.value or "")
            current_password.value = ""
            new_password.value = ""
            notify("Password changed. Please sign in again.", True)
            on_logout(None)
        except ValueError as exc:
            notify(str(exc), False)
        except Exception:
            logging.exception("Password change failed.")
            notify("Unable to change password.", False)

    def on_logout(e):
        token = page.session.store.get("token")
        if token:
            logout(token)
        clear_session(page)
        page.navigate("/login")

    content = ft.Column(
        [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text("My Profile", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
                            ft.Text("Manage your account details and password.", size=13, color=LIGHT_TEXT),
                        ],
                        spacing=4,
                    ),
                    ft.Container(expand=True),
                    ft.Container(
                        content=ft.Text(
                            (profile["roles"] or "No role").replace("Member", "Student"),
                            size=12,
                            weight=ft.FontWeight.W_600,
                            color=ft.Colors.WHITE,
                        ),
                        padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                        bgcolor=PRIMARY_COLOR,
                        border_radius=ft.BorderRadius.all(18),
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            create_card(
                "Basic Information",
                ft.Column(
                    [
                        username,
                        email,
                        ft.Row([student_id, department], wrap=True),
                        ft.Row([phone], wrap=True),
                        bio,
                        ft.Button(
                            "Save profile",
                            on_click=save_profile,
                            bgcolor=PRIMARY_COLOR,
                            color=ft.Colors.WHITE,
                        ),
                    ],
                    spacing=14,
                ),
                subtitle="Update your username and email address",
            ),
            create_card(
                "Change Password",
                ft.Column(
                    [
                        current_password,
                        new_password,
                        ft.Button(
                            "Change password",
                            on_click=change_password,
                            bgcolor=PRIMARY_COLOR,
                            color=ft.Colors.WHITE,
                        ),
                    ],
                    spacing=14,
                ),
                subtitle="Confirm your current password before choosing a new one",
            ),
            ft.OutlinedButton("Sign out", on_click=on_logout),
        ],
        spacing=18,
    )
    return create_main_layout(page, content, "/profile", user_id)
