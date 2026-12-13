import logging

import flet as ft
from flet import Icons

from app.services.user_service import (
    assign_role,
    deactivate_user,
    create_invite,
    list_users,
    list_invites,
    lock_user,
    reactivate_user,
    revoke_invite,
    reset_password,
    revoke_role,
)
from app.session import current_user_id
from app.crypto import mask_email
from components import (
    BG_WHITE,
    BORDER_COLOR,
    LIGHT_TEXT,
    TABLE_HEADER_BG,
    TEXT_COLOR,
)
from layouts import create_card, create_main_layout


def users_view(page: ft.Page):
    actor_id = current_user_id(page)

    def role_option(role):
        label = "Student" if role == "Member" else role
        return ft.dropdown.Option(key=role, text=label)

    role_filter = ft.Dropdown(
        label="Role",
        options=[
            ft.dropdown.Option("All Roles"),
            role_option("Guest"),
            role_option("Member"),
            role_option("Admin"),
            role_option("Auditor"),
        ],
        value="All Roles",
        width=180,
    )
    status_filter = ft.Dropdown(
        label="Status",
        options=[ft.dropdown.Option(value) for value in ("All Status", "Active", "Inactive")],
        value="All Status",
        width=180,
    )
    search = ft.TextField(label="Username or e-mail", width=250)
    table = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO)
    reauth = ft.TextField(label="Your current password", password=True, can_reveal_password=True)
    new_password = ft.TextField(
        label="New password",
        password=True,
        can_reveal_password=True,
        visible=False,
    )
    pending = {"action": None}
    pending_invites = ft.Column(spacing=0)
    invite_email = ft.TextField(label="Email (optional)", max_length=254)
    invite_role = ft.Dropdown(
        label="Role",
        options=[role_option(value) for value in ("Guest", "Member", "Admin", "Auditor")],
        value="Member",
    )
    invite_reauth = ft.TextField(
        label="Your current password",
        password=True,
        can_reveal_password=True,
    )
    invite_code_result = ft.TextField(
        label="One-time invitation code",
        read_only=True,
        visible=False,
        multiline=True,
    )

    def notify(message, success=False):
        page.show_dialog(ft.SnackBar(
            ft.Text(message),
            bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
        ))
        page.update()

    def perform(action, *args):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            action(active_actor, *args)
            notify("User record updated.", True)
            refresh()
        except ValueError as exc:
            notify(str(exc))
        except PermissionError:
            notify("Permission denied or re-authentication failed.")
        except Exception:
            logging.exception("User administration action failed.")
            notify("Unable to update user record.")

    def close_dialog(e=None):
        page.pop_dialog()
        page.update()

    def confirm_sensitive(e):
        action = pending["action"]
        password = reauth.value or ""
        replacement = new_password.value or ""
        close_dialog()
        reauth.value = ""
        new_password.value = ""
        if action:
            action(password, replacement)

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Confirm sensitive action"),
        content=ft.Column([reauth, new_password], tight=True),
        actions=[
            ft.TextButton("Cancel", on_click=close_dialog),
            ft.TextButton("Continue", on_click=confirm_sensitive),
        ],
    )
    invite_dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Invite a user"),
        content=ft.Column(
            [invite_email, invite_role, invite_reauth, invite_code_result],
            tight=True,
            width=420,
        ),
        actions=[
            ft.TextButton("Close", on_click=close_dialog),
            ft.TextButton("Create invite", on_click=None),
        ],
    )

    def request_sensitive(action, password_reset=False):
        pending["action"] = action
        new_password.visible = password_reset
        page.show_dialog(dialog)

    def create_invitation(e):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            invitation = create_invite(
                active_actor,
                invite_email.value or "",
                invite_role.value or "Member",
                invite_reauth.value or "",
            )
        except ValueError as exc:
            notify(str(exc))
            return
        except PermissionError:
            notify("Permission denied or re-authentication failed.")
            return
        except Exception:
            logging.exception("Could not create user invitation.")
            notify("Unable to create invitation.")
            return
        invite_code_result.value = invitation["code"]
        invite_code_result.visible = True
        invite_reauth.visible = False
        invite_email.visible = False
        invite_role.visible = False
        invite_dialog.title = ft.Text("Invitation code created")
        invite_dialog.actions = [
            ft.TextButton("Done", on_click=close_dialog)
        ]
        page.show_dialog(invite_dialog)
        refresh()

    invite_dialog.actions[1].on_click = create_invitation

    def open_invite_dialog(e):
        invite_email.value = ""
        invite_role.value = "Member"
        invite_reauth.value = ""
        invite_reauth.visible = True
        invite_email.visible = True
        invite_role.visible = True
        invite_code_result.value = ""
        invite_code_result.visible = False
        invite_dialog.title = ft.Text("Invite a user")
        invite_dialog.actions = [
            ft.TextButton("Close", on_click=close_dialog),
            ft.TextButton("Create invite", on_click=create_invitation),
        ]
        page.show_dialog(invite_dialog)

    def refresh(e=None):
        active_actor = current_user_id(page)
        if active_actor is None:
            page.navigate("/login")
            return
        try:
            users = list_users(
                active_actor,
                role=role_filter.value,
                status=status_filter.value,
                query=search.value,
            )
        except Exception:
            logging.exception("Could not load user administration data.")
            table.controls = [ft.Text("Unable to load users.")]
            page.update()
            return

        rendered_rows = []
        for index, user in enumerate(users):
            current_roles = [
                role
                for role in (user["roles"] or "").split(", ")
                if role
            ]
            role_select = ft.Dropdown(
                options=[
                    role_option(value)
                    for value in ("Guest", "Member", "Admin", "Auditor")
                ],
                value=current_roles[0] if current_roles else "Guest",
                width=110,
            )
            target_id = user["id"]
            active = bool(user["active"])
            locked = bool(user["locked_until"])
            role_names = [
                "Student" if role == "Member" else role
                for role in current_roles
                if role
            ]
            rendered_rows.append(ft.Container(
                content=ft.Row([
                    ft.Column(
                        [
                            ft.Text(user["username"], weight=ft.FontWeight.W_600),
                            ft.Text(mask_email(user["email"]), size=11, color=LIGHT_TEXT),
                        ],
                        width=190,
                        spacing=3,
                    ),
                    ft.Text(user["department"] or "-", width=140),
                    ft.Text(", ".join(role_names) or "No role", width=100),
                    ft.Text("Active" if active else "Inactive", width=80),
                    ft.Text(user["created_at"][:10], width=110, size=12, color=LIGHT_TEXT),
                    ft.IconButton(
                        Icons.LOCK_OUTLINE if active else Icons.LOCK_OPEN,
                        tooltip="Deactivate" if active else "Reactivate",
                        on_click=lambda e, uid=target_id, is_active=active:
                            request_sensitive(
                                lambda pw, unused: perform(
                                    deactivate_user if is_active else reactivate_user,
                                    uid,
                                    pw,
                                )
                            ),
                    ),
                    ft.IconButton(
                        Icons.WARNING_AMBER,
                        tooltip="Lock / unlock",
                        on_click=lambda e, uid=target_id, is_locked=locked:
                            request_sensitive(
                                lambda pw, unused: perform(lock_user, uid, not is_locked, pw)
                            ),
                    ),
                    role_select,
                    ft.TextButton(
                        "Assign",
                        on_click=lambda e, uid=target_id, selector=role_select:
                            request_sensitive(
                                lambda pw, unused: perform(assign_role, uid, selector.value, pw)
                            ),
                    ),
                    ft.TextButton(
                        "Revoke",
                        on_click=lambda e, uid=target_id, selector=role_select:
                            request_sensitive(
                                lambda pw, unused: perform(revoke_role, uid, selector.value, pw)
                            ),
                    ),
                    ft.TextButton(
                        "Reset password",
                        on_click=lambda e, uid=target_id:
                            request_sensitive(
                                lambda pw, replacement: perform(
                                    reset_password, uid, replacement, pw
                                ),
                                password_reset=True,
                            ),
                    ),
                ], scroll=ft.ScrollMode.AUTO),
                padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                bgcolor=BG_WHITE if index % 2 == 0 else "#F7F4FB",
                border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
            ))
        header = ft.Container(
            content=ft.Row(
                [
                    ft.Text("Account", width=190, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Department", width=140, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Roles", width=100, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Status", width=80, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Joined", width=110, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                    ft.Text("Actions", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD, size=12),
                ],
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            bgcolor=TABLE_HEADER_BG,
        )
        table.controls = [header, *rendered_rows] if rendered_rows else [
            header,
            ft.Container(
                content=ft.Text("No users found.", color=LIGHT_TEXT),
                padding=ft.Padding.all(20),
                bgcolor=BG_WHITE,
            ),
        ]
        try:
            invites = list_invites(active_actor)
            pending_invites.controls = [
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Text(mask_email(invite["email"]) or "Open invitation", expand=True),
                            ft.Text(
                                "Student" if invite["role"] == "Member" else invite["role"],
                                width=90,
                            ),
                            ft.Text(invite["expires_at"][:10], width=100, size=12),
                            ft.TextButton(
                                "Revoke",
                                on_click=lambda e, invite_id=invite["id"]:
                                    request_sensitive(
                                        lambda pw, unused: perform(
                                            revoke_invite, invite_id, pw
                                        )
                                    ),
                            ),
                        ]
                    ),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                    bgcolor=BG_WHITE,
                    border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
                )
                for invite in invites
            ] or [ft.Text("No pending invitations.", color=LIGHT_TEXT)]
        except Exception:
            logging.exception("Could not load pending invitations.")
            pending_invites.controls = [ft.Text("Unable to load pending invitations.")]
        page.update()

    role_filter.on_change = refresh
    status_filter.on_change = refresh
    search.on_change = refresh
    content = ft.Column(
        [
            ft.Column(
                [
                    ft.Text("User Management", size=26, weight=ft.FontWeight.BOLD, color=TEXT_COLOR),
                    ft.Text("Search accounts and manage access securely.", size=13, color=LIGHT_TEXT),
                ],
                spacing=4,
            ),
            ft.Row(
                [
                    ft.Container(expand=True),
                    ft.Button(
                        "Invite User",
                        icon=Icons.PERSON_ADD,
                        bgcolor=TABLE_HEADER_BG,
                        color=ft.Colors.WHITE,
                        on_click=open_invite_dialog,
                    ),
                ]
            ),
            create_card(
                "Filters",
                ft.Row(
                    [
                        role_filter,
                        status_filter,
                        search,
                        ft.IconButton(Icons.REFRESH, on_click=refresh, tooltip="Refresh"),
                    ],
                    wrap=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding_val=16,
            ),
            create_card("Accounts", table, padding_val=0),
            create_card("Pending Invitations", pending_invites, padding_val=0),
        ],
        spacing=18,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )
    refresh()
    return create_main_layout(page, content, "/users", actor_id)
