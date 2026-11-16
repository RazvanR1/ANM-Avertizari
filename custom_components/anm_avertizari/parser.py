"""Parse the ANM (meteoromania.ro) warning XML files. No Home Assistant imports here."""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo
from functools import cached_property

from .const import (
    COUNTIES,
    LEVEL_GREEN,
    LEVEL_ORANGE,
    LEVEL_RED,
    LEVEL_YELLOW,
    LEVELS,
    PHENOMENA,
    SOURCE_GENERAL,
    SOURCE_NOWCASTING,
)
from .geo import Polygon, contains, parse_multipolygon

KIND_INFO = "informare"
KIND_WATCH = "atentionare"
KIND_WARNING = "avertizare"

MONTHS = {
    "ianuarie": 1, "februarie": 2, "martie": 3, "aprilie": 4, "mai": 5, "iunie": 6,
    "iulie": 7, "august": 8, "septembrie": 9, "octombrie": 10, "noiembrie": 11, "decembrie": 12,
}  # fmt: skip

# Per-area "culoare": 0 = only outlined on the map, 1+ = coloured (affected).
# Values above 1 are read as the level of that area.
_AREA_LEVEL = {1: LEVEL_YELLOW, 2: LEVEL_ORANGE, 3: LEVEL_RED}
# Message "culoare" is 0-based.
_MESSAGE_LEVEL = {0: LEVEL_YELLOW, 1: LEVEL_ORANGE, 2: LEVEL_RED}


# --------------------------------------------------------------------------- text


def normalize(text: str | None) -> str:
    """Lowercase without diacritics; keeps the length of the string."""
    if not text:
        return ""
    return "".join(_norm_char(c) for c in text)


def _norm_char(ch: str) -> str:
    base = unicodedata.normalize("NFD", ch)[0]
    return base.lower() if len(base.lower()) == 1 else ch


def html_to_text(raw: str | None) -> str:
    """ANM text is HTML, sometimes escaped twice. Returns plain text with line breaks."""
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text).replace("\xa0", " ").replace("\r", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def level_from_name(name: str | None) -> str | None:
    norm = normalize(name).strip()
    for level in (LEVEL_RED, LEVEL_ORANGE, LEVEL_YELLOW):
        if norm.startswith(level):
            return level
    return None


def max_level(*levels: str | None) -> str:
    present = [lv for lv in levels if lv in LEVELS]
    return max(present, key=LEVELS.index) if present else LEVEL_GREEN


def classify(text: str) -> list[str]:
    """Phenomena mentioned in a Romanian warning text."""
    norm = normalize(text)
    found = []
    for key, stems in PHENOMENA.items():
        for stem in stems:
            if re.search(r"(?<![a-z])" + re.escape(stem), norm):
                found.append(key)
                break
    return found


# ---------------------------------------------------------------------- intervals

_POINT = re.compile(
    r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?"
    r"[^0-9\n]{0,25}?\bor(?:a|ele)\s*(\d{1,2})(?:[:.](\d{2}))?"
)
_TRAILING_HOUR = re.compile(r"[–—-]\s*(?:pana\s+)?(?:la\s+)?\bora\s*(\d{1,2})(?:[:.](\d{2}))?")


def parse_interval(
    text: str | None, ref: datetime | None, tz: tzinfo
) -> tuple[datetime, datetime] | None:
    """'17 noiembrie, ora 06 – 18 noiembrie, ora 10' -> (start, end) in tz."""
    norm = normalize(text)
    if not norm:
        return None
    points = list(_POINT.finditer(norm))
    if not points:
        return None
    start = _to_dt(points[0], ref, tz)
    if start is None:
        return None
    end = None
    if len(points) >= 2:
        end = _to_dt(points[1], start, tz)
    else:
        tail = _TRAILING_HOUR.search(norm, points[0].end())
        if tail:
            end = _at_hour(start, int(tail.group(1)), int(tail.group(2) or 0))
            if end <= start:
                end += timedelta(days=1)
    if end is None or end <= start:
        return None
    return start, end


def _to_dt(m: re.Match, ref: datetime | None, tz: tzinfo) -> datetime | None:
    day, month = int(m.group(1)), MONTHS[m.group(2)]
    year = int(m.group(3)) if m.group(3) else (ref.year if ref else datetime.now(tz).year)
    if not m.group(3) and ref is not None:
        # A December message talking about January means next year, and the reverse.
        if month < ref.month - 6:
            year += 1
        elif month > ref.month + 6:
            year -= 1
    try:
        base = datetime(year, month, day, tzinfo=tz)
    except ValueError:
        return None
    return _at_hour(base, int(m.group(4)), int(m.group(5) or 0))


def _at_hour(day: datetime, hour: int, minute: int) -> datetime:
    base = day.replace(hour=0, minute=0, second=0, microsecond=0)
    return base + timedelta(hours=min(hour, 24), minutes=min(minute, 59))


def _parse_local(value: str | None, tz: tzinfo) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value.strip(), fmt).replace(tzinfo=tz)
        except ValueError:
            continue
    return None


def _uid(*parts: str | None) -> str:
    return hashlib.sha1("|".join(p or "" for p in parts).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------- models


@dataclass
class Section:
    """One block of a message: an information, a watch (yellow) or a warning."""

    kind: str
    level: str | None
    start: datetime | None
    end: datetime | None
    phenomena: str
    zones: str
    text: str


@dataclass
class Area:
    """A county (judet) or sub-zone (e.g. SB_munte) of a message."""

    code: str
    flag: int
    wkt: str | None = field(default=None, repr=False)

    @property
    def county(self) -> str:
        return self.code.split("_", 1)[0]

    @property
    def is_county(self) -> bool:
        return "_" not in self.code

    @cached_property
    def polygons(self) -> list[Polygon]:
        return parse_multipolygon(self.wkt)


@dataclass
class GeneralWarning:
    uid: str
    type_name: str
    level: str
    issued: datetime | None
    expires: datetime | None
    phenomena: str
    interval: str
    zone_text: str
    text: str
    sections: list[Section]
    areas: list[Area]


@dataclass
class NowcastWarning:
    uid: str
    type_name: str
    level: str
    start: datetime | None
    end: datetime | None
    text: str
    zone_text: str
    localities: dict[str, list[str]]  # county code -> localities as written by ANM
    created: datetime | None
    modified: datetime | None


@dataclass
class Match:
    """A warning that applies to the configured place. This is what the entities show."""

    source: str
    uid: str
    level: str
    kind: str
    start: datetime | None
    end: datetime | None
    phenomena: list[str]
    headline: str
    text: str
    zones: str
    localities: list[str] = field(default_factory=list)

    def is_active(self, now: datetime) -> bool:
        return (self.start is None or self.start <= now) and (self.end is None or now < self.end)

    def is_upcoming(self, now: datetime) -> bool:
        return self.start is not None and self.start > now

    def as_dict(self) -> dict:
        return {
            "sursa": self.source,
            "id": self.uid,
            "cod": self.level,
            "tip": self.kind,
            "inceput": self.start.isoformat() if self.start else None,
            "sfarsit": self.end.isoformat() if self.end else None,
            "fenomene": self.phenomena,
            "titlu": self.headline,
            "text": self.text,
            "zone": self.zones,
            "localitati": self.localities,
        }


# ------------------------------------------------------------------- general file

_HEADING = re.compile(r"(informare|atentionare|avertizare)\s+meteorologic[ae]")
_CODE = re.compile(r"\bcod\s+(galben|portocaliu|rosu)")


def parse_general(xml_text: str, tz: tzinfo) -> list[GeneralWarning]:
    root = ET.fromstring(xml_text)
    warnings = []
    for node in root.iter("avertizare"):
        a = node.attrib
        issued = _parse_local(a.get("dataAparitiei"), tz)
        expires = _parse_local(a.get("dataExpirarii"), tz)
        text = html_to_text(a.get("mesaj"))
        sections = _split_sections(text, issued, tz)
        if not sections:
            rng = parse_interval(a.get("intervalul"), issued, tz)
            sections = [
                Section(
                    kind=_kind_from(a.get("numeTipMesaj")),
                    level=level_from_name(a.get("numeCuloare")),
                    start=rng[0] if rng else issued,
                    end=rng[1] if rng else expires,
                    phenomena=a.get("fenomeneVizate", ""),
                    zones=a.get("zonaAfectata", ""),
                    text=text,
                )
            ]
        coded = [s.level for s in sections if s.level]
        level = max_level(*coded) if coded else (
            level_from_name(a.get("numeCuloare"))
            or _MESSAGE_LEVEL.get(_int(a.get("culoare")), LEVEL_YELLOW)
        )
        areas = [
            Area(code=c.get("cod", ""), flag=_int(c.get("culoare")), wkt=c.get("coordGis"))
            for c in node
            if c.tag in ("judet", "zona") and c.get("cod")
        ]
        warnings.append(
            GeneralWarning(
                uid=_uid(a.get("dataAparitiei"), a.get("intervalul"), a.get("zonaAfectata"), text),
                type_name=a.get("numeTipMesaj", ""),
                level=level,
                issued=issued,
                expires=expires,
                phenomena=a.get("fenomeneVizate", ""),
                interval=a.get("intervalul", ""),
                zone_text=a.get("zonaAfectata", ""),
                text=text,
                sections=sections,
                areas=areas,
            )
        )
    return warnings


def _int(value: str | None) -> int:
    try:
        return int(value or 0)
    except ValueError:
        return 0


def _kind_from(name: str | None) -> str:
    norm = normalize(name)
    for kind in (KIND_WARNING, KIND_WATCH, KIND_INFO):
        if kind in norm:
            return kind
    return KIND_WATCH


def _split_sections(text: str, ref: datetime | None, tz: tzinfo) -> list[Section]:
    norm = normalize(text)
    heads = list(_HEADING.finditer(norm))
    sections = []
    for i, head in enumerate(heads):
        lo, hi = head.start(), heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body, nbody = text[lo:hi], norm[lo:hi]
        code = _CODE.search(nbody)
        level = code.group(1) if code else None
        kind = head.group(1)
        if kind == KIND_INFO:
            level = None
        rng = parse_interval(_line_after(nbody, "interval de valabilitate"), ref, tz)
        sections.append(
            Section(
                kind=kind,
                level=level,
                start=rng[0] if rng else None,
                end=rng[1] if rng else None,
                phenomena=_line_after(body, "fenomene vizate", nbody),
                zones=_line_after(body, "zone afectate", nbody),
                text=body.strip(),
            )
        )
    return sections


def _line_after(text: str, label: str, norm: str | None = None) -> str:
    """Text after 'label:' up to the end of that line."""
    norm = norm if norm is not None else normalize(text)
    idx = norm.find(label)
    if idx < 0:
        return ""
    colon = norm.find(":", idx)
    if colon < 0:
        return ""
    end = norm.find("\n", colon)
    return text[colon + 1 : end if end >= 0 else len(text)].strip()


# ---------------------------------------------------------------- nowcasting file

_COUNTY_PART = re.compile(r"(?:judetul|municipiul)\s+([^:]+):\s*([^;]*)")
_COUNTY_BY_NAME = {normalize(name): code for code, name in COUNTIES.items()}
_WHOLE_COUNTY = ("zona", "intreg", "tot judetul", "toate")


def county_code(name: str) -> str | None:
    norm = normalize(name).strip().replace(" ", "-")
    for cname, code in _COUNTY_BY_NAME.items():
        if norm == cname.replace(" ", "-"):
            return code
    return None


def parse_nowcasting(xml_text: str, tz: tzinfo) -> list[NowcastWarning]:
    root = ET.fromstring(xml_text)
    warnings = []
    for node in root.iter("avertizare"):
        a = node.attrib
        zone_text = html_to_text(a.get("zona"))
        norm = normalize(zone_text)
        localities: dict[str, list[str]] = {}
        for m in _COUNTY_PART.finditer(norm):
            code = county_code(zone_text[m.start(1) : m.end(1)])
            if not code:
                continue
            raw = zone_text[m.start(2) : m.end(2)]
            names = [n.strip(" .") for n in re.split(r"[,\n]", raw) if n.strip(" .")]
            localities.setdefault(code, []).extend(names)
        text = html_to_text(a.get("semnalare"))
        warnings.append(
            NowcastWarning(
                uid=_uid(a.get("creat"), a.get("zona"), a.get("dataInceput")),
                type_name=a.get("numeTipMesaj", ""),
                level=level_from_name(a.get("numeCuloare"))
                or _MESSAGE_LEVEL.get(_int(a.get("culoare")), LEVEL_YELLOW),
                start=_parse_local(a.get("dataInceput"), tz),
                end=_parse_local(a.get("dataSfarsit"), tz),
                text=text,
                zone_text=zone_text,
                localities=localities,
                created=_parse_local(a.get("creat"), tz),
                modified=_parse_local(a.get("modificat"), tz),
            )
        )
    return warnings


# ----------------------------------------------------------------------- matching


def match_general(
    warning: GeneralWarning, county: str, lat: float | None, lon: float | None
) -> Match | None:
    """The warning as it applies to a point in a county, or None."""
    mine = [a for a in warning.areas if a.flag > 0 and a.county == county]
    if not mine:
        return None
    county_hit = [a for a in mine if a.is_county]
    zones = [a for a in mine if not a.is_county]
    if lat is not None and lon is not None:
        zones = [z for z in zones if z.polygons and contains(z.polygons, lat, lon)]
    hit = county_hit + zones
    if not hit:
        return None

    section = _pick_section(warning, county, bool(county_hit))
    area_level = max_level(*(_AREA_LEVEL.get(a.flag) for a in hit if a.flag >= 2))
    level = area_level if area_level != LEVEL_GREEN else (
        section.level if section and section.level else warning.level
    )
    start = section.start if section and section.start else None
    end = section.end if section and section.end else None
    if start is None or end is None:
        rng = parse_interval(warning.interval, warning.issued, warning.issued.tzinfo) if (
            warning.issued
        ) else None
        start, end = (rng if rng else (warning.issued, warning.expires))
    pheno_src = (
        f"{section.phenomena} {section.text}" if section else f"{warning.phenomena} {warning.text}"
    )
    return Match(
        source=SOURCE_GENERAL,
        uid=warning.uid,
        level=level,
        kind=section.kind if section else _kind_from(warning.type_name),
        start=start,
        end=end,
        phenomena=classify(pheno_src),
        headline=_headline(level, section, warning),
        text=section.text if section else warning.text,
        zones=", ".join(a.code for a in hit),
    )


def _pick_section(warning: GeneralWarning, county: str, whole_county: bool) -> Section | None:
    coded = [s for s in warning.sections if s.level]
    if not coded:
        return warning.sections[0] if warning.sections else None
    if len(coded) == 1:
        return coded[0]
    name = normalize(COUNTIES.get(county, county))
    named = [s for s in coded if name in normalize(s.zones) or name in normalize(s.text)]
    if not named and not whole_county:
        named = [s for s in coded if "munte" in normalize(s.zones + s.text)]
    pool = named or coded
    return max(pool, key=lambda s: LEVELS.index(s.level or LEVEL_GREEN))


def _headline(level: str, section: Section | None, warning: GeneralWarning) -> str:
    pheno = (section.phenomena if section else "") or warning.phenomena
    pheno = pheno.strip(" ;") if normalize(pheno) not in ("", "conform textelor") else ""
    label = {KIND_INFO: "Informare", KIND_WARNING: "Avertizare"}.get(
        section.kind if section else "", "Atenționare"
    )
    head = f"{label} cod {level}" if level != LEVEL_GREEN else label
    return f"{head}: {pheno}" if pheno else head


def match_nowcasting(
    warning: NowcastWarning, county: str, locality: str | None = None
) -> Match | None:
    """The nowcasting warning if it covers the county (and the locality, when one is set)."""
    if county not in warning.localities:
        return None
    names = warning.localities[county]
    if locality:
        wanted = normalize(locality).strip()
        norm_names = [normalize(n) for n in names]
        whole = not names or any(any(w in n for w in _WHOLE_COUNTY) for n in norm_names)
        if not whole and wanted not in norm_names:
            return None
    return Match(
        source=SOURCE_NOWCASTING,
        uid=warning.uid,
        level=warning.level,
        kind="nowcasting",
        start=warning.start,
        end=warning.end,
        phenomena=classify(warning.text),
        headline=f"Nowcasting cod {warning.level}: {warning.text}",
        text=warning.text,
        zones=warning.zone_text,
        localities=names,
    )
