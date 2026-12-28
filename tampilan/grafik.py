"""Grafik panel. Warna skenario tetap mengikuti urutan skenario di semua grafik."""

import plotly.graph_objects as go

WARNA = {
    "light": {"skenario": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"],
              "antrean": "#6a4ce2", "rak": "#f2a600",
              "teks": "#191919", "redup": "#666666", "kisi": "#e6e6e6", "dasar": "#ffffff"},
    "dark": {"skenario": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"],
             "antrean": "#9887ef", "rak": "#d28e05",
             "teks": "#efefef", "redup": "#9c9c9c", "kisi": "#333333", "dasar": "#191919"},
}
MAKS_SKENARIO = 5


def _rapi(g, w, tinggi, x="", y="", legenda=True):
    g.update_layout(
        height=tinggi, margin=dict(l=8, r=24, t=36 if legenda else 8, b=8), showlegend=legenda,
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(color=w["teks"])),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=w["teks"], size=13), separators=",.", barcornerradius=4)
    gaya = dict(gridcolor=w["kisi"], zeroline=False, automargin=True,
                title_font=dict(color=w["redup"], size=12), tickfont=dict(color=w["redup"]))
    g.update_xaxes(title=x, **gaya)
    g.update_yaxes(title=y, **gaya)
    return g


def sebab_hilang(ringkas, nama, w):
    """Batang bertumpuk: unit hilang per hari menurut sebabnya."""
    t = ringkas.pivot(index="skenario", columns="kpi", values="rata").loc[nama]
    g = go.Figure()
    for kunci, label, warna in (("hilang_rak_per_hari", "Rak kosong", w["rak"]),
                                ("hilang_antrean_per_hari", "Antrean", w["antrean"])):
        g.add_bar(y=nama, x=t[kunci], name=label, orientation="h", width=0.5,
                  marker=dict(color=warna, line=dict(color=w["dasar"], width=2)),
                  hovertemplate="%{y}<br>" + label + ": %{x:.1f} unit/hari<extra></extra>")
    total = t["hilang_rak_per_hari"] + t["hilang_antrean_per_hari"]
    g.add_scatter(y=nama, x=total, mode="text", text=[f" {v:.1f}".replace(".", ",") for v in total],
                  textposition="middle right", cliponaxis=False, showlegend=False, hoverinfo="skip",
                  textfont=dict(color=w["teks"]))
    g.update_layout(barmode="stack", legend_traceorder="normal")
    _rapi(g, w, 90 + 44 * len(nama), x="unit per hari")
    g.update_xaxes(range=[0, max(total.max() * 1.15, 1)])
    g.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(color=w["teks"]))
    return g


def garis(tabel, x, y, nama, w, judul_x, judul_y, satuan, selang=None, tinggi=320):
    g = go.Figure()
    for i, n in enumerate(nama):
        t = tabel[tabel.skenario == n]
        g.add_scatter(x=t[x], y=t[y], name=n, mode="lines+markers" if selang else "lines",
                      # Garis pertama lebih tebal supaya tetap terlihat saat berimpit.
                      line=dict(color=w["skenario"][i], width=2 if i or selang else 5), marker=dict(size=8),
                      error_y=dict(array=t[selang], thickness=1, width=4) if selang else None,
                      hovertemplate="%{y:,.2f} " + satuan)
    g.update_layout(hovermode="x unified")
    _rapi(g, w, tinggi, judul_x, judul_y, legenda=len(nama) > 1)
    g.update_yaxes(rangemode="tozero")
    return g
