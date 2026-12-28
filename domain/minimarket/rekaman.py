"""Rekam satu hari dari model yang sama dengan yang menghasilkan statistik."""

from domain.minimarket.model import ModelMinimarket
from inti.waktu import MENIT_PER_HARI


def rekam_sehari(skenario, hari: int, ulangan: int = 0) -> dict:
    """hari dihitung dari hari pertama pengukuran, mulai dari 1."""
    if not 1 <= hari <= skenario.eksperimen.hari_ukur:
        raise ValueError(f"hari harus 1 sampai {skenario.eksperimen.hari_ukur}")
    m = ModelMinimarket(skenario, ulangan, rekam_hari=hari)
    m.run_until((skenario.eksperimen.hari_pemanasan + hari) * MENIT_PER_HARI - 1e-6)
    return m.rekaman
