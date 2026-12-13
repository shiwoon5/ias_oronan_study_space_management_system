import flet as ft

from app.config import get_settings
from app.db import init_schema
from app.session import current_user_id
from layouts import create_main_layout
from start_screen import start_screen
from login_screens import login_screen
from views.dashboard_view import dashboard_view
from views.checkinout_view import check_in_out_view
from views.profile_views import profile_view
from views.users_view import users_view
from views.auditlogs_view import audit_logs_view
from views.settings_view import settings_view
from views.reservations_view import reservations_view
from views.incidents_view import incidents_view
from views.calendar_view import calendar_view
from app.rbac import has_permission


def main(page: ft.Page):
    get_settings()
    init_schema()
    page.title = "Study.Space.Secured! UI"
    page.window.width = 1200
    page.window.height = 800
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.theme = ft.Theme(font_family="Segoe UI")

    def route_change(route):
        page.views.clear()
        if page.route == "/":
            page.views.append(
                ft.View(
                    route="/",
                    controls=[start_screen(page)],
                    padding=0,
                    spacing=0,
                    expand=True,
                )
            )
        elif page.route == "/login":
            page.views.append(
                ft.View(
                    route="/login",
                    controls=[login_screen(page, is_login=True)],
                    padding=0,
                    spacing=0,
                    expand=True,
                )
            )
        elif page.route == "/signup":
            page.views.append(
                ft.View(
                    route="/signup",
                    controls=[login_screen(page, is_login=False)],
                    padding=0,
                    spacing=0,
                    expand=True,
                )
            )
        else:
            user_id = current_user_id(page)
            if user_id is None:
                page.navigate("/login")
                return

            routes = {
                "/dashboard": (dashboard_view, None),
                "/checkinout": (check_in_out_view, "checkins:read_own"),
                "/profile": (profile_view, "users:update"),
                "/profile/admin": (profile_view, "users:update"),
                "/users": (users_view, "users:read"),
                "/auditlogs": (audit_logs_view, "audit:read"),
                "/calendar": (calendar_view, "calendar:read"),
                "/reservations": (reservations_view, None),
                "/incidents": (incidents_view, None),
                "/settings": (settings_view, None),
            }
            match = routes.get(page.route)
            if match is None:
                page.navigate("/dashboard")
                return
            view, permission = match
            if permission and not has_permission(user_id, permission):
                page.navigate("/dashboard")
                return
            page.views.append(
                ft.View(
                    route=page.route,
                    controls=[view(page)],
                    padding=0,
                    spacing=0,
                    expand=True,
                )
            )
        page.update()

    page.on_route_change = route_change
    route_change(page.route)


if __name__ == "__main__":
    ft.run(main)
