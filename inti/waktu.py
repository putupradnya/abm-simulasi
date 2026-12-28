"""Waktu simulasi dalam menit sejak 00.00 hari ke-0."""

MENIT_PER_HARI = 1440


class JamBuka:
    def __init__(self, buka: float, tutup: float):
        self.buka = buka * 60
        self.tutup = tutup * 60
        self.lama = self.tutup - self.buka

    @staticmethod
    def hari(t: float) -> int:
        return int(t // MENIT_PER_HARI)

    @staticmethod
    def jam(t: float) -> float:
        """Jam dalam hari, 0 sampai 24."""
        return (t % MENIT_PER_HARI) / 60

    def menit_buka_sampai(self, t: float) -> float:
        """Jumlah menit buka dari awal simulasi sampai t."""
        hari, sisa = divmod(t, MENIT_PER_HARI)
        return hari * self.lama + min(max(sisa - self.buka, 0), self.lama)

    def menit_buka(self, t1: float, t2: float) -> float:
        return self.menit_buka_sampai(t2) - self.menit_buka_sampai(t1)
