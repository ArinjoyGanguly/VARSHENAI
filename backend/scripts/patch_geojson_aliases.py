import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "backend" / "data" / "varshaai.db"

ALIASES: dict[tuple[str, str], str] = {
    ("Andhra Pradesh", "Kadapa(YSR)"): "andhra_pradesh__ysr_district",
    ("Andhra Pradesh", "Yanam"): "puducherry__yanam",
    ("Gujarat", "Batod"): "gujarat__botad",
    ("Gujarat", "Kheda"): "gujarat__khera",
    ("Gujarat", "The Dangs"): "gujarat__dangs",
    ("Jammu & Kashmir", "Reasi"): "jammu_and_kashmir__riasi",
    ("Jharkhand", "Kodarma"): "jharkhand__koderma",
    ("Jharkhand", "Pashchimi Singhbhum"): "jharkhand__west_singhbhum",
    ("Jharkhand", "Purbi Singhbhum"): "jharkhand__east_singhbhum",
    ("Jharkhand", "Saraikela-Kharsawan"): "jharkhand__saraikela",
    ("Karnataka", "Bangalore"): "karnataka__banglore_urban",
    ("Kerala", "Pathanamthitta"): "kerala__pattanamittia",
    ("Kerala", "Thrissur"): "kerala__trishur",
    ("Ladakh", "Leh(Ladakh)"): "ladakh__leh_and_ladakh",
    ("Madhya Pradesh", "Agar"): "madhya_pradesh__agar_malwa",
    ("Madhya Pradesh", "Khandwa (East Nimar)"): "madhya_pradesh__khandwa",
    ("Madhya Pradesh", "Khargone (West Nimar)"): "madhya_pradesh__khargone",
    ("Madhya Pradesh", "Neemuch"): "madhya_pradesh__nimach",
    ("Madhya Pradesh", "Vidisha"): "madhya_pradesh__videsha",
    ("Maharashtra", "Aurangabad"): "maharashtra__chhatrapati_sambhajinagar",
    ("Maharashtra", "Mumbai Suburban"): "maharashtra__suburban_mumbai",
    ("Odisha", "Baudh"): "odisha__bauda",
    ("Odisha", "Debagarh"): "odisha__deogarh",
    ("Odisha", "Nuapada"): "odisha__nuaparha",
    ("Odisha", "Rayagada"): "odisha__rayagarha",
    ("Punjab", "Shahid Bhagat Singh Nagar"): "punjab__sbs_nagar",
    ("Rajasthan", "Dhaulpur"): "rajasthan__dholpur",
    ("Sikkim", "East District"): "sikkim__pakyong",
    ("Sikkim", "West District"): "sikkim__soreng",
    ("Tamil Nadu", "The Nilgiris"): "tamil_nadu__nilgiri",
    ("Tamil Nadu", "Thoothukkudi"): "tamil_nadu__tuticorin",
    ("Telangana", "Bhadradri"): "telangana__b_kothagudem",
    ("Telangana", "Jayashankar"): "telangana__j_bhupalpally",
    ("Telangana", "Jogulamba"): "telangana__jogulamba_gadwal",
    ("Telangana", "Medchal"): "telangana__m_malkajgiri",
    ("Telangana", "Warangal (U)"): "telangana__hanumakonda",
    ("Telangana", "Yadadri Bhongiri"): "telangana__y_bhuvanagiri",
}


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    valid_codes = {
        r[0]: (r[1], r[2])
        for r in conn.execute(
            "SELECT d.district_code, d.name, s.name FROM districts d JOIN states s ON s.id=d.state_id"
        ).fetchall()
    }

    for target in ALIASES.values():
        assert target in valid_codes, f"Missing district_code {target} in DB"

    src_path = ROOT / "frontend/public/data/india_districts.geojson"
    g = json.loads(src_path.read_text(encoding="utf-8"))
    patched = 0
    matched_total = 0
    for feat in g.get("features", []):
        props = feat.setdefault("properties", {})
        key = (props.get("adm1_state_raw"), props.get("shapeName"))
        if not props.get("district_code") and key in ALIASES:
            code = ALIASES[key]
            d_name, st_name = valid_codes[code]
            props["district_code"] = code
            props["district_name_imd"] = d_name
            props["state_norm"] = st_name
            props["state_code"] = code.split("__")[0]
            props["matching_status"] = "alias_verified"
            props["matching_confidence"] = 0.95
            patched += 1
        if props.get("district_code"):
            matched_total += 1

    for rel, compact in [
        ("frontend/public/data/india_districts.geojson", True),
        ("backend/data/processed/geojson/india_districts.geojson", False),
    ]:
        out_path = ROOT / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as fh:
            if compact:
                json.dump(g, fh, separators=(",", ":"))
            else:
                json.dump(g, fh)
        print(f"{rel}: patched={patched}, matched={matched_total}/{len(g.get('features', []))}")


if __name__ == "__main__":
    main()
