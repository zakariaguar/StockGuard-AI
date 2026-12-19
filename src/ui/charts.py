import plotly.graph_objects as go
import streamlit as st

from .language import t

PALETTE = ["#0d9488", "#4378DC", "#e69227", "#D55262", "#755aca"]


def chart(fig, height=300, legend=True):
    for n, trace in enumerate(fig.data):
        if trace.type == "bar" and isinstance(trace.marker.color, str) and trace.marker.color in ("#636efa","#EF553B","#00cc96","#ab63fa"):
            trace.marker.color = PALETTE[n % len(PALETTE)]
    fig.update_layout(template="plotly_white", colorway=PALETTE, height=height,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Segoe UI, Arial", color="#405269", size=12),
                      margin=dict(t=15, l=5, b=4, r=12), showlegend=legend,
                      legend=dict(orientation="h", y=-.18, x=0, title_text=""))
    fig.update_xaxes(showgrid=False, title=None, automargin=True)
    fig.update_yaxes(gridcolor="#e9eef4", zeroline=False, title=None, automargin=True)
    st.plotly_chart(fig, theme=None, width="stretch", config={"displayModeBar": False})


def timeline(history, future, test=None):
    fig = go.Figure()
    fig.add_scatter(x=list(history), y=list(history.values()), mode="lines",
                    name=t("Ventes observées"), line=dict(color="#087f77", width=2.3),
                    fill="tozeroy", fillcolor="rgba(20,184,166,.10)")
    if test:
        fig.add_scatter(x=list(test), y=list(test.values()), mode="lines", name=t("Test"),
                        line=dict(color="#c27812", dash="dot"))
    if future:
        fig.add_scatter(x=list(future), y=list(future.values()), mode="lines", name=t("Prévision"),
                        line=dict(color="#386bd3", dash="dash", width=2.4), fill="tozeroy",
                        fillcolor="rgba(59,130,246,.09)")
    fig.update_layout(hovermode="x unified")
    chart(fig, 272)


def ranking(pairs, color=0):
    pairs = sorted(pairs, key=lambda v: v[1])[-7:]
    fig = go.Figure(go.Bar(x=[float(v) for _, v in pairs], y=[str(k) for k, _ in pairs],
                           marker_color=PALETTE[color], orientation="h", texttemplate="%{x:,.1f}"))
    fig.update_yaxes(type="category")
    chart(fig, 260, False)


def ring(parts, total):
    fig = go.Figure(go.Pie(labels=list(parts), values=list(parts.values()), hole=.73, sort=False,
                          marker=dict(colors=["#db5162", "#ea9c31", "#467add", "#12a392", "#94a3b8"],
                                      line=dict(color="#ffffff", width=2)), textinfo="none"))
    fig.add_annotation(text=f"<b>{total}</b>", x=.5, y=.5, showarrow=False, font_size=27)
    chart(fig, 165, False)
