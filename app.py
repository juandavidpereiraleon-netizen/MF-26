import json
import urllib.request
import reflex as rx


class DashboardState(rx.State):
    usuario: dict = {}
    totales: dict = {"ahorrado": 0, "costo_estimado": 0, "progreso": 0}
    metas: list[dict] = []
    selected_meta_id: int | None = None
    movimientos: list[dict] = []
    loading: bool = False
    error: str = ""
    deep_mode: bool = True
    FINTECH_GREEN: str = "#006400"
    def format_money(self, value: float, decimals: int = 0) -> str:
        try:
            if decimals <= 0:
                return f"{float(value):,.0f}".replace(",", ".")
            return f"{float(value):,.{decimals}f}".replace(",", ".")
        except Exception:
            return str(value)

    def _fetch_json(self, path: str) -> dict:
        with urllib.request.urlopen(path) as resp:
            data = resp.read()
            return json.loads(data.decode("utf-8"))

    def load(self):
        self.loading = True
        try:
            resumen = self._fetch_json("/api/usuario/resumen")
            self.usuario = resumen.get("usuario", {})
            self.totales = resumen.get("totales", self.totales)
            metas_data = self._fetch_json("/api/usuario/metas")
            self.metas = metas_data.get("metas", [])
            if self.metas and self.selected_meta_id is None:
                self.selected_meta_id = self.metas[0]["id"]
                self.refresh_movimientos()
        except Exception as e:
            self.error = str(e)
        finally:
            self.loading = False

    def toggle_mode(self):
        self.deep_mode = not self.deep_mode

    def select_meta(self, meta_id: int):
        self.selected_meta_id = meta_id
        self.refresh_movimientos()

    def refresh_movimientos(self):
        if not self.selected_meta_id:
            self.movimientos = []
            return
        try:
            movs = self._fetch_json(f"/api/usuario/meta/{self.selected_meta_id}/movimientos")
            self.movimientos = movs.get("movimientos", [])
        except Exception:
            self.movimientos = []


def sidebar():
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.icon("safe"),
                rx.text("MetaFinance", weight="bold", size="6"),
                align="center",
            ),
            rx.spacer(),
            rx.link("Dashboard", href="/dashboard", underline="none"),
            rx.link("Admin Panel", href="/admin", underline="none"),
            rx.link("Mis Metas", href="/usuario/metas", underline="none"),
            width="100%",
            spacing="4",
        ),
        variant="surface",
        style={"height": "100%", "padding": "20px", "borderRadius": "20px"},
    )


def stat_card(label: str, value: str, icon: str):
    return rx.card(
        rx.hstack(
            rx.icon(icon),
            rx.stat(
                rx.stat_label(label),
                rx.stat_value(value),
            ),
            align="center",
            spacing="3",
        ),
        style={"borderRadius": "20px"},
    )


def meta_card(meta: dict, on_select):
    balance = meta.get("balance", {})
    progreso = meta.get("progreso", 0)
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.text(meta.get("nombre", ""), weight="bold"),
                rx.badge(meta.get("curso", "")),
                justify="between",
                align="center",
            ),
            rx.progress(value=float(progreso), max=100, style={"height": "16px", "borderRadius": "999px"}),
            rx.hstack(
                rx.text(f"Ahorros: {DashboardState.format_money(balance.get('ahorrado', 0), 0)}"),
                rx.text(f"Salidas: {DashboardState.format_money(balance.get('salidas', 0), 0)}"),
                rx.text(f"Objetivo: {DashboardState.format_money(balance.get('costo_estimado', 0), 0)} ({progreso:.1f}%)"),
                justify="between",
            ),
            rx.button("Ver Movimientos", on_click=on_select, variant="soft"),
            spacing="3",
        ),
        style={"borderRadius": "20px"},
    )


def movimientos_table(rows: list[dict]):
    columns = [
        {"title": "Fecha", "dataIndex": "fecha"},
        {"title": "Tipo", "dataIndex": "tipo"},
        {"title": "Monto", "dataIndex": "monto_fmt"},
        {"title": "Descripción", "dataIndex": "descripcion"},
    ]
    fmt_rows = [
        {
            **r,
            "monto_fmt": DashboardState.format_money(r.get("monto", 0), 0),
        }
        for r in rows
    ]
    return rx.data_table(data=fmt_rows, columns=columns, pagination=True, page_size=10)


def dashboard_content():
    return rx.container(
        rx.vstack(
            rx.hstack(
                rx.text("Dashboard", size="7", weight="bold"),
                rx.spacer(),
                rx.menu(
                    rx.menu_trigger(rx.icon("menu")),
                    rx.menu_content(
                        rx.cond(
                            DashboardState.usuario.get("es_admin"),
                            rx.menu_item("Gestionar Metas", on_click=lambda: rx.redirect("/admin")),
                            rx.menu_item("Mis Metas", on_click=lambda: rx.redirect("/usuario/metas")),
                        ),
                        rx.menu_item("Cerrar Sesión", on_click=lambda: rx.redirect("/logout")),
                        style={"padding": "8px 0"},
                    ),
                ),
                rx.button(
                    rx.cond(DashboardState.deep_mode, rx.text("Deep"), rx.text("Light")),
                    on_click=DashboardState.toggle_mode,
                    variant="soft",
                    style={"borderRadius": "16px"},
                ),
                rx.hstack(
                    rx.icon("user"),
                    rx.text(DashboardState.usuario.get("nombre_estudiante", "")),
                    align="center",
                ),
                align="center",
            ),
            rx.grid(
                stat_card(
                    "Total ahorrado",
                    DashboardState.format_money(DashboardState.totales.get("ahorrado", 0), 0),
                    "banknote",
                ),
                stat_card(
                    "Costo estimado",
                    DashboardState.format_money(DashboardState.totales.get("costo_estimado", 0), 0),
                    "credit-card",
                ),
                stat_card(
                    "Progreso total",
                    f"{DashboardState.totales.get('progreso', 0):.1f}%",
                    "line-chart",
                ),
                columns="3",
                gap="4",
            ),
            rx.grid(
                *[
                    meta_card(
                        meta,
                        on_select=lambda m=meta: DashboardState.select_meta(m["id"]),
                    )
                    for meta in DashboardState.metas
                ],
                columns="3",
                gap="4",
            ),
            rx.card(
                rx.vstack(
                    rx.hstack(
                        rx.text("Transacciones", weight="bold"),
                        rx.badge(
                            f"Meta #{DashboardState.selected_meta_id}"
                            if DashboardState.selected_meta_id
                            else "Ninguna seleccionada"
                        ),
                        justify="between",
                        align="center",
                    ),
                    movimientos_table(DashboardState.movimientos),
                    spacing="4",
                ),
                style={"borderRadius": "20px"},
            ),
            spacing="6",
        ),
        size="4",
    )


def app_layout():
    return rx.box(
        rx.grid(
            sidebar(),
            dashboard_content(),
            columns=["280px", "1fr"],
            gap="20px",
            width="100%",
            height="100%",
            padding="20px",
            style={"backgroundColor": rx.cond(DashboardState.deep_mode, "#002147", "#f5f7fb")},
        ),
        rx.hstack(
            rx.spacer(),
            rx.text("© 2026 MetaFinance"),
            rx.spacer(),
            padding="10px",
            style={"color": rx.cond(DashboardState.deep_mode, "#e2e8f0", "#334155")},
        ),
        on_mount=DashboardState.load,
        style={"fontFamily": "Inter, Lexend, system-ui"},
    )


app = rx.App(
    theme=rx.theme(
        appearance="light",
        accent_color="green",
        radius="xlarge",
    )
)
app.add_page(app_layout, route="/dashboard", title="MetaFinance • Dashboard")


def auth_wrapper(child):
    return rx.box(
        child,
        style={
            "minHeight": "100vh",
            "display": "flex",
            "alignItems": "center",
            "justifyContent": "center",
            "padding": "24px",
            "fontFamily": "Inter, Lexend, system-ui",
        },
    )


def auth_card(title: str, body: rx.Component):
    header = rx.box(
        rx.text(title, size="5", weight="bold", style={"whiteSpace": "nowrap", "overflow": "hidden", "textOverflow": "ellipsis"}),
        style={
            "backgroundColor": "#002147",
            "color": "white",
            "padding": "16px",
            "borderTopLeftRadius": "20px",
            "borderTopRightRadius": "20px",
            "width": "100%",
        },
    )
    return rx.card(
        rx.vstack(
            header,
            rx.box(body, padding="16px"),
            spacing="0",
        ),
        style={"borderRadius": "20px", "width": ["90%", "80%", "400px"]},
        variant="surface",
    )


def login_page():
    form = rx.vstack(
        rx.text("Dios provee, yo administro", align="center", color="#6c757d"),
        rx.vstack(
            rx.text("Correo Electrónico", weight="medium"),
            rx.input(type="email", placeholder="tu@email.com", style={"width": "100%"}),
            spacing="2",
        ),
        rx.vstack(
            rx.text("Contraseña", weight="medium"),
            rx.input(type="password", placeholder="••••••••", style={"width": "100%"}),
            spacing="2",
        ),
        rx.hstack(
            rx.button("Iniciar Sesión", size="4", variant="solid", style={"width": "100%"}),
            align="stretch",
        ),
        rx.link("Volver", href="/", underline="none", style={"textAlign": "center", "marginTop": "8px"}),
        spacing="4",
    )
    return auth_wrapper(auth_card("Iniciar Sesión", form))


def register_page():
    form = rx.vstack(
        rx.vstack(
            rx.text("Nombre del Padre", weight="medium"),
            rx.input(placeholder="Nombre del Padre", style={"width": "100%"}),
            spacing="2",
        ),
        rx.vstack(
            rx.text("Nombre del Estudiante", weight="medium"),
            rx.input(placeholder="Nombre del Estudiante", style={"width": "100%"}),
            spacing="2",
        ),
        rx.vstack(
            rx.text("Correo Electrónico", weight="medium"),
            rx.input(type="email", placeholder="tu@email.com", style={"width": "100%"}),
            spacing="2",
        ),
        rx.vstack(
            rx.text("Contraseña", weight="medium"),
            rx.input(type="password", placeholder="••••••••", style={"width": "100%"}),
            spacing="2",
        ),
        rx.hstack(
            rx.button("Registrarme", size="4", variant="solid", style={"width": "100%"}),
            align="stretch",
        ),
        rx.link("Volver al inicio", href="/", underline="none", style={"textAlign": "center", "marginTop": "8px"}),
        spacing="4",
    )
    return auth_wrapper(auth_card("Registro de Usuario", form))


app.add_page(login_page, route="/ui/login", title="MetaFinance • Iniciar Sesión")
app.add_page(register_page, route="/ui/register", title="MetaFinance • Registro")
