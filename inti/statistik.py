import numpy as np
import pandas as pd
from scipy import stats


def selang(nilai, tingkat: float = 0.95) -> tuple[float, float]:
    """Rata-rata dan setengah lebar selang kepercayaan."""
    x = np.asarray(nilai, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return float("nan"), float("nan")
    if len(x) == 1:
        return float(x[0]), float("nan")
    galat = x.std(ddof=1) / np.sqrt(len(x))
    return float(x.mean()), float(stats.t.ppf(0.5 + tingkat / 2, len(x) - 1) * galat)


def ringkas(df: pd.DataFrame, kpi: list[str]) -> pd.DataFrame:
    """Satu baris per skenario dan KPI. df berisi satu baris per ulangan."""
    baris = []
    for nama, grup in df.groupby("skenario", sort=False):
        for k in kpi:
            rata, lebar = selang(grup[k])
            baris.append({"skenario": nama, "kpi": k, "rata": rata, "selang": lebar})
    return pd.DataFrame(baris)


def bandingkan(df: pd.DataFrame, acuan: str, kpi: list[str]) -> pd.DataFrame:
    """Selisih berpasangan (per nomor ulangan) terhadap skenario acuan."""
    dasar = df[df.skenario == acuan].set_index("ulangan")
    baris = []
    for nama, grup in df.groupby("skenario", sort=False):
        if nama == acuan:
            continue
        g = grup.set_index("ulangan")
        for k in kpi:
            rata, lebar = selang((g[k] - dasar[k]).dropna())
            baris.append({"skenario": nama, "kpi": k, "selisih": rata, "selang": lebar,
                          "jelas": bool(abs(rata) > lebar)})
    return pd.DataFrame(baris)
