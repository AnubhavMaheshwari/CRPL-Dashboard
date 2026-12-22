"""Interactive Plotly visual components for the CRPL recovery dashboard."""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from tracker import CR, NET, group_table

PALETTE = {
    "bg": "rgba(0,0,0,0)",
    "grid": "rgba(148, 163, 184, 0.12)",
    "text": "#EDF4FF",
    "muted": "#94A3B8",
    "blue": "#83B6FF",
    "blue_soft": "rgba(131, 182, 255, 0.45)",
    "emerald": "#34D399",
    "emerald_soft": "rgba(52, 211, 153, 0.78)",
    "amber": "#FBBF24",
    "coral": "#F87171",
    "violet": "#A78BFA",
    "cyan": "#38BDF8",
    "hover_bg": "#0F172A",
    "hover_border": "#334155",
}

POSITION_COLORS = {
    "Expired": "#F87171",
    "Current": "#FBBF24",
    "Upcoming": "#83B6FF",
    "Undated": "#94A3B8",
}


def _style_fig(fig, height=360, title=None, margin=None):
    """Apply consistent dark-theme typography, gridlines, and hover styling."""
    fig.update_layout(
        height=height,
        title=dict(text=title, font=dict(size=14, color=PALETTE["text"]), x=0, xanchor="left") if title else None,
        paper_bgcolor=PALETTE["bg"],
        plot_bgcolor=PALETTE["bg"],
        font=dict(color=PALETTE["text"], family="Inter, Segoe UI, sans-serif", size=12),
        margin=margin or dict(l=12, r=12, t=44 if title else 24, b=16),
        hoverlabel=dict(
            bgcolor=PALETTE["hover_bg"],
            bordercolor=PALETTE["hover_border"],
            font=dict(color=PALETTE["text"], size=12),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
            font=dict(size=11, color=PALETTE["muted"]),
        ),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, tickfont=dict(color=PALETTE["muted"], size=11))
    fig.update_yaxes(
        gridcolor=PALETTE["grid"],
        zerolinecolor=PALETTE["grid"],
        tickfont=dict(color=PALETTE["muted"], size=11),
    )
    return fig


def _empty_fig(message, height=340):
    """Return a clean placeholder figure when a filtered view has no plottable data."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(color=PALETTE["muted"], size=13),
    )
    _style_fig(fig, height=height)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def timeline_chart(d, granularity, asof):
    """Grouped bar chart of Schedule vs Grand Receipt with Recovery % overlay by Quarter or Month."""
    summary = group_table(d, granularity, asof)
    if summary.empty:
        return _empty_fig("No period data available.")

    x_vals = summary[granularity].tolist()
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    custom = list(
        zip(
            summary["Position"],
            summary["Count"],
            summary["Deposit"],
            summary[NET],
            summary["Recovery %"].fillna(0),
        )
    )

    fig.add_trace(
        go.Bar(
            name="Schedule (₹ Cr)",
            x=x_vals,
            y=summary["Schedule"],
            marker_color=PALETTE["blue_soft"],
            marker_line=dict(color=PALETTE["blue"], width=1),
            customdata=custom,
            hovertemplate=(
                "<b>%{x}</b> (%{customdata[0]})<br>"
                "Schedules: %{customdata[1]:,}<br>"
                "Schedule: ₹%{y:,.2f} Cr<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    fig.add_trace(
        go.Bar(
            name="Grand Receipt (₹ Cr)",
            x=x_vals,
            y=summary["Receipt"],
            marker_color=PALETTE["emerald_soft"],
            customdata=custom,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Receipt: ₹%{y:,.2f} Cr<br>"
                "Deposit: ₹%{customdata[2]:,.2f} Cr<br>"
                "Net Pending: ₹%{customdata[3]:,.2f} Cr<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    fig.add_trace(
        go.Scatter(
            name="Recovery %",
            x=x_vals,
            y=summary["Recovery %"],
            mode="lines+markers",
            line=dict(color=PALETTE["amber"], width=2.4),
            marker=dict(size=7, color=PALETTE["amber"], line=dict(width=1, color="#101721")),
            hovertemplate="<b>%{x}</b><br>Recovery: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.update_layout(barmode="group", bargap=0.22, bargroupgap=0.08)
    _style_fig(fig, height=370)
    fig.update_yaxes(title_text="Amount (₹ Cr)", title_font=dict(size=11, color=PALETTE["muted"]), secondary_y=False)
    fig.update_yaxes(
        title_text="Recovery %",
        title_font=dict(size=11, color=PALETTE["amber"]),
        showgrid=False,
        ticksuffix="%",
        secondary_y=True,
    )
    if len(x_vals) > 8:
        fig.update_xaxes(tickangle=-30)
    return fig


def recovery_waterfall_chart(d):
    """Waterfall bridge from receipt components to Grand Receipt and Net Payable Pending."""
    if d.empty:
        return _empty_fig("No schedules in current selection.")

    t = d.sum(numeric_only=True)
    ext = float(t.V + t.AB) / CR
    soa = float(t.AI) / CR
    rep_pick = float(t.AO + t.AR) / CR
    dep = float(t.Q) / CR
    grand = float(t.AS) / CR
    net = float(t.AV) / CR

    labels = ["Extensions<br>(A + B)", "Sale of<br>Assets", "Repair +<br>Pickup", "Grand<br>Receipt", "Less:<br>Deposit", "Net Payable<br>Pending"]
    measures = ["relative", "relative", "relative", "total", "relative", "total"]
    values = [ext, soa, rep_pick, 0, -dep, 0]
    display_vals = [ext, soa, rep_pick, grand, -dep, net]
    text_labels = [f"₹{v:+,.2f} Cr" if m == "relative" else f"₹{v:,.2f} Cr" for v, m in zip(display_vals, measures)]

    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=labels,
            y=values,
            text=text_labels,
            textposition="outside",
            textfont=dict(size=11, color=PALETTE["text"]),
            connector=dict(line=dict(color="rgba(148, 163, 184, 0.3)", width=1, dash="dot")),
            increasing=dict(marker=dict(color=PALETTE["emerald"])),
            decreasing=dict(marker=dict(color=PALETTE["coral"])),
            totals=dict(marker=dict(color=PALETTE["blue"])),
            customdata=display_vals,
            hovertemplate="<b>%{x}</b><br>Amount: ₹%{customdata:,.2f} Cr<extra></extra>",
        )
    )
    _style_fig(fig, height=370, margin=dict(l=12, r=12, t=34, b=16))
    fig.update_layout(showlegend=False)
    fig.update_yaxes(title_text="₹ Crore", title_font=dict(size=11, color=PALETTE["muted"]))
    # Give headroom for outside labels
    max_v = max(abs(grand), abs(net), ext + soa + rep_pick, 0.1)
    min_v = min(0, net, -dep)
    fig.update_yaxes(range=[min_v * 1.25 - 0.05 * max_v, max_v * 1.22])
    return fig


def top_clients_chart(d, top_n=10, mode="Largest schedule"):
    """Horizontal bar comparison of Schedule, Receipt, and Net Pending for top clients."""
    if d.empty:
        return _empty_fig("No client data available.")

    g = d.groupby("C", dropna=False).agg(
        Count=("D", "size"),
        Schedule=("K", "sum"),
        Receipt=("AS", "sum"),
        Deposit=("Q", "sum"),
        Net=("AV", "sum"),
    )
    for col in ("Schedule", "Receipt", "Deposit", "Net"):
        g[col] = g[col] / CR
    g["Recovery %"] = 100 * g["Receipt"] / g["Schedule"].where(g["Schedule"].ne(0))

    if mode == "Worst shortfall":
        g = g.sort_values("Net", ascending=True).head(top_n)
    elif mode == "Highest net payable":
        g = g.sort_values("Net", ascending=False).head(top_n)
    else:
        g = g.sort_values("Schedule", ascending=False).head(top_n)

    g = g.reset_index()
    # Truncate very long client names on axis while keeping full name in hover
    short_names = [name if len(name) <= 28 else name[:25] + "..." for name in g["C"]]
    custom = list(zip(g["C"], g["Count"], g["Deposit"], g["Net"], g["Recovery %"].fillna(0)))

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Schedule (₹ Cr)",
            y=short_names,
            x=g["Schedule"],
            orientation="h",
            marker_color=PALETTE["blue_soft"],
            marker_line=dict(color=PALETTE["blue"], width=1),
            customdata=custom,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Schedules: %{customdata[1]:,}<br>"
                "Schedule: ₹%{x:,.2f} Cr<br>"
                "Recovery: %{customdata[4]:.1f}%<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Bar(
            name="Grand Receipt (₹ Cr)",
            y=short_names,
            x=g["Receipt"],
            orientation="h",
            marker_color=PALETTE["emerald_soft"],
            customdata=custom,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Receipt: ₹%{x:,.2f} Cr<br>"
                "Deposit: ₹%{customdata[2]:,.2f} Cr<br>"
                "Net Pending: ₹%{customdata[3]:,.2f} Cr<extra></extra>"
            ),
        )
    )

    fig.update_layout(barmode="group", bargap=0.25)
    height = max(320, 38 * len(g) + 80)
    _style_fig(fig, height=height, margin=dict(l=8, r=16, t=36, b=16))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=True, gridcolor=PALETTE["grid"], title_text="₹ Crore", title_font=dict(size=11, color=PALETTE["muted"]))
    return fig


def client_risk_scatter(d):
    """Bubble scatter of clients: Schedule Exposure vs Recovery %, colored by Net Pending sign."""
    if d.empty:
        return _empty_fig("No client data available.")

    g = (
        d.groupby("C", dropna=False)
        .agg(Count=("D", "size"), Schedule=("K", "sum"), Receipt=("AS", "sum"), Deposit=("Q", "sum"), Net=("AV", "sum"))
        .reset_index()
    )
    g = g[g["Schedule"] > 0].copy()
    if g.empty:
        return _empty_fig("No clients with non-zero schedule amount.")

    for col in ("Schedule", "Receipt", "Deposit", "Net"):
        g[col] = g[col] / CR
    g["Recovery %"] = 100 * g["Receipt"] / g["Schedule"]
    g["Net Status"] = g["Net"].apply(lambda v: "Negative net (< 0)" if v < 0 else "Positive / zero net")

    fig = go.Figure()
    max_count = max(g["Count"].max(), 1)
    for label, color in [("Positive / zero net", PALETTE["emerald"]), ("Negative net (< 0)", PALETTE["coral"])]:
        sub = g[g["Net Status"] == label]
        if sub.empty:
            continue
        sizes = 10 + 26 * (sub["Count"] / max_count) ** 0.5
        custom = list(zip(sub["C"], sub["Count"], sub["Receipt"], sub["Deposit"], sub["Net"]))
        fig.add_trace(
            go.Scatter(
                name=label,
                x=sub["Schedule"],
                y=sub["Recovery %"],
                mode="markers",
                marker=dict(
                    size=sizes,
                    color=color,
                    opacity=0.82,
                    line=dict(width=1, color="#101721"),
                ),
                customdata=custom,
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Schedules: %{customdata[1]:,}<br>"
                    "Schedule: ₹%{x:,.2f} Cr<br>"
                    "Receipt: ₹%{customdata[2]:,.2f} Cr<br>"
                    "Deposit: ₹%{customdata[3]:,.2f} Cr<br>"
                    "Net Pending: ₹%{customdata[4]:,.2f} Cr<br>"
                    "Recovery: %{y:.1f}%<extra></extra>"
                ),
            )
        )

    fig.add_hline(y=100, line_dash="dash", line_color="rgba(251, 191, 36, 0.55)", line_width=1.2)
    _style_fig(fig, height=390)
    fig.update_xaxes(showgrid=True, gridcolor=PALETTE["grid"], title_text="Schedule Amount (₹ Cr)", title_font=dict(size=11, color=PALETTE["muted"]))
    fig.update_yaxes(title_text="Recovery %", ticksuffix="%", title_font=dict(size=11, color=PALETTE["muted"]))
    return fig


def breakdown_bar_chart(d, col, label_name, horizontal=True):
    """Compare Schedule, Grand Receipt, and Net Pending across a categorical dimension."""
    if d.empty or col not in d.columns:
        return _empty_fig(f"No {label_name.lower()} data available.")

    work = d.copy()
    work[col] = work[col].fillna("Unspecified").astype(str).str.strip().replace("", "Unspecified")
    g = (
        work.groupby(col, dropna=False)
        .agg(Count=("D", "size"), Schedule=("K", "sum"), Receipt=("AS", "sum"), Net=("AV", "sum"))
        .reset_index()
    )
    for m in ("Schedule", "Receipt", "Net"):
        g[m] = g[m] / CR
    g["Recovery %"] = 100 * g["Receipt"] / g["Schedule"].where(g["Schedule"].ne(0))
    if col == "A":
        g = g.sort_values(col)
    else:
        g = g.sort_values("Schedule", ascending=False).head(12)

    cats = g[col].tolist()
    custom = list(zip(g["Count"], g["Recovery %"].fillna(0), g["Net"]))
    fig = go.Figure()

    for name, metric, color in [
        ("Schedule (₹ Cr)", "Schedule", PALETTE["blue_soft"]),
        ("Grand Receipt (₹ Cr)", "Receipt", PALETTE["emerald_soft"]),
        ("Net Pending (₹ Cr)", "Net", PALETTE["amber"]),
    ]:
        kwargs = dict(
            name=name,
            marker_color=color,
            customdata=custom,
            hovertemplate=(
                f"<b>%{{{'y' if horizontal else 'x'}}}</b><br>"
                f"{name}: ₹%{{{'x' if horizontal else 'y'}:,.2f}} Cr<br>"
                "Schedules: %{customdata[0]:,}<br>"
                "Recovery: %{customdata[1]:.1f}%<extra></extra>"
            ),
        )
        if horizontal:
            fig.add_trace(go.Bar(y=cats, x=g[metric], orientation="h", **kwargs))
        else:
            fig.add_trace(go.Bar(x=cats, y=g[metric], **kwargs))

    fig.update_layout(barmode="group", bargap=0.22)
    height = max(320, 38 * len(g) + 80) if horizontal else 350
    _style_fig(fig, height=height)
    if horizontal:
        fig.update_yaxes(autorange="reversed", showgrid=False)
        fig.update_xaxes(showgrid=True, gridcolor=PALETTE["grid"], title_text="₹ Crore", title_font=dict(size=11, color=PALETTE["muted"]))
    else:
        fig.update_yaxes(title_text="₹ Crore", title_font=dict(size=11, color=PALETTE["muted"]))
    return fig


def receipt_mix_donut(d):
    """Donut chart showing Grand Receipt split across Extensions, Sale of Assets, and Repair + Pickup."""
    if d.empty:
        return _empty_fig("No receipt data available.")
    t = d.sum(numeric_only=True)
    parts = [
        ("Extensions (A + B)", max(float(t.V + t.AB), 0.0), PALETTE["violet"]),
        ("Sale of Assets (SOA)", max(float(t.AI), 0.0), PALETTE["cyan"]),
        ("Repair + Pickup", max(float(t.AO + t.AR), 0.0), PALETTE["emerald"]),
    ]
    total = sum(v for _, v, _ in parts)
    if total <= 0:
        return _empty_fig("Total Grand Receipt is ₹0.00 Cr in this selection.")

    labels = [p[0] for p in parts]
    values = [p[1] / CR for p in parts]
    colors = [p[2] for p in parts]

    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.58,
            marker=dict(colors=colors, line=dict(color="#101721", width=2)),
            textinfo="percent",
            textfont=dict(size=12, color=PALETTE["text"]),
            hovertemplate="<b>%{label}</b><br>₹%{value:,.2f} Cr (%{percent})<extra></extra>",
        )
    )
    fig.add_annotation(
        text=f"<b>₹{total / CR:,.2f} Cr</b><br><span style='font-size:11px;color:#94A3B8'>Grand Receipt</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=15, color=PALETTE["text"]),
    )
    _style_fig(fig, height=340, margin=dict(l=12, r=12, t=36, b=16))
    fig.update_layout(legend=dict(orientation="h", y=-0.06, x=0.5, xanchor="center"))
    return fig


def deposit_utilization_chart(d):
    """Summary bar comparing Deposit Amount (Q), Adjusted (AJ), and Balance (Q - AJ)."""
    if d.empty:
        return _empty_fig("No deposit data available.")
    t = d.sum(numeric_only=True)
    q = float(t.Q) / CR
    aj = float(t.AJ) / CR
    bal = float(t.Q - t.AJ) / CR
    if q == 0 and aj == 0:
        return _empty_fig("No deposits or adjustments recorded in this selection.")

    cats = ["Deposit Amount (Q)", "Adjusted (AJ)", "Deposit Balance (Q − AJ)"]
    vals = [q, aj, bal]
    colors = [PALETTE["blue"], PALETTE["violet"], PALETTE["emerald"] if bal >= 0 else PALETTE["coral"]]
    fig = go.Figure(
        go.Bar(
            x=cats,
            y=vals,
            marker_color=colors,
            text=[f"₹{v:,.2f} Cr" for v in vals],
            textposition="outside",
            textfont=dict(size=11, color=PALETTE["text"]),
            hovertemplate="<b>%{x}</b><br>₹%{y:,.2f} Cr<extra></extra>",
        )
    )
    _style_fig(fig, height=340, margin=dict(l=12, r=12, t=36, b=16))
    fig.update_layout(showlegend=False)
    max_v = max([abs(v) for v in vals] + [0.1])
    min_v = min(0, bal)
    fig.update_yaxes(title_text="₹ Crore", range=[min_v * 1.25 - 0.05 * max_v, max_v * 1.22], title_font=dict(size=11, color=PALETTE["muted"]))
    return fig


def negative_schedules_chart(d, top_n=12):
    """Horizontal shortfall chart for schedules where Net Payable Pending < 0."""
    neg = d[d["AV"] < 0].sort_values("AV", ascending=True).head(top_n).copy()
    if neg.empty:
        return _empty_fig("Zero negative-net schedules in the current selection.")

    neg["Label"] = neg.apply(
        lambda r: f"{r['D']} · {r['C'][:18] + '…' if len(r['C']) > 18 else r['C']}", axis=1
    )
    neg["NetCr"] = neg["AV"] / CR
    neg["NetL"] = neg["AV"] / 100_000
    custom = list(zip(neg["D"], neg["C"], neg["AV"], neg["K"] / CR, neg["AS"] / CR, neg["Q"] / CR))

    fig = go.Figure(
        go.Bar(
            y=neg["Label"],
            x=neg["NetCr"],
            orientation="h",
            marker_color=PALETTE["coral"],
            customdata=custom,
            hovertemplate=(
                "<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                "Net Pending: ₹%{customdata[2]:,.0f} (₹%{x:,.3f} Cr)<br>"
                "Schedule: ₹%{customdata[3]:,.2f} Cr | Receipt: ₹%{customdata[4]:,.2f} Cr<br>"
                "Deposit: ₹%{customdata[5]:,.2f} Cr<extra></extra>"
            ),
        )
    )
    height = max(320, 34 * len(neg) + 70)
    _style_fig(fig, height=height, margin=dict(l=8, r=16, t=28, b=16))
    fig.update_layout(showlegend=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=True, gridcolor=PALETTE["grid"], title_text="Net Shortfall (₹ Cr)", title_font=dict(size=11, color=PALETTE["muted"]))
    return fig


def recovery_tier_chart(d):
    """Distribution of schedules across Recovery % tiers."""
    if d.empty:
        return _empty_fig("No schedules available.")

    work = d.copy()
    rec = (work["AS"] / work["K"].where(work["K"].ne(0))) * 100

    def _bucket(val):
        if pd.isna(val):
            return "Zero schedule"
        if val <= 0:
            return "0% or negative"
        if val < 50:
            return "1% – 50%"
        if val < 80:
            return "50% – 80%"
        if val < 100:
            return "80% – 100%"
        if val <= 120:
            return "100% – 120%"
        return "> 120%"

    order = ["Zero schedule", "0% or negative", "1% – 50%", "50% – 80%", "80% – 100%", "100% – 120%", "> 120%"]
    work["Tier"] = rec.map(_bucket)
    g = work.groupby("Tier").agg(Count=("D", "size"), Schedule=("K", "sum")).reindex(order).dropna(how="all").fillna(0)
    g["ScheduleCr"] = g["Schedule"] / CR

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            name="Schedules (count)",
            x=g.index.tolist(),
            y=g["Count"],
            marker_color=PALETTE["blue_soft"],
            marker_line=dict(color=PALETTE["blue"], width=1),
            hovertemplate="<b>%{x}</b><br>Schedules: %{y:,}<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="Schedule Value (₹ Cr)",
            x=g.index.tolist(),
            y=g["ScheduleCr"],
            mode="lines+markers",
            line=dict(color=PALETTE["amber"], width=2.2),
            marker=dict(size=7, color=PALETTE["amber"]),
            hovertemplate="<b>%{x}</b><br>Schedule Value: ₹%{y:,.2f} Cr<extra></extra>",
        ),
        secondary_y=True,
    )
    _style_fig(fig, height=340)
    fig.update_yaxes(title_text="Schedule Count", title_font=dict(size=11, color=PALETTE["muted"]), secondary_y=False)
    fig.update_yaxes(title_text="Schedule Value (₹ Cr)", showgrid=False, title_font=dict(size=11, color=PALETTE["amber"]), secondary_y=True)
    return fig
