import dedupe


def row(code, name, brand="Lidl", type_="Skyr", sugars="3.5", fat="0.2", proteins="11",
        kcal="63", countries="DE", modified="2025-01-01"):
    return {"code": code, "product_name": name, "brands": brand, "type": type_, "sugars": sugars,
            "fat": fat, "proteins": proteins, "energy_kcal": kcal, "countries": countries,
            "last_modified": modified}


def test_variants_synonyms_and_compounds():
    assert dedupe.variants("Erdbeer Skyr") == dedupe.variants("Strawberry skyr")
    assert dedupe.variants("Rindfleischbrühe") == {"beef"}
    assert dedupe.variants("Skyr Natur Bio") == set()


def test_pack_sizes_are_duplicates():
    rows = [row("1", "Skyr Natur 450g"), row("2", "Skyr Natur 1kg", sugars="3.6")]
    assert set(dedupe.find(rows)) == {"1"} or set(dedupe.find(rows)) == {"2"}


def test_different_flavour_or_nutrients_kept():
    assert dedupe.find([row("1", "Skyr Vanille"), row("2", "Skyr Erdbeere")]) == {}
    # similar names, only the variant word differs
    assert dedupe.find([row("1", "Eistee Pfirsich"), row("2", "Eistee Pfirsich Zero")]) == {}
    assert dedupe.find([row("1", "Skyr Kirsch"), row("2", "Skyr Kirsche")]) != {}  # synonyms = same
    assert dedupe.find([row("1", "Skyr"), row("2", "Skyr", sugars="4.5")]) == {}
    assert dedupe.find([row("1", "Skyr"), row("2", "Skyr", brand="Arla")]) == {}
    assert dedupe.find([row("1", "Skyr"), row("2", "Skyr", type_="Quark")]) == {}


def test_main_prefers_de_then_completeness():
    nl = row("1", "Skyr", countries="NL", modified="2026-01-01")
    de = row("2", "Skyr", countries="DE")
    assert dedupe.find([nl, de]) == {"1": ("2", "auto")}


def test_overrides_keep_and_force():
    rows = [row("1", "Skyr"), row("2", "Skyr"), row("3", "Quark Mager", type_="Quark")]
    assert dedupe.find(rows, keep={"1", "2"}) == {}
    assert dedupe.find(rows, force={"3": "1"}) == {"3": ("1", "manual"), **dedupe.find(rows[:2])}


def test_force_ignored_when_code_absent():
    assert dedupe.find([row("1", "Skyr")], force={"9": "1"}) == {}
