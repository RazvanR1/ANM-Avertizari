"""Parser tests on real ANM data from 16 Nov 2026 (polygons simplified)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.anm_avertizari.geo import contains, parse_multipolygon, to_web_mercator
from custom_components.anm_avertizari.parser import (
    classify,
    county_code,
    html_to_text,
    match_general,
    match_nowcasting,
    parse_general,
    parse_interval,
    parse_nowcasting,
)

TZ = ZoneInfo("Europe/Bucharest")
# Inside CS_munte_1 / SB_munte, and a Sibiu point in the lowland.
CS_MOUNTAIN = (45.181, 22.503)
SB_MOUNTAIN = (45.56, 24.25)
SB_LOWLAND = (46.06, 24.25)


def dt(day, hour):
    return datetime(2026, 11, day, hour, tzinfo=TZ)


def test_sections_split_information_from_code(general_xml):
    first, second = parse_general(general_xml, TZ)
    assert [s.kind for s in first.sections] == ["informare", "atentionare"]
    info, watch = first.sections
    assert info.level is None
    assert (watch.level, watch.start, watch.end) == ("galben", dt(16, 10), dt(16, 20))
    assert watch.zones == "județul Caraș-Severin"
    assert first.level == "galben"
    assert [(a.code, a.flag) for a in first.areas] == [("CS", 1), ("MH", 0)]
    assert (second.sections[0].start, second.sections[0].end) == (dt(17, 6), dt(18, 10))


def test_whole_county_flag_matches_anywhere_in_it(general_xml):
    first, _ = parse_general(general_xml, TZ)
    match = match_general(first, "CS", 45.3, 22.0)
    assert match.level == "galben"
    assert (match.start, match.end) == (dt(16, 10), dt(16, 20))
    assert match.phenomena == ["vant"]
    assert match.headline == "Atenționare cod galben: intensificări ale vântului"
    # Mehedinți is only outlined, not coloured.
    assert match_general(first, "MH", 44.6, 22.9) is None


def test_mountain_zone_needs_the_point_inside(general_xml):
    _, second = parse_general(general_xml, TZ)
    assert match_general(second, "CS", *CS_MOUNTAIN).zones == "CS_munte_1"
    assert match_general(second, "SB", *SB_MOUNTAIN).zones == "SB_munte"
    assert match_general(second, "SB", *SB_LOWLAND) is None
    # Without a location every coloured zone of the county counts.
    assert match_general(second, "SB", None, None) is not None
    assert match_general(second, "SM", 47.79, 22.89) is None


def test_nowcasting(nowcasting_xml):
    (warning,) = parse_nowcasting(nowcasting_xml, TZ)
    assert warning.level == "galben"
    assert (warning.start, warning.end) == (dt(16, 13), dt(16, 17))
    assert warning.localities["SB"][:2] == ["Avrig", "Tălmaciu"]
    assert match_nowcasting(warning, "SB").phenomena == ["vant"]
    assert match_nowcasting(warning, "SB", "avrig") is not None
    assert match_nowcasting(warning, "SB", "Talmaciu") is not None  # without diacritics
    assert match_nowcasting(warning, "SB", "Cisnădie") is None
    assert match_nowcasting(warning, "SM") is None


def test_nowcasting_several_counties_and_whole_county():
    xml = (
        '<avertizariNowcasting><avertizare dataInceput="2026-07-01T15:00" '
        'dataSfarsit="2026-07-01T16:00" numeCuloare="portocaliu" culoare="1" '
        'zona="Jude&#x21B;ul Satu Mare: Carei, Tiream;&lt;br&gt;Jude&#x21B;ul Bihor: zona de munte;" '
        'semnalare="Averse torențiale, descărcări electrice și grindină." creat="x"/>'
        "</avertizariNowcasting>"
    )
    (warning,) = parse_nowcasting(xml, TZ)
    assert warning.localities == {"SM": ["Carei", "Tiream"], "BH": ["zona de munte"]}
    assert match_nowcasting(warning, "SM", "Satu Mare") is None
    assert match_nowcasting(warning, "SM", "Carei").level == "portocaliu"
    assert match_nowcasting(warning, "BH", "Oradea") is not None
    assert set(match_nowcasting(warning, "SM").phenomena) == {"ploi", "furtuna"}


def test_two_codes_in_one_message_pick_the_section_naming_the_county():
    mesaj = (
        "AVERTIZARE METEOROLOGICĂ COD PORTOCALIU<br>Interval de valabilitate: 2 iulie, ora 12 "
        "– 2 iulie, ora 22<br>Fenomene vizate: vijelii, grindină<br>Zone afectate: județul Satu Mare"
        "<br>ATENȚIONARE METEOROLOGICĂ COD GALBEN<br>Interval de valabilitate: 2 iulie, ora 10 – "
        "3 iulie, ora 10<br>Fenomene vizate: caniculă<br>Zone afectate: județul Timiș"
    ).replace("<", "&lt;").replace(">", "&gt;")
    xml = (
        f'<avertizari><avertizare numeTipMesaj="Avertizare" dataAparitiei="2026-07-02T08:00" '
        f'dataExpirarii="2026-07-03T10:00" culoare="1" numeCuloare="portocaliu" '
        f'intervalul="conform textelor" mesaj="{mesaj}">'
        '<judet cod="SM" culoare="1"/><judet cod="TM" culoare="1"/></avertizare></avertizari>'
    )
    (warning,) = parse_general(xml, TZ)
    sm = match_general(warning, "SM", None, None)
    tm = match_general(warning, "TM", None, None)
    assert (sm.level, sm.kind, sm.phenomena) == ("portocaliu", "avertizare", ["vant", "furtuna"])
    assert (tm.level, tm.phenomena) == ("galben", ["canicula"])
    assert tm.end == datetime(2026, 7, 3, 10, tzinfo=TZ)


@pytest.mark.parametrize(
    ("text", "ref", "expected"),
    [
        ("17 noiembrie, ora 06 – 18 noiembrie, ora 10;", dt(16, 10), (dt(17, 6), dt(18, 10))),
        ("duminică, 16 noiembrie, ora 10 – ora 22", dt(16, 0), (dt(16, 10), dt(16, 22))),
        ("16 noiembrie ora 20:00 - 17 noiembrie ora 08:00", dt(16, 0), (dt(16, 20), dt(17, 8))),
        (
            "31 decembrie, ora 20 – 1 ianuarie, ora 08",
            datetime(2026, 12, 31, tzinfo=TZ),
            (datetime(2026, 12, 31, 20, tzinfo=TZ), datetime(2027, 1, 1, 8, tzinfo=TZ)),
        ),
        ("conform textelor", dt(16, 0), None),
    ],
)
def test_parse_interval(text, ref, expected):
    assert parse_interval(text, ref, TZ) == expected


def test_helpers():
    assert html_to_text("a&amp;nbsp;b<br />c&amp;acirc;") == "a b\ncâ"
    assert county_code("Bistrița-Năsăud") == "BN"
    assert county_code("Caras-Severin") == "CS"
    assert county_code("Satu Mare") == "SM"
    assert classify("Polei și ceață, vânt slab") == ["vant", "polei", "ceata"]
    assert classify("sufragerie") == []  # 'ger' only at the start of a word


def test_geo():
    square = parse_multipolygon(
        "MULTIPOLYGON (((0 0, 10 0, 10 10, 0 10, 0 0), (4 4, 6 4, 6 6, 4 6, 4 4)), ((20 20, 30 20, 30 30, 20 20)))"
    )
    assert len(square) == 2 and len(square[0]) == 2
    assert contains(square, 0.00002, 0.00002)  # ~2 m from the origin: inside
    assert not contains(square, 0.00005, 0.00005)  # ~5.5 m: in the hole
    assert not contains(square, 0.0004, 0.0004)  # ~44 m: outside both
    x, y = to_web_mercator(45.0, 25.0)
    assert round(x) == 2782987 and round(y) == 5621521
