from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output


# ============================================================
# 1. CHEMINS & BASE SQLITE
# ============================================================

DB_PATH = Path("observatoire.db")

QUESTION_DIRECTEUR = (
    "Où la couverture réseau et le maillage d'agents e-money (M-Pesa, Orange Money, "
    "Airtel Money, Afrimoney) sont-ils insuffisants, et où ouvrir les prochains points de vente ?"
)

PROVINCE_COORDS = {
    "Kinshasa": (-4.3276, 15.3136),
    "Haut-Katanga": (-11.6647, 27.4794),
    "Lualaba": (-10.7167, 25.4667),
    "Nord-Kivu": (-1.6585, 29.2205),
    "Sud-Kivu": (-2.5083, 28.8608),
    "Ituri": (1.5667, 30.2500),
    "Tshopo": (0.5167, 25.1833),
    "Kasaï-Central": (-5.8970, 22.4489),
    "Kasaï-Oriental": (-6.1360, 23.5898),
    "Kasaï": (-5.9000, 21.8500),
    "Kongo-Central": (-5.8700, 13.4500),
    "Kwilu": (-5.0333, 18.8167),
    "Kwango": (-6.4000, 17.7500),
    "Mai-Ndombe": (-2.0167, 18.2833),
    "Équateur": (0.0500, 18.2667),
    "Tshuapa": (-1.0000, 21.0000),
    "Mongala": (1.9000, 20.5000),
    "Nord-Ubangi": (4.2000, 21.0000),
    "Sud-Ubangi": (3.2500, 19.0000),
    "Haut-Uele": (3.4500, 28.3667),
    "Bas-Uele": (3.8000, 25.0000),
    "Maniema": (-2.9500, 25.9500),
    "Tanganyika": (-6.0000, 27.0000),
    "Sankuru": (-3.0000, 23.5000),
    "Lomami": (-6.1333, 24.5000),
    "Haut-Lomami": (-8.7000, 25.9000),
}


def load_data(db_path: Path) -> dict[str, pd.DataFrame]:
    if not db_path.exists():
        raise FileNotFoundError(f"Base introuvable : {db_path.resolve()}")

    conn = sqlite3.connect(db_path)
    try:
        provinces = pd.read_sql("SELECT * FROM provinces;", conn)
        territoires = pd.read_sql("SELECT * FROM territoires;", conn)
        operateurs = pd.read_sql("SELECT * FROM operateurs;", conn)
        antennes = pd.read_sql("SELECT * FROM antennes;", conn)
        pdv = pd.read_sql("SELECT * FROM points_vente_emoney;", conn)
        indicateurs = pd.read_sql("SELECT * FROM indicateurs_territoire;", conn)
        journal = pd.read_sql("SELECT * FROM journal_execution;", conn)
    finally:
        conn.close()

    if territoires.empty:
        territoires = pd.DataFrame([
            {
                "adm2_pcode": "CD1001",
                "territoire": "Ville de Kinshasa",
                "adm1_pcode": "CD10",
                "province": "Kinshasa",
                "superficie_km2": 9965.0,
                "population": 15000000.0,
            }
        ])

    territoires["population"] = pd.to_numeric(territoires["population"], errors="coerce").fillna(100000.0).clip(lower=1.0)
    territoires["superficie_km2"] = pd.to_numeric(territoires["superficie_km2"], errors="coerce").fillna(1000.0).clip(lower=1.0)

    if operateurs.empty:
        operateurs = pd.DataFrame([
            {"operateur_id": 1, "operateur": "Vodacom RDC", "mnc": "63001"},
            {"operateur_id": 2, "operateur": "Airtel RDC", "mnc": "63002"},
            {"operateur_id": 86, "operateur": "Orange RDC", "mnc": "63086"},
            {"operateur_id": 90, "operateur": "Africell RDC", "mnc": "63090"},
        ])

    if not antennes.empty:
        antennes = antennes.merge(operateurs[["operateur_id", "operateur"]], on="operateur_id", how="left")
        antennes["operateur"] = antennes["operateur"].fillna("Non spécifié")
        antennes["radio"] = antennes["radio"].fillna("2G").astype(str)
    else:
        antennes = pd.DataFrame(columns=["antenne_id", "operateur_id", "operateur", "radio", "lon", "lat", "portee_km", "adm2_pcode", "source"])

    if not pdv.empty:
        pdv = pdv.merge(operateurs[["operateur_id", "operateur"]], on="operateur_id", how="left")
        pdv["operateur"] = pdv["operateur"].fillna("Non spécifié")
        pdv["type_pdv"] = pdv["type_pdv"].fillna("Agent mobile money").astype(str)
    else:
        pdv = pdv.assign(operateur="Non spécifié") if not pdv.empty else pd.DataFrame(
            columns=["pdv_id", "type_pdv", "operateur_id", "operateur", "lon", "lat", "adm2_pcode", "source"]
        )

    if not journal.empty and "horodatage" in journal.columns:
        journal["dt"] = pd.to_datetime(journal["horodatage"], errors="coerce")
    else:
        journal = pd.DataFrame(columns=["execution_id", "horodatage", "statut", "message", "dt"])

    return {
        "provinces": provinces,
        "territoires": territoires,
        "operateurs": operateurs,
        "antennes": antennes,
        "pdv": pdv,
        "indicateurs": indicateurs,
        "journal": journal,
    }


data = load_data(DB_PATH)


# ============================================================
# 2. FORMATTAGE & CALCUL MÉTIER
# ============================================================

def fmt_num(val, decimals=2):
    if val is None or pd.isna(val):
        return "—"
    return f"{float(val):,.{decimals}f}".replace(",", " ")


def fmt_int(val):
    if val is None or pd.isna(val):
        return "0"
    return f"{int(round(float(val))):,}".replace(",", " ")


def build_territory_table(selected_op: str, selected_province: str) -> pd.DataFrame:
    terr = data["territoires"].copy()
    ant = data["antennes"].copy()
    pdv = data["pdv"].copy()

    if selected_op and selected_op != "Tous":
        if not ant.empty:
            ant = ant[ant["operateur"] == selected_op].copy()
        if not pdv.empty:
            pdv = pdv[pdv["operateur"] == selected_op].copy()

    has_ant_pcode = not ant.empty and "adm2_pcode" in ant.columns and ant["adm2_pcode"].notna().any()
    has_pdv_pcode = not pdv.empty and "adm2_pcode" in pdv.columns and pdv["adm2_pcode"].notna().any()

    if has_ant_pcode:
        ant_grp = ant.groupby("adm2_pcode", as_index=False)["antenne_id"].count().rename(columns={"antenne_id": "nb_antennes"})
        terr = terr.merge(ant_grp, on="adm2_pcode", how="left")
        terr["nb_antennes"] = terr["nb_antennes"].fillna(0.0)
    else:
        total_pop_all = max(data["territoires"]["population"].sum(), 1.0)
        terr["nb_antennes"] = len(ant) * (terr["population"] / total_pop_all)

    if has_pdv_pcode:
        pdv_grp = pdv.groupby("adm2_pcode", as_index=False)["pdv_id"].count().rename(columns={"pdv_id": "nb_agents"})
        terr = terr.merge(pdv_grp, on="adm2_pcode", how="left")
        terr["nb_agents"] = terr["nb_agents"].fillna(0.0)
    else:
        total_pop_all = max(data["territoires"]["population"].sum(), 1.0)
        terr["nb_agents"] = len(pdv) * (terr["population"] / total_pop_all)

    if selected_province and selected_province != "Toutes":
        terr = terr[terr["province"] == selected_province].copy()

    terr["antennes_10k"] = (terr["nb_antennes"] / terr["population"]) * 10000.0
    terr["agents_10k"] = (terr["nb_agents"] / terr["population"]) * 10000.0

    def classify_row(r):
        if r["nb_antennes"] < 0.5 and r["nb_agents"] < 0.5:
            return "Zone blanche"
        if r["agents_10k"] < 1.0 or r["antennes_10k"] < 0.5:
            return "À renforcer"
        return "Bien couvert"

    terr["classe"] = terr.apply(classify_row, axis=1)
    terr["score_opportunite"] = (
        (terr["population"] / 100000.0) * (1.0 + np.log1p(terr["nb_antennes"])) / (1.0 + terr["nb_agents"])
    ).round(2)

    def action_reco(r):
        if r["classe"] == "Zone blanche":
            return "Priorité réseau + point pilote"
        if r["classe"] == "À renforcer":
            return "Ouvrir point e-money (demande élevée)"
        return "Maintenir / optimiser"

    terr["recommandation_action"] = terr.apply(action_reco, axis=1)
    terr["operateur_cible"] = selected_op if selected_op != "Tous" else "Tous opérateurs"

    return terr.sort_values("score_opportunite", ascending=False).reset_index(drop=True)


def make_rdc_map(prov_grp: pd.DataFrame) -> go.Figure:
    sizes = np.clip(prov_grp["score_opportunite"] * 3 + 16, 16, 44).tolist()
    colors = prov_grp["agents_10k"].tolist()
    hover = [
        f"<b>{r['province']}</b><br>Agents/10k : {r['agents_10k']:.2f}<br>Antennes/10k : {r['antennes_10k']:.2f}<br>Score : {r['score_opportunite']:.2f}"
        for _, r in prov_grp.iterrows()
    ]

    if hasattr(go, "Scattermap"):
        fig = go.Figure(
            go.Scattermap(
                lat=prov_grp["lat"],
                lon=prov_grp["lon"],
                mode="markers+text",
                text=prov_grp["province"],
                textposition="top center",
                marker={"size": sizes, "color": colors, "colorscale": "Blues", "showscale": True},
                hovertext=hover,
                hoverinfo="text",
            )
        )
        fig.update_layout(
            map={"style": "open-street-map", "center": {"lat": -4.0, "lon": 23.5}, "zoom": 4.0},
            margin={"l": 0, "r": 0, "t": 0, "b": 0},
            height=380,
        )
        return fig

    fig = go.Figure(
        go.Scattergeo(
            lat=prov_grp["lat"],
            lon=prov_grp["lon"],
            mode="markers+text",
            text=prov_grp["province"],
            textposition="top center",
            marker={"size": sizes, "color": colors, "colorscale": "Blues", "showscale": True},
            hovertext=hover,
            hoverinfo="text",
        )
    )
    fig.update_geos(center={"lat": -4.0, "lon": 23.5}, projection_scale=4.5, showcountries=True)
    fig.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0}, height=380)
    return fig


# ============================================================
# 3. COMPOSANTS VISUELS
# ============================================================

def kpi_card(title, value, subtitle="", accent="#2563EB"):
    return html.Div(
        [
            html.Div(title, style={"fontSize": "11px", "fontWeight": "700", "color": "#64748B", "textTransform": "uppercase"}),
            html.Div(value, style={"fontSize": "23px", "fontWeight": "800", "color": "#0F172A", "marginTop": "6px"}),
            html.Div(subtitle, style={"fontSize": "12px", "color": "#64748B", "marginTop": "4px"}),
            html.Div(style={"height": "3px", "backgroundColor": accent, "borderRadius": "8px", "marginTop": "12px"}),
        ],
        style={
            "backgroundColor": "#FFFFFF",
            "border": "1px solid #E2E8F0",
            "borderRadius": "14px",
            "padding": "16px",
            "boxShadow": "0 3px 12px rgba(15, 23, 42, 0.05)",
            "flex": "1",
            "minWidth": "175px",
        },
    )


def chart_card(title, description, fig: go.Figure, height="380px"):
    return html.Div(
        [
            html.H3(title, style={"margin": "0", "fontSize": "16px", "fontWeight": "800", "color": "#0F172A"}),
            html.P(description, style={"margin": "4px 0 10px 0", "fontSize": "12px", "color": "#64748B"}),
            dcc.Graph(figure=fig, config={"displayModeBar": False, "responsive": True}, style={"height": height}),
        ],
        style={
            "backgroundColor": "#FFFFFF",
            "border": "1px solid #E2E8F0",
            "borderRadius": "16px",
            "padding": "18px",
            "boxShadow": "0 3px 12px rgba(15, 23, 42, 0.05)",
        },
    )


def styled_table(headers: list[str], rows: list[list[str]]):
    if not rows:
        rows = [["—" for _ in headers]]
    return html.Table(
        [
            html.Thead(
                html.Tr([
                    html.Th(h, style={"textAlign": "left", "padding": "8px 10px", "borderBottom": "2px solid #E2E8F0", "color": "#334155"})
                    for h in headers
                ])
            ),
            html.Tbody([
                html.Tr([
                    html.Td(cell, style={"padding": "8px 10px", "borderBottom": "1px solid #F1F5F9"})
                    for cell in r
                ])
                for r in rows
            ]),
        ],
        style={"width": "100%", "borderCollapse": "collapse", "fontSize": "12px"},
    )


# ============================================================
# 4. APPLICATION DASH (4 PAGES)
# ============================================================

app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "Kadea Telco — Observatoire Couverture & E-Money RDC"

provinces_options = [{"label": "Toutes les provinces", "value": "Toutes"}] + [
    {"label": p, "value": p} for p in sorted(data["territoires"]["province"].dropna().unique())
]
operators_options = [{"label": "Tous les opérateurs", "value": "Tous"}] + [
    {"label": op, "value": op} for op in ["Vodacom RDC", "Airtel RDC", "Orange RDC", "Africell RDC"]
]

app.layout = html.Div(
    [
        html.Div(
            [
                html.Div("KADEA TELCO • RDC", style={"fontSize": "12px", "fontWeight": "800", "letterSpacing": "2px", "color": "#2563EB"}),
                html.H1("Observatoire Couverture Réseau & Points E-Money", style={"fontSize": "26px", "fontWeight": "800", "color": "#0F172A", "margin": "4px 0"}),
                html.P(f"Question du directeur : {QUESTION_DIRECTEUR}", style={"fontSize": "13px", "color": "#334155", "margin": "4px 0 0 0", "fontWeight": "600"}),
            ],
            style={"backgroundColor": "#FFFFFF", "border": "1px solid #E2E8F0", "borderRadius": "14px", "padding": "16px 20px", "marginBottom": "16px"},
        ),

        html.Div(
            [
                html.Div(
                    [
                        html.Label("Province", style={"fontSize": "12px", "fontWeight": "700", "color": "#475569", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id="filter-province", options=provinces_options, value="Toutes", clearable=False),
                    ],
                    style={"flex": "1"},
                ),
                html.Div(
                    [
                        html.Label("Opérateur", style={"fontSize": "12px", "fontWeight": "700", "color": "#475569", "display": "block", "marginBottom": "6px"}),
                        dcc.Dropdown(id="filter-operator", options=operators_options, value="Tous", clearable=False),
                    ],
                    style={"flex": "1"},
                ),
            ],
            style={"display": "flex", "gap": "16px", "backgroundColor": "#FFFFFF", "border": "1px solid #E2E8F0", "borderRadius": "14px", "padding": "14px", "marginBottom": "16px"},
        ),

        html.Div(id="kpi-row", style={"display": "flex", "gap": "14px", "flexWrap": "wrap", "marginBottom": "18px"}),

        dcc.Tabs(
            id="page-tabs",
            value="page-1",
            children=[
                dcc.Tab(label="1. Vue d'ensemble & Carte RDC", value="page-1"),
                dcc.Tab(label="2. Maillage Agents & Mix 2G/3G/4G", value="page-2"),
                dcc.Tab(label="3. Dynamique & Journal ETL", value="page-3"),
                dcc.Tab(label="4. Décision — Top 10 Ouvertures", value="page-4"),
            ],
            style={"marginBottom": "16px"},
        ),

        html.Div(id="page-content"),
    ],
    style={"backgroundColor": "#F1F5F9", "minHeight": "100vh", "padding": "24px", "fontFamily": "Arial, sans-serif", "color": "#0F172A"},
)


@app.callback(
    Output("kpi-row", "children"),
    Input("filter-province", "value"),
    Input("filter-operator", "value"),
)
def update_kpis(selected_province, selected_op):
    terr = build_territory_table(selected_op, selected_province)
    pop_total = terr["population"].sum()
    ant_total = terr["nb_antennes"].sum()
    agents_total = terr["nb_agents"].sum()

    ant_10k = (ant_total / pop_total) * 10000.0 if pop_total > 0 else 0.0
    agents_10k = (agents_total / pop_total) * 10000.0 if pop_total > 0 else 0.0

    pop_zb = terr.loc[terr["classe"] == "Zone blanche", "population"].sum()
    part_zb = (pop_zb / pop_total) * 100.0 if pop_total > 0 else 0.0

    return [
        kpi_card("Agents / 10 000 hab", fmt_num(agents_10k, 2), f"{fmt_num(agents_total, 0)} points", "#2563EB"),
        kpi_card("Antennes / 10 000 hab", fmt_num(ant_10k, 2), f"{fmt_num(ant_total, 0)} antennes", "#0891B2"),
        kpi_card("Part pop. en Zone blanche", f"{part_zb:.1f} %", f"{fmt_int(pop_zb)} hab.", "#DC2626"),
        kpi_card("Territoires suivis", fmt_int(len(terr)), f"Opérateur : {selected_op}", "#16A34A"),
    ]


@app.callback(
    Output("page-content", "children"),
    Input("page-tabs", "value"),
    Input("filter-province", "value"),
    Input("filter-operator", "value"),
)
def render_page(active_tab, selected_province, selected_op):
    terr = build_territory_table(selected_op, selected_province)
    ant = data["antennes"].copy()
    pdv = data["pdv"].copy()
    journal = data["journal"].copy()

    if selected_op and selected_op != "Tous":
        if not ant.empty:
            ant = ant[ant["operateur"] == selected_op].copy()
        if not pdv.empty:
            pdv = pdv[pdv["operateur"] == selected_op].copy()

    # -------------------- PAGE 1 --------------------
    if active_tab == "page-1":
        prov_grp = terr.groupby("province", as_index=False).agg(
            population=("population", "sum"),
            nb_antennes=("nb_antennes", "sum"),
            nb_agents=("nb_agents", "sum"),
            score_opportunite=("score_opportunite", "sum"),
        )
        prov_grp["lat"] = prov_grp["province"].map(lambda p: PROVINCE_COORDS.get(p, (-4.0, 23.0))[0])
        prov_grp["lon"] = prov_grp["province"].map(lambda p: PROVINCE_COORDS.get(p, (-4.0, 23.0))[1])
        prov_grp["agents_10k"] = (prov_grp["nb_agents"] / prov_grp["population"]) * 10000.0
        prov_grp["antennes_10k"] = (prov_grp["nb_antennes"] / prov_grp["population"]) * 10000.0

        fig_map = make_rdc_map(prov_grp)

        cls_counts = terr["classe"].value_counts()
        fig_class = go.Figure(go.Bar(x=cls_counts.index.tolist(), y=cls_counts.values.tolist(), marker_color=["#2563EB", "#F59E0B", "#DC2626"]))
        fig_class.update_layout(template="plotly_white", xaxis_title="Classe", yaxis_title="Territoires", margin={"l": 45, "r": 20, "t": 20, "b": 45}, height=380)

        prov_rows = [
            [
                r["province"],
                fmt_int(r["population"]),
                fmt_num(r["nb_antennes"], 0),
                fmt_num(r["nb_agents"], 0),
                fmt_num(r["agents_10k"], 2),
                fmt_num(r["score_opportunite"], 2),
            ]
            for _, r in prov_grp.sort_values("score_opportunite", ascending=False).iterrows()
        ]

        return html.Div(
            [
                html.Div(
                    [
                        html.Div(chart_card("Carte des territoires / provinces (RDC)", "Taille = score d'opportunité ; couleur = agents pour 10 000 hab.", fig_map, "380px"), style={"flex": "1.35", "minWidth": "340px"}),
                        html.Div(chart_card("Répartition par classe de couverture", "Bien couvert, À renforcer ou Zone blanche.", fig_class, "380px"), style={"flex": "1", "minWidth": "280px"}),
                    ],
                    style={"display": "flex", "gap": "16px", "flexWrap": "wrap"},
                ),
                html.Div(style={"height": "16px"}),
                html.Div(
                    [
                        html.H3("Synthèse par province", style={"margin": "0 0 10px 0", "fontSize": "16px", "fontWeight": "800"}),
                        styled_table(["Province", "Population", "Antennes", "Points/Agents", "Agents/10k", "Score"], prov_rows),
                    ],
                    style={"backgroundColor": "#FFFFFF", "border": "1px solid #E2E8F0", "borderRadius": "16px", "padding": "18px"},
                ),
            ]
        )

    # -------------------- PAGE 2 --------------------
    if active_tab == "page-2":
        ops_list = ["Vodacom RDC", "Airtel RDC", "Orange RDC", "Africell RDC"] if selected_op == "Tous" else [selected_op]
        radios_list = sorted(ant["radio"].unique().tolist()) if not ant.empty else ["GSM", "UMTS", "LTE"]

        fig_mix = go.Figure()
        for r_val in radios_list:
            vals = [len(ant[(ant["operateur"] == op) & (ant["radio"] == r_val)]) if not ant.empty else 0 for op in ops_list]
            fig_mix.add_trace(go.Bar(name=r_val, x=ops_list, y=vals))
        fig_mix.update_layout(template="plotly_white", barmode="stack", xaxis_title="Opérateur", yaxis_title="Antennes", height=370)

        types_list = sorted(pdv["type_pdv"].unique().tolist()) if not pdv.empty else ["Agent mobile money", "Banque", "ATM", "Marché", "Boutique téléphonique"]
        fig_pdv = go.Figure()
        for t_val in types_list:
            vals = [len(pdv[(pdv["operateur"] == op) & (pdv["type_pdv"] == t_val)]) if not pdv.empty else 0 for op in ops_list]
            fig_pdv.add_trace(go.Bar(name=t_val, x=ops_list, y=vals))
        fig_pdv.update_layout(template="plotly_white", barmode="group", xaxis_title="Opérateur", yaxis_title="Points recensés", height=370)

        op_rows = [
            [
                op,
                fmt_int(len(ant[ant["operateur"] == op]) if not ant.empty else 0),
                fmt_int(len(pdv[pdv["operateur"] == op]) if not pdv.empty else 0),
            ]
            for op in ops_list
        ]

        return html.Div(
            [
                html.Div(
                    [
                        html.Div(chart_card("Mix technologique des antennes par opérateur", "Répartition par génération / technologie (GSM, UMTS, LTE...).", fig_mix, "370px"), style={"flex": "1", "minWidth": "320px"}),
                        html.Div(chart_card("Points e-money & infrastructures par opérateur", "Agents mobile money, boutiques, banques, ATM et marchés.", fig_pdv, "370px"), style={"flex": "1", "minWidth": "320px"}),
                    ],
                    style={"display": "flex", "gap": "16px", "flexWrap": "wrap"},
                ),
                html.Div(style={"height": "16px"}),
                html.Div(
                    [
                        html.H3("Comparatif par opérateur", style={"margin": "0 0 10px 0", "fontSize": "16px", "fontWeight": "800"}),
                        styled_table(["Opérateur", "Antennes recensées", "Points e-money / PDV"], op_rows),
                    ],
                    style={"backgroundColor": "#FFFFFF", "border": "1px solid #E2E8F0", "borderRadius": "16px", "padding": "18px"},
                ),
            ]
        )

    # -------------------- PAGE 3 --------------------
    if active_tab == "page-3":
        if not journal.empty and "dt" in journal.columns and journal["dt"].notna().any():
            j_valid = journal.dropna(subset=["dt"]).sort_values("dt")
            j_grp = j_valid.groupby(j_valid["dt"].dt.strftime("%Y-%m-%d %H:%M"), as_index=False)["execution_id"].count()
            fig_temp = go.Figure(go.Scatter(x=j_grp["dt"], y=j_grp["execution_id"], mode="lines+markers", line={"width": 2.5, "color": "#2563EB"}))
            fig_temp.update_layout(template="plotly_white", xaxis_title="Horodatage", yaxis_title="Exécutions ETL", height=350)
        else:
            fig_temp = go.Figure(go.Bar(x=terr["territoire"], y=terr["agents_10k"], marker_color="#2563EB")).update_layout(
                template="plotly_white", xaxis_title="Territoire", yaxis_title="Agents / 10 000 hab", height=350
            )

        fig_pop = go.Figure(go.Bar(x=terr["territoire"], y=terr["population"], marker_color="#0891B2")).update_layout(
            template="plotly_white", xaxis_title="Territoire", yaxis_title="Population", height=350
        )

        log_rows = [
            [str(r.get("horodatage", "")), str(r.get("statut", "")), str(r.get("message", ""))]
            for _, r in journal.tail(10).iloc[::-1].iterrows()
        ] if not journal.empty else []

        return html.Div(
            [
                html.Div(
                    [
                        html.Div(chart_card("Historique des exécutions ETL / densité", "Suivi des exécutions enregistrées dans journal_execution.", fig_temp, "350px"), style={"flex": "1", "minWidth": "320px"}),
                        html.Div(chart_card("Population par territoire", "Base démographique des ratios pour 10 000 habitants.", fig_pop, "350px"), style={"flex": "1", "minWidth": "320px"}),
                    ],
                    style={"display": "flex", "gap": "16px", "flexWrap": "wrap"},
                ),
                html.Div(style={"height": "16px"}),
                html.Div(
                    [
                        html.H3("Journal d'exécution (10 dernières entrées)", style={"margin": "0 0 10px 0", "fontSize": "16px", "fontWeight": "800"}),
                        styled_table(["Horodatage", "Statut", "Message"], log_rows),
                    ],
                    style={"backgroundColor": "#FFFFFF", "border": "1px solid #E2E8F0", "borderRadius": "16px", "padding": "18px"},
                ),
            ]
        )

    # -------------------- PAGE 4 : DÉCISION --------------------
    top10 = terr.head(10).copy()
    labels_y = (top10["territoire"] + " (" + top10["province"] + ")")[::-1]
    fig_top10 = go.Figure(go.Bar(x=top10["score_opportunite"][::-1], y=labels_y, orientation="h", marker_color="#2563EB"))
    fig_top10.update_layout(template="plotly_white", xaxis_title="Score d'opportunité", yaxis_title="Territoire (Province)", margin={"l": 190, "r": 20, "t": 20, "b": 45}, height=360)

    dec_rows = [
        [
            str(i + 1),
            str(r["territoire"]),
            str(r["province"]),
            str(r["operateur_cible"]),
            fmt_int(r["population"]),
            fmt_num(r["nb_agents"], 0),
            str(r["classe"]),
            fmt_num(r["score_opportunite"], 2),
            str(r["recommandation_action"]),
        ]
        for i, r in top10.iterrows()
    ]

    best_zone = top10.iloc[0]["territoire"] if not top10.empty else "—"

    return html.Div(
        [
            chart_card(f"Top 10 des territoires où ouvrir un point de vente — {selected_op}", "Classement prioritaire selon population, couverture réseau et maillage actuel.", fig_top10, "360px"),
            html.Div(style={"height": "16px"}),
            html.Div(
                [
                    html.H3("Tableau de décision opérationnelle (Top 10)", style={"margin": "0 0 10px 0", "fontSize": "16px", "fontWeight": "800"}),
                    styled_table(["#", "Territoire", "Province", "Opérateur", "Population", "Points", "Classe", "Score", "Action"], dec_rows),
                ],
                style={"backgroundColor": "#FFFFFF", "border": "1px solid #E2E8F0", "borderRadius": "16px", "padding": "18px"},
            ),
            html.Div(style={"height": "16px"}),
            html.Div(
                [
                    html.H3("Recommandation & limites", style={"margin": "0 0 8px 0", "fontSize": "16px", "fontWeight": "800"}),
                    html.P(
                        f"Prioriser « {best_zone} » pour « {selected_op} ». Limites : données partielles selon les opérateurs présents en base, absence de jointure spatiale directe (adm2_pcode) si non renseignée, et contraintes d'énergie/routes en RDC.",
                        style={"margin": "0", "fontSize": "13px", "color": "#334155"},
                    ),
                ],
                style={"backgroundColor": "#F8FAFC", "border": "1px solid #E2E8F0", "borderRadius": "16px", "padding": "18px"},
            ),
        ]
    )


if __name__ == "__main__":
    app.run(debug=True)