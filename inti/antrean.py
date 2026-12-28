"""Satu antrean FIFO yang dilayani beberapa petugas."""

from collections import deque


class Antrean:
    def __init__(self):
        self._isi = deque()

    def __len__(self) -> int:
        return len(self._isi)

    def masuk(self, siapa, waktu: float) -> None:
        self._isi.append((siapa, waktu))

    def berikutnya(self):
        """Keluarkan yang terdepan sebagai (siapa, waktu mulai antre)."""
        return self._isi.popleft()
