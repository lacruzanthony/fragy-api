"""importer.extraer_detalle: Parfumo perfume page -> `perfumes` row.

The pages below are trimmed HTML that use the selectors the importer reads,
not copies of real Parfumo pages.
"""

import pytest

import importer

PYRAMID_PAGE = """
<span itemprop="brand"><span itemprop="name">Parfums de Marly</span></span>
<h1 class="p_name_h1">Layton <span>Parfums de Marly</span> <span>2016</span></h1>
<div class="pyramid_block nb_t">
  <img alt="Top Notes"><img alt="Apple"><img alt=" Bergamot ">
</div>
<div class="pyramid_block nb_m"><img alt="Lavender"><img alt="Geranium"></div>
<div class="pyramid_block nb_b"><img alt="Vanilla"><img alt="More"><img alt=""></div>
<div class="notes_list"><img alt="Ignored when there is a pyramid"></div>
<img class="p-main-img" src="https://images.example.com/layton.jpg">
"""

FLAT_PAGE = """
<span itemprop="brand"><span itemprop="name">Diptyque</span></span>
<h1 class="p_name_h1">Philosykos</h1>
<div class="notes_list"><img alt="Fig"><img alt="View"><img alt="Fig Leaf"></div>
<div class="notes_items"><img alt="Fig"><img alt="Cedar"></div>
<img itemprop="image" src="https://images.example.com/philosykos.jpg">
"""


def test_reads_brand_and_the_notes_pyramid():
    row = importer.extraer_detalle(PYRAMID_PAGE)

    assert row["brand"] == "Parfums de Marly"
    assert row["notes_top"] == "Apple, Bergamot"
    assert row["notes_heart"] == "Lavender, Geranium"
    assert row["notes_base"] == "Vanilla"
    assert row["notes_flat"] == ""
    assert row["image_url"] == "https://images.example.com/layton.jpg"


def test_removes_the_brand_and_year_from_the_name():
    row = importer.extraer_detalle(PYRAMID_PAGE)

    assert row["name"].strip() == "Layton"


@pytest.mark.xfail(
    reason="Known bug: the name keeps the space left by removing the brand "
    "('Layton '). /perfumes/{id} returns it as stored.",
)
def test_the_name_has_no_surrounding_spaces():
    assert importer.extraer_detalle(PYRAMID_PAGE)["name"] == "Layton"


def test_removes_a_year_after_the_name():
    page = '<h1 class="p_name_h1">Aventus 2010</h1>'

    assert importer.extraer_detalle(page)["name"] == "Aventus"


def test_uses_flat_notes_when_there_is_no_pyramid():
    row = importer.extraer_detalle(FLAT_PAGE)

    assert row["brand"] == "Diptyque"
    assert row["name"] == "Philosykos"
    assert (row["notes_top"], row["notes_heart"], row["notes_base"]) == ("", "", "")
    # Duplicates are removed, keeping the first occurrence.
    assert row["notes_flat"] == "Fig, Fig Leaf, Cedar"
    assert row["image_url"] == "https://images.example.com/philosykos.jpg"


def test_a_page_without_data_gives_placeholders():
    row = importer.extraer_detalle("<html><body></body></html>")

    assert row["brand"] == "N/A"
    assert row["image_url"] is None
    assert row["notes_top"] == row["notes_flat"] == ""


def test_returns_only_the_columns_of_the_perfumes_table():
    assert set(importer.extraer_detalle(PYRAMID_PAGE)) == {
        "brand",
        "name",
        "notes_top",
        "notes_heart",
        "notes_base",
        "notes_flat",
        "image_url",
    }
