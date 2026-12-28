"""Daftar domain. Tambahkan domain baru di ambil_domain."""

from inti.skenario import Domain, KesalahanSkenario

_NAMA = ("minimarket",)


def ambil_domain(nama: str | None) -> Domain:
    if nama == "minimarket":
        from domain.minimarket import DOMAIN
        return DOMAIN
    raise KesalahanSkenario(f"Domain '{nama}' belum ada. Yang tersedia: {', '.join(_NAMA)}.")
