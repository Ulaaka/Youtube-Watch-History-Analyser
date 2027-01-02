import math
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from utils.helpers import week_and_day
from .theme import CHART_COLORS, CHART_THEME, MONTHS, NETWORKS_STYLE, NEUTRAL_LINE, SEQUENTIAL, COLOR_MAP, polish_graph


def create_bump_graph(df, x, entity, rank, top_n=16, highlight=(), spline=True):
    t = CHART_THEME
    unique_highlight = list(dict.fromkeys(highlight))
    colors = {e: COLOR_MAP.get(e, CHART_COLORS[i % len(CHART_COLORS)]) for i, e in enumerate(unique_highlight)}
    present = set(df[x].dropna())
    if isinstance(df[x].dtype, pd.CategoricalDtype):
        xs = [v for v in df[x].cat.categories if v in present]
    else:
        xs = sorted(present)
    df = df.assign(**{x: df[x].astype(object)})
    shown = df.loc[df[rank] <= top_n, entity].unique()
    fig = go.Figure()
    for e in sorted(shown, key=lambda e: e in colors):
        hl = e in colors
        r = df[df[entity] == e].set_index(x)[rank].reindex(xs)
        r = r.where(r <= top_n)
        c = colors.get(e, NEUTRAL_LINE)
        fig.add_trace(go.Scatter(
            x=xs, y=r, name=e, mode="lines+markers", connectgaps=False,
            line=dict(color=c, width=4 if hl else 2,
                      shape="spline" if spline else "linear", smoothing=0.7),
            marker=dict(color=c, size=11 if hl else 6,
                        line=dict(width=2 if hl else 0, color=t["surface"])),
            hovertemplate="<b>%{fullData.name}</b><br>Rank #%{y:.0f}<extra></extra>",
        ))
        for i, side, shift in ((0, "right", -12), (-1, "left", 12)):
            if pd.notna(r.iloc[i]):
                fig.add_annotation(
                    x=xs[i], y=r.iloc[i], text=e, xanchor=side, xshift=shift,
                    showarrow=False,
                    font=dict(color=c if hl else t["muted"], size=12 if hl else 11),
                )
    polish_graph(fig, grid=None, show_legend=False, margin=dict(l=40, r=40, t=40, b=40))
    fig.update_yaxes(range=[top_n + 0.7, 0.7], visible=False)
    fig.update_xaxes(tickvals=xs, showgrid=False)
    fig.update_layout(height=max(top_n * 25, 200))
    return fig


def create_tree_map_graph(df, constant, layer_list, value, color, hover_value=None, custom_col = None):
    t = CHART_THEME
    scale = [[0, CHART_COLORS[4]], [0.5, t["neutral"]], [1, CHART_COLORS[0]]]
    fig = px.treemap(
        df, path=[px.Constant(constant), *layer_list], values=value,
        color=color, hover_data=hover_value if hover_value else [],
        custom_data=[custom_col] if custom_col else None,
        color_continuous_scale=scale,
        color_continuous_midpoint=np.average(df[color], weights=df[value]) if df[value].sum() else 0,
    )
    fig.update_traces(
        marker=dict(cornerradius=0, line=dict(width=0)),
        tiling=dict(pad=3),
        root_color="rgba(0,0,0,0)"
    )
    return polish_graph(fig, grid=None, margin=dict(t=48, l=8, r=8, b=8))


def create_clock_graph(df):
    t = CHART_THEME
    s = df.set_index("hour")["Total Count"].reindex(range(24), fill_value=0)
    fig = go.Figure(go.Barpolar(
        r=s.values, theta=[h * 15 + 7.5 for h in s.index], width=15,
        hovertext=[f"{h}:00" for h in s.index],
        hovertemplate="%{hovertext}<br>%{r:,}<extra></extra>",
        marker=dict(color=s.values, colorscale=SEQUENTIAL,
                    line=dict(width=1.5, color=t["surface"])),
    ))
    fig.update_layout(polar=dict(
        bgcolor="rgba(0,0,0,0)",
        hole=0.2,
        angularaxis=dict(
            direction="clockwise", rotation=90, tickvals=list(range(0, 360, 45)),
            ticktext=[f"{h}:00" for h in range(0, 24, 3)],
            showline=False, gridcolor=t["grid"], tickfont=dict(size=11, color=t["muted"]),
        ),
        radialaxis=dict(showticklabels=False, showline=False, ticks="", gridcolor=t["grid"]),
    ))
    return polish_graph(fig, grid=None, show_legend=False, margin=dict(t=30, b=30, l=40, r=40))


def create_streaks_graph(graph_df, x_start, x_end, y_axis, chosen):
    figure = px.timeline(
        graph_df, x_start=x_start, x_end=x_end,
        y=y_axis, color=chosen,
        color_discrete_map=COLOR_MAP,
        color_continuous_scale=SEQUENTIAL,
        color_discrete_sequence=CHART_COLORS,
    )
    figure.update_traces(marker_cornerradius=0, marker_line_width=0)
    polish_graph(figure, grid="x", bargap=0.35)
    figure.update_yaxes(autorange="reversed", title=None)
    return figure


def create_calendar_heatmap_graph(df, date, value, colorscale="Blues", zmid=None):
    t = CHART_THEME
    VERTICAL_SPACE_DEFAULT = 0.04
    HEIGHT_DEFAULT = 180

    scale = SEQUENTIAL if colorscale in (None, "Blues") else colorscale

    s = df.set_index(pd.to_datetime(df[date]))[value]
    years = sorted(s.index.year.unique())
    if not years:
        return polish_graph(go.Figure(), grid=None)

    fig = make_subplots(
        rows=len(years),
        cols=1,
        vertical_spacing=min(VERTICAL_SPACE_DEFAULT, 0.15 / len(years))
    )

    for i, year in enumerate(years, start=1):
        days = pd.date_range(f"{year}-01-01", f"{year}-12-31")
        x, y = np.array([week_and_day(d) for d in days]).T

        fig.add_trace(go.Heatmap(
            x=x, y=y, z=np.zeros(len(days)),
            colorscale=[[0, t["empty"]], [1, t["empty"]]],
            showscale=False, xgap=3, ygap=3, hoverinfo="skip"
        ), i, 1)

        fig.add_trace(go.Heatmap(
            x=x, y=y, z=s.reindex(days),
            coloraxis="coloraxis", xgap=3, ygap=3,
            customdata=days.strftime("%Y-%m-%d"),
            text=days.strftime("%b %d, %Y"),
            hoverongaps=False,
            hovertemplate="%{text}: %{z}<extra></extra>"
        ), i, 1)

        fig.update_xaxes(
            tickvals=[week_and_day(pd.Timestamp(year, m, 15))[0]
                      for m in range(1, 13)],
            ticktext=MONTHS,
            side="top",
            row=i, col=1
        )

        fig.update_yaxes(
            tickvals=[0, 2, 4, 6],
            ticktext=["Mon", "Wed", "Fri", "Sun"],
            autorange="reversed",
            title_text=str(year),
            row=i, col=1
        )

    fig.update_layout(coloraxis=dict(colorscale=scale, cmid=zmid))
    return polish_graph(
        fig, grid=None, show_legend=False,
        height=max(HEIGHT_DEFAULT, 145 * len(years) + 50),
        autosize=True,
        margin=dict(l=55, r=20, t=40, b=20),
    )


def spread_layout(pos, sizes, width_px=1000, height_px=820, font_size=11, iters=600):
    nodes = list(sizes)
    cx = sorted(pos[n][0] for n in nodes)[len(nodes) // 2]
    cy = sorted(pos[n][1] for n in nodes)[len(nodes) // 2]
    off = {n: (pos[n][0] - cx, pos[n][1] - cy) for n in nodes}
    rmax = max(math.hypot(*v) for v in off.values()) or 1

    p = {}
    for n, (dx, dy) in off.items():
        r = math.hypot(dx, dy) / rmax
        k = r ** 0.5 / r if r else 0
        p[n] = [dx / rmax * k * width_px / 2, dy / rmax * k * height_px / 2]

    box = {}
    for n in nodes:
        r = sizes[n] / 2
        w = max(sizes[n], len(str(n)) * font_size * 0.6) + 8
        h = sizes[n] + font_size * 1.4 + 6
        box[n] = (w, h, (h - sizes[n]) / 2)

    for _ in range(iters):
        moved = False
        for i, a in enumerate(nodes):
            for b in nodes[i + 1:]:
                wa, ha, oa = box[a]
                wb, hb, ob = box[b]
                dx = p[b][0] - p[a][0]
                dy = (p[b][1] + ob) - (p[a][1] + oa)
                ox = (wa + wb) / 2 - abs(dx)
                oy = (ha + hb) / 2 - abs(dy)
                if ox <= 0 or oy <= 0:
                    continue
                axis, d, o = (0, dx, ox) if ox < oy else (1, dy, oy)
                push = (o / 2 + 0.5) * (1 if d >= 0 else -1)
                p[a][axis] -= push
                p[b][axis] += push
                moved = True
        if not moved:
            break
    return p


def create_cluster_graph(G, comm, ci, strength, max_s, pos, n_labels=None):
    t = CHART_THEME
    edge_widths = NETWORKS_STYLE["edge_widths"]
    color = CHART_COLORS[ci % len(CHART_COLORS)]
    H = G.subgraph(comm)
    nodes = list(H.nodes())
    s = {n: strength.get(n, 0) for n in nodes}
    sizes = {n: 8 + 22 * math.sqrt(s[n] / max_s) for n in nodes}
    ranked = sorted(nodes, key=s.get, reverse=True)
    labelled = set(ranked if n_labels is None else ranked[:n_labels])
    pos = spread_layout(pos, sizes)

    fig = go.Figure()

    buckets = [([], []) for _ in edge_widths]
    max_w = max((d.get("weight", 1) for *_, d in H.edges(data=True)), default=1) or 1
    for a, b, d in H.edges(data=True):
        i = min(
            len(edge_widths) - 1,
            int(len(edge_widths) * math.sqrt(d.get("weight", 1) / max_w)),
        )
        xs, ys = buckets[i]
        xs += [pos[a][0], pos[b][0], None]
        ys += [pos[a][1], pos[b][1], None]

    for width, (xs, ys) in zip(edge_widths, buckets):
        if not xs:
            continue
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="lines", hoverinfo="skip", showlegend=False,
            line=dict(width=width, color=NEUTRAL_LINE),
        ))

    fig.add_trace(go.Scatter(
        x=[pos[n][0] for n in nodes],
        y=[pos[n][1] for n in nodes],
        mode="markers+text",
        text=[str(n) if n in labelled else "" for n in nodes],
        textposition="top center",
        textfont=dict(size=11, color=t["text"]),
        hovertext=[f"{n}<br>strength: {s[n]:.1f}" for n in nodes],
        hoverinfo="text",
        marker=dict(
            color=color,
            opacity=0.9,
            size=[sizes[n] for n in nodes],
            line=dict(width=1.5, color=t["surface"]),
        ),
        showlegend=False,
        customdata=nodes
    ))

    polish_graph(fig, grid=None, show_legend=False, height=900, margin=dict(t=48, l=10, r=10, b=10))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x")
    return fig