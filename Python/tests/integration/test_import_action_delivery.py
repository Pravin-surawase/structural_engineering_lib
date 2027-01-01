"""Signed companion rows, physical basis and recovery through lossless imports."""

import pytest

from structural_lib.services.imports import (
    build_import_design_defaults,
    parse_dual_csv_lossless,
    parse_single_csv_lossless,
)

GEOMETRY = "BeamID,Story,b,D,Span_m,fck,fy,Cover,Stirrup_Dia,tension_bar_diameter_mm,Stirrup_Spacing"
VALUES = "B1,L1,300,500,4.5,25,500,40,12,32,175"


def test_actual_diameters_and_signed_values_survive_import(tmp_path):
    path = tmp_path / "beam.csv"
    path.write_text(f"{GEOMETRY},Mu,Vu,Pu,LoadCase\n{VALUES},-115,-45,-60,ULS\n")
    batch = parse_single_csv_lossless(path, format_hint="generic").batch
    (beam,) = batch.beams
    (force,) = batch.forces
    assert beam.length_m == 4.5
    assert beam.section.effective_depth_mm == 500 - 40 - 12 - 32 / 2
    assert (force.mu_knm, force.vu_kn, force.pu_kn) == (115, 45, 60)
    assert (force.moment_signed_knm, force.shear_signed_kn) == (-115, -45)
    assert force.moment_station is force.shear_at_moment_station_kn is None


@pytest.mark.parametrize("field", ["Mx", "My", "Fz", "M3", "V2", "M2_kNm", "T", "P"])
def test_unmapped_components_never_become_notes(tmp_path, field):
    path = tmp_path / "beam.csv"
    path.write_text(f"{GEOMETRY},Mu,Vu,{field}\n{VALUES},115,45,100\n")
    result = parse_single_csv_lossless(path, format_hint="generic")
    assert result.batch is None and result.issues[0].path.endswith(field)


@pytest.mark.parametrize(
    "name,geometry,header,member,envelope,axial",
    [
        (
            "etabs",
            "Story,Label,Section,XI,YI,ZI,XJ,YJ,ZJ\nL1,B1,B300X500,0,0,0,5,0,0",
            "Story,Label,Output Case,Station,M3,V2,P",
            "L1,B1,ULS,",
            "Story,Label,Output Case,Mu_max,Vu_max",
            "P",
        ),
        (
            "safe",
            "Strip,Story,Width,Depth,Point1X,Point1Y,Point2X,Point2Y\nB1,L1,300,500,0,0,5,0",
            "Story,Strip,LoadCombo,Position,M22,V23,P",
            "L1,B1,ULS,",
            "Story,Strip,LoadCombo,Mu_max,Vu_max",
            "P",
        ),
        (
            "staad",
            "Member,Width,Depth,X1,Y1,X2,Y2\nB1,300,500,0,0,5,0",
            "Member,LC,Dist,My,Fy,Fx",
            "B1,ULS,",
            "Member,LC,My_max,Fy_max",
            "Fx",
        ),
    ],
)
def test_station_extrema_and_precomputed_cases(
    tmp_path, name, geometry, header, member, envelope, axial
):
    g, f = tmp_path / "geometry.csv", tmp_path / "forces.csv"
    g.write_text(geometry + "\n")
    defaults = build_import_design_defaults(
        fck_mpa=25, fy_mpa=500, cover_mm=40, stirrup_dia_mm=8
    )

    def parse(body):
        f.write_text(body + "\n")
        return parse_dual_csv_lossless(g, f, format_hint=name, defaults=defaults)

    raw = header + "\n" + member + "1,-140,35,-19\n" + member + "4,50,-80,15"
    (force,) = parse(raw).batch.forces
    assert (force.mu_knm, force.vu_kn, force.pu_kn, force.load_case) == (
        140,
        80,
        19,
        "ULS",
    )
    assert (
        force.moment_signed_knm,
        force.moment_station,
        force.shear_at_moment_station_kn,
    ) == (-140, 1, 35)
    assert (
        force.shear_signed_kn,
        force.shear_station,
        force.moment_at_shear_station_knm,
    ) == (-80, 4, 50)
    result = parse(raw + "\n" + member + "1.0,250,-95,0")
    assert result.batch is None and result.ledger.totals.blocked_rows == 2
    assert (
        parse(
            envelope
            + "\n"
            + member
            + "-120,60\n"
            + member.replace("ULS", "OTHER")
            + "25,30"
        ).batch
        is None
    )
    supplied = envelope + "," + axial + "\n" + member + "-120,60,"
    assert parse(supplied).batch is None
    (recovered,) = parse(supplied + "-210").batch.forces
    assert (
        recovered.moment_signed_knm,
        recovered.shear_signed_kn,
        recovered.pu_kn,
    ) == (-120, 60, 210)
    assert recovered.moment_station is recovered.moment_at_shear_station_knm is None


def test_conflicting_material_or_dimensions_block_dual_import(tmp_path):
    g, f = tmp_path / "geometry.csv", tmp_path / "forces.csv"
    g.write_text(f"{GEOMETRY}\n{VALUES}\n")
    for depth in [650, 500]:
        f.write_text(f"BeamID,Story,Mu,Vu,D\nB1,L1,90,30,{depth}\n")
        result = parse_dual_csv_lossless(g, f, format_hint="generic")
        assert (result.batch is not None) == (depth == 500)


def test_historical_jobs_keep_axial_out_of_bending_only_and_recover(tmp_path):
    from structural_lib.services import etabs_import as et

    path, output = tmp_path / "actions.csv", tmp_path / "envelope.csv"
    rows = (
        "Story,Label,Unique Name,Output Case,Station,M3,V2,P\n"
        "L1,B1,995,ULS,1,-145.123456,10,-20\n"
        "L1,B1,995,ULS,3,45,-95,215\n"
    )
    path.write_text(rows)
    (env,) = et.normalize_etabs_forces(path, output, station_multiplier=1000)
    f = et.to_beam_forces(env)
    assert (env.unique_name, f.pu_kn, f.mu_knm, f.vu_kn) == ("995", 215, 145.123456, 95)
    assert (
        f.moment_station,
        f.shear_at_moment_station_kn,
        f.shear_station,
        f.moment_at_shear_station_knm,
    ) == (1000, 10, 3000, 45)
    assert "145.123456," in output.read_text()
    with pytest.raises(ValueError, match="axial"):
        et.create_job_from_etabs(env, b_mm=300, D_mm=500, fck_nmm2=25)
    for old, new in (
        ("995,ULS,3", "996,ULS,3"),
        ("ULS,3", "ULS,1.0"),
        ("215", ""),
        ("V2,P", "V2,T"),
        ("V2,P", "V2,M3"),
    ):
        path.write_text(rows.replace(old, new))
        with pytest.raises(ValueError):
            et.normalize_etabs_forces(path)
    path.write_text(rows.replace("-20", "0").replace("215", "0"))
    with pytest.raises(ValueError):
        et.normalize_etabs_forces(path, station_multiplier=0)
    (job,) = et.create_jobs_from_etabs_csv(
        path,
        {
            "B1": {
                "b_mm": 300,
                "D_mm": 500,
                "cover_mm": 40,
                "stirrup_dia_mm": 12,
                "bar_dia_mm": 32,
            }
        },
    )
    assert job["beam"]["d_mm"] == 432
