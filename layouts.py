import flet as ft
from flet import Icons

from app.rbac import has_permission
from app.session import current_user_id
from components import (
    BG_LIGHT,
    BG_WHITE,
    BORDER_COLOR,
    LIGHT_TEXT,
    PRIMARY_COLOR,
    TEXT_COLOR,
)

SIDEBAR_WIDTH = 268
HEADER_HEIGHT = 76
CONTENT_MAX_WIDTH = 1300


def _role_label(user_id):
    if user_id is None:
        return "Student"
    if has_permission(user_id, "users:read"):
        return "Admin"
    if has_permission(user_id, "audit:read"):
        return "Auditor"
    return "Student"


def create_main_layout(
    page: ft.Page,
    content: ft.Control,
    current_route: str,
    user_id=None,
):
    user_id = user_id or current_user_id(page)
    role = _role_label(user_id)

    def navigate(e):
        page.navigate(e.control.data)

    nav_specs = [
        ("Home", "/dashboard", None, Icons.HOME_OUTLINED),
        ("Check In/Out", "/checkinout", "checkins:read_own", Icons.PLAYLIST_ADD_CHECK),
        ("Reservations", "/reservations", ("reservations:read_own", "reservations:read_all"), Icons.EVENT_AVAILABLE),
        ("Incidents", "/incidents", ("incidents:create", "incidents:read"), Icons.REPORT_PROBLEM),
        ("My Profile", "/profile", "users:update", Icons.PERSON_OUTLINE),
        ("Settings", "/settings", None, Icons.SETTINGS_OUTLINED),
    ]
    admin_specs = [
        ("Users", "/users", "users:read", Icons.GROUP),
        ("Weekly Calendar", "/calendar", "calendar:read", Icons.CALENDAR_MONTH),
        ("Audit Logs", "/auditlogs", "audit:read", Icons.SECURITY),
    ]

    def nav_item(label, route, icon):
        selected = current_route == route or current_route.startswith(route + "/")
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(
                        icon,
                        size=19,
                        color=PRIMARY_COLOR if selected else LIGHT_TEXT,
                    ),
                    ft.Text(
                        label,
                        size=14,
                        weight=ft.FontWeight.W_600,
                        color=PRIMARY_COLOR if selected else TEXT_COLOR,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=14, vertical=11),
            bgcolor=ft.Colors.with_opacity(0.12, PRIMARY_COLOR)
            if selected
            else ft.Colors.TRANSPARENT,
            border_radius=ft.BorderRadius.all(10),
            on_click=navigate,
            data=route,
            ink=True,
        )

    def build_items(specs):
        items = []
        for label, route, permission, icon in specs:
            if permission:
                permissions = permission if isinstance(permission, tuple) else (permission,)
                if user_id is None or not any(
                    has_permission(user_id, item) for item in permissions
                ):
                    continue
            items.append(nav_item(label, route, icon))
        return items

    nav_items = build_items(nav_specs)
    admin_items = build_items(admin_specs)
    sidebar_controls = [
        ft.Container(
            content=ft.Row(
                [
                    ft.Icon(Icons.WORKSPACES_OUTLINED, size=16, color=PRIMARY_COLOR),
                    ft.Text(
                        "Admin Workspace" if role == "Admin" else "Student Workspace",
                        size=14,
                        weight=ft.FontWeight.W_600,
                        color=PRIMARY_COLOR,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=12, vertical=12),
            bgcolor=ft.Colors.with_opacity(0.08, PRIMARY_COLOR),
            border_radius=ft.BorderRadius.all(8),
        ),
        ft.Container(height=16),
        ft.Column(nav_items, spacing=4),
    ]
    if admin_items:
        sidebar_controls.extend(
            [
                ft.Container(height=12),
                ft.Text("ADMINISTRATION", size=10, weight=ft.FontWeight.BOLD, color=LIGHT_TEXT),
                ft.Column(admin_items, spacing=4),
            ]
        )

    sidebar = ft.Container(
        width=SIDEBAR_WIDTH,
        bgcolor=BG_WHITE,
        padding=ft.Padding.symmetric(horizontal=18, vertical=18),
        border=ft.Border.only(right=ft.BorderSide(1, BORDER_COLOR)),
        content=ft.Column(
            sidebar_controls,
            spacing=0,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        ),
    )

    route_titles = {
        "/dashboard": "Home",
        "/checkinout": "Check In/Out",
        "/reservations": "Reservations",
        "/incidents": "Incident Reports",
        "/profile": "Profile",
        "/profile/admin": "Admin Profile",
        "/users": "Users",
        "/calendar": "Weekly Calendar",
        "/auditlogs": "Audit Logs",
        "/settings": "Settings",
    }
    header = ft.Container(
        height=HEADER_HEIGHT,
        padding=ft.Padding.symmetric(horizontal=26, vertical=12),
        bgcolor=BG_WHITE,
        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER_COLOR)),
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(
                            route_titles.get(current_route, "Study Space Secured"),
                            size=22,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_COLOR,
                        ),
                        ft.Text(
                            "Administrative tools and system visibility"
                            if role == "Admin"
                            else "Student activity and personal status",
                            size=12,
                            color=LIGHT_TEXT,
                        ),
                    ],
                    spacing=1,
                ),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Icon(Icons.VERIFIED_USER_OUTLINED, size=16, color=PRIMARY_COLOR),
                            ft.Text(role, size=12, color=LIGHT_TEXT),
                        ],
                        spacing=8,
                    ),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=9),
                    bgcolor="#F0E6FF",
                    border_radius=ft.BorderRadius.all(10),
                    border=ft.Border.all(1, BORDER_COLOR),
                ),
            ],
            alignment=ft.MainAxisAlignment.START,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    main_surface = ft.Column(
        [
            header,
            ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Container(
                                    content=content,
                                    width=CONTENT_MAX_WIDTH,
                                    expand=True,
                                )
                            ],
                            expand=True,
                            alignment=ft.MainAxisAlignment.CENTER,
                        )
                    ],
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=ft.Padding.symmetric(horizontal=24, vertical=22),
                expand=True,
                bgcolor=BG_LIGHT,
            ),
        ],
        spacing=0,
        expand=True,
    )

    return ft.Container(
        content=ft.Row(
            [sidebar, main_surface],
            spacing=0,
            expand=True,
        ),
        bgcolor=BG_LIGHT,
        expand=True,
    )


def create_card(
    title: str,
    content: ft.Control,
    padding_val=24,
    subtitle: str = None,
):
    header = [ft.Text(title, size=18, weight=ft.FontWeight.W_700, color=TEXT_COLOR)]
    if subtitle:
        header.append(ft.Text(subtitle, size=12, color=LIGHT_TEXT))
    return ft.Container(
        content=ft.Column(
            [
                ft.Column(header, spacing=5),
                ft.Container(height=1, bgcolor=BORDER_COLOR),
                ft.Container(content=content, padding=ft.Padding.all(padding_val), expand=True),
            ],
            spacing=0,
            expand=True,
        ),
        padding=ft.Padding.all(20),
        bgcolor=BG_WHITE,
        border=ft.Border.all(1, BORDER_COLOR),
        border_radius=ft.BorderRadius.all(14),
        shadow=ft.BoxShadow(
            spread_radius=0,
            blur_radius=14,
            color=ft.Colors.with_opacity(0.08, ft.Colors.BLACK),
            offset=ft.Offset(0, 6),
        ),
    )


def create_stat_row(stats: list):
    from components import create_info_card

    return ft.Row(
        [
            create_info_card(
                stat.get("title"),
                stat.get("value"),
                icon=stat.get("icon"),
                color_start=stat.get("color_start"),
                color_end=stat.get("color_end"),
            )
            for stat in stats
        ],
        spacing=20,
        wrap=True,
        alignment=ft.MainAxisAlignment.START,
    )


def create_section_divider(height: int = 30):
    return ft.Container(height=height)
