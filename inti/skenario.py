"""Baca, gabungkan, dan periksa file skenario."""

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

VERSI_SKEMA = 1
FOLDER = Path(__file__).resolve().parent.parent / "skenario"
KUNCI = {"versi_skema", "domain", "nama", "dasar", "terkalibrasi",
         "parameter", "kebijakan", "logika", "kejadian", "eksperimen"}
SUMBER = {"data", "literatur", "asumsi"}


class KesalahanSkenario(ValueError):
    """Skenario tidak bisa dipakai. Pesannya ditujukan untuk pengguna."""


class Ketat(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Eksperimen(Ketat):
    ulangan: int = Field(50, ge=1, le=1000)
    benih: int = Field(2026, ge=0)
    hari_pemanasan: int = Field(7, ge=0, le=60)
    hari_ukur: int = Field(28, ge=1, le=365)
    uji_rentang: dict[str, list[Any]] = {}


@dataclass
class Domain:
    nama: str
    Parameter: type[BaseModel]
    Kebijakan: type[BaseModel]
    Kejadian: Any
    Model: type
    kpi: dict[str, tuple[str, str, str]]  # kunci -> (label, satuan, arah baik)
    Logika: type[BaseModel] | None = None  # aturan agen yang ditulis sendiri, menggantikan bawaan


@dataclass
class Skenario:
    nama: str
    domain: str
    parameter: BaseModel
    sumber: dict[str, str]
    kebijakan: BaseModel
    kejadian: list
    eksperimen: Eksperimen
    mentah: dict
    terkalibrasi: bool = False
    peringatan: list[str] = field(default_factory=list)
    logika: BaseModel | None = None


def _nilai(isi):
    return isi["nilai"] if isinstance(isi, dict) and "nilai" in isi else isi


def _gabung(dasar: dict, anak: dict) -> dict:
    hasil = copy.deepcopy(dasar)
    hasil.update({k: v for k, v in anak.items()
                  if k in ("versi_skema", "domain", "nama", "kejadian")})
    hasil.setdefault("parameter", {})
    for nama, isi in (anak.get("parameter") or {}).items():
        lama = hasil["parameter"].get(nama)
        baru = isi if isinstance(isi, dict) else {"nilai": isi, "sumber": "asumsi"}
        if isinstance(lama, dict) and lama.get("sumber") == "data" and _nilai(lama) != _nilai(baru):
            hasil.setdefault("_dibuka", []).append(nama)
        hasil["parameter"][nama] = copy.deepcopy(baru)
    hasil.setdefault("kebijakan", {})
    for nama, isi in (anak.get("kebijakan") or {}).items():
        lama = hasil["kebijakan"].get(nama, {})
        if isinstance(isi, dict) and isi.get("aturan", lama.get("aturan")) == lama.get("aturan"):
            hasil["kebijakan"][nama] = {**lama, **isi}
        else:  # aturan berganti, pengaturan aturan lama tidak berlaku lagi
            hasil["kebijakan"][nama] = copy.deepcopy(isi)
    if anak.get("logika"):  # tiap bagian diganti utuh, null berarti kembali ke bawaan
        hasil["logika"] = {**(hasil.get("logika") or {}), **copy.deepcopy(anak["logika"])}
    hasil["eksperimen"] = {**(dasar.get("eksperimen") or {}), **(anak.get("eksperimen") or {})}
    return hasil


def baca_mentah(nama: str | Path, folder: Path = FOLDER, _jejak: tuple = ()) -> dict:
    """Baca file dan gabungkan dengan skenario dasarnya."""
    jalur = Path(nama)
    if jalur.suffix != ".yaml":
        jalur = folder / f"{nama}.yaml"
    if jalur in _jejak:
        raise KesalahanSkenario(f"Skenario '{jalur.stem}' merujuk dirinya sendiri lewat 'dasar'.")
    if not jalur.exists():
        raise KesalahanSkenario(f"Skenario '{jalur.stem}' tidak ditemukan di {jalur.parent}.")
    try:
        isi = yaml.safe_load(jalur.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise KesalahanSkenario(f"{jalur.name} bukan YAML yang valid: {e}") from e
    return rangkai(isi, folder, (*_jejak, jalur))


def rangkai(isi: dict, folder: Path = FOLDER, _jejak: tuple = ()) -> dict:
    if not isinstance(isi, dict):
        raise KesalahanSkenario("Isi skenario harus berupa pasangan nama dan nilai.")
    asing = set(isi) - KUNCI
    if asing:
        raise KesalahanSkenario(f"Bagian tidak dikenal: {', '.join(sorted(map(str, asing)))}.")
    for bagian in ("parameter", "kebijakan", "logika", "eksperimen"):
        if not isinstance(isi.get(bagian) or {}, dict):
            raise KesalahanSkenario(f"Bagian '{bagian}' harus berupa pasangan nama dan nilai.")
    if isi.get("dasar"):
        return _gabung(baca_mentah(isi["dasar"], folder, _jejak), isi)
    return copy.deepcopy(isi)


def ubah(mentah: dict, perubahan: dict[str, Any]) -> dict:
    """Terapkan perubahan seperti {'kapasitas_rak': 60, 'buka_kasir_kedua.ambang': 3}."""
    anak: dict = {"parameter": {}, "kebijakan": {}}
    for jalur, nilai in perubahan.items():
        kepala, _, ekor = jalur.partition(".")
        if ekor:
            if kepala not in mentah.get("kebijakan", {}):
                raise KesalahanSkenario(f"Kebijakan '{kepala}' tidak dikenal.")
            anak["kebijakan"].setdefault(kepala, {})[ekor] = nilai
        else:
            anak["parameter"][kepala] = nilai
    return _gabung(mentah, anak)


_PESAN = {
    "greater_than_equal": "minimal {ge}",
    "less_than_equal": "maksimal {le}",
    "greater_than": "harus lebih dari {gt}",
    "extra_forbidden": "nama ini tidak dikenal, periksa ejaannya",
    "missing": "wajib diisi",
    "int_parsing": "harus bilangan bulat",
    "int_from_float": "harus bilangan bulat",
    "int_type": "harus bilangan bulat",
    "float_parsing": "harus angka",
    "float_type": "harus angka",
    "finite_number": "harus angka terhingga",
    "literal_error": "pilihannya: {expected}",
    "union_tag_invalid": "pilihannya: {expected_tags}",
    "union_tag_not_found": "jenis atau aturannya belum ditulis",
}


def _terjemah(bagian: str, e: ValidationError) -> str:
    baris = []
    for g in e.errors():
        pesan = _PESAN.get(g["type"])
        if pesan:
            pesan = pesan.format(**g.get("ctx", {}))
        elif g["type"] == "value_error":
            pesan = str(g["ctx"]["error"])
        else:
            pesan = g["msg"]
        tempat = ".".join([bagian, *(str(x + 1) if isinstance(x, int) else x for x in g["loc"])])
        isi = g.get("input")
        tampil = f" (diisi {isi!r})" if isinstance(isi, (int, float, str)) else ""
        baris.append(f"{tempat}: {pesan}{tampil}")
    return "\n".join(baris)


def susun(mentah: dict) -> Skenario:
    """Periksa skenario gabungan dan ubah menjadi objek siap jalan."""
    from domain import ambil_domain

    if mentah.get("versi_skema") != VERSI_SKEMA:
        raise KesalahanSkenario(f"versi_skema harus {VERSI_SKEMA}.")
    d = ambil_domain(mentah.get("domain"))
    nilai, sumber, galat = {}, {}, []
    for nama, isi in mentah.get("parameter", {}).items():
        if isinstance(isi, dict):
            if set(isi) - {"nilai", "sumber"} or "nilai" not in isi:
                galat.append(f"parameter.{nama}: tulis sebagai angka atau {{nilai, sumber}}")
                continue
            sumber[nama] = isi.get("sumber", "asumsi")
            if sumber[nama] not in SUMBER:
                galat.append(f"parameter.{nama}: sumber harus salah satu dari {', '.join(sorted(SUMBER))}")
        else:
            sumber[nama] = "asumsi"
        nilai[nama] = _nilai(isi)
    bagian = {}
    for nama, adaptor, isi in (
        ("parameter", TypeAdapter(d.Parameter), nilai),
        ("kebijakan", TypeAdapter(d.Kebijakan), mentah.get("kebijakan", {})),
        ("kejadian", TypeAdapter(d.Kejadian), mentah.get("kejadian") or []),
        ("eksperimen", TypeAdapter(Eksperimen), mentah.get("eksperimen") or {}),
        *([("logika", TypeAdapter(d.Logika), mentah.get("logika") or {})] if d.Logika else []),
    ):
        try:
            bagian[nama] = adaptor.validate_python(isi)
        except ValidationError as e:
            galat.append(_terjemah(nama, e))
    if galat:
        raise KesalahanSkenario("\n".join(galat))

    peringatan = []
    akhir = bagian["eksperimen"].hari_ukur
    for i, k in enumerate(bagian["kejadian"], 1):
        if getattr(k, "hari", None) and k.hari > akhir:
            peringatan.append(f"Kejadian {i} ({k.jenis}) jatuh di hari {k.hari}, "
                              f"sesudah pengukuran berakhir di hari {akhir}.")
    terkalibrasi = bool(mentah.get("terkalibrasi", False))
    if mentah.get("_dibuka"):
        terkalibrasi = False
        peringatan.append("Di luar kondisi tervalidasi, parameter data diubah: "
                          + ", ".join(sorted(set(mentah["_dibuka"]))) + ".")
    return Skenario(nama=mentah.get("nama") or "Tanpa nama", domain=d.nama, sumber=sumber,
                    mentah=mentah, terkalibrasi=terkalibrasi, peringatan=peringatan, **bagian)


def muat(nama: str | Path, folder: Path = FOLDER) -> Skenario:
    return susun(baca_mentah(nama, folder))


def daftar(folder: Path = FOLDER) -> list[str]:
    return sorted(p.stem for p in folder.glob("*.yaml"))
