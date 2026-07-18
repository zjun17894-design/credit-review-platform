"""Test document parser module."""
import pytest
import os
import tempfile
import shutil

from src.credit_review.docs.parser import (
    detect_file_type,
    parse_pdf,
    parse_docx,
    parse_txt,
    parse_image,
    parse,
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

TEST_DIR = tempfile.mkdtemp(prefix="test_parser_")


def cleanup():
    shutil.rmtree(TEST_DIR, ignore_errors=True)


def _path(name: str) -> str:
    return os.path.join(TEST_DIR, name)


# ---------------------------------------------------------------------------
# detect_file_type
# ---------------------------------------------------------------------------


class TestDetectFileType:
    def test_pdf_by_magic(self):
        p = _path("report.pdf")
        with open(p, "wb") as f:
            f.write(b"%PDF-1.4\nsome content")
        assert detect_file_type(p) == "pdf"

    def test_docx_by_magic(self):
        p = _path("doc.docx")
        with open(p, "wb") as f:
            f.write(b"PK\x03\x04docx content")
        assert detect_file_type(p) == "docx"

    def test_doc_by_magic(self):
        p = _path("old.doc")
        with open(p, "wb") as f:
            f.write(b"\xD0\xCF\x11\xE0old word content")
        assert detect_file_type(p) == "doc"

    def test_txt_by_extension(self):
        p = _path("notes.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("hello world")
        assert detect_file_type(p) == "txt"

    def test_md_by_extension(self):
        p = _path("readme.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write("# Title")
        assert detect_file_type(p) == "md"

    def test_unknown_extension_returns_none(self):
        p = _path("data.bin")
        with open(p, "wb") as f:
            f.write(b"\x00\x01\x02\x03")
        assert detect_file_type(p) is None

    def test_nonexistent_file_returns_none(self):
        assert detect_file_type(_path("nonexistent.foo")) is None

    def test_empty_file_no_known_extension_returns_none(self):
        p = _path("empty.unk")
        with open(p, "wb") as f:
            pass
        assert detect_file_type(p) is None


# ---------------------------------------------------------------------------
# parse_pdf
# ---------------------------------------------------------------------------


class TestParsePdf:
    def test_extract_text(self):
        p = _path("sample.pdf")
        # Create a minimal PDF with PyMuPDF
        import fitz

        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 72), "Hello PDF World")
        doc.save(p)
        doc.close()

        text = parse_pdf(p)
        assert "Hello PDF World" in text

    def test_empty_pdf(self):
        p = _path("empty.pdf")
        import fitz

        doc = fitz.open()
        doc.new_page()  # blank page
        doc.save(p)
        doc.close()

        text = parse_pdf(p)
        assert isinstance(text, str)

    def test_nonexistent_pdf_raises(self):
        with pytest.raises(FileNotFoundError):
            parse_pdf(_path("no_such.pdf"))


# ---------------------------------------------------------------------------
# parse_docx
# ---------------------------------------------------------------------------


class TestParseDocx:
    def test_extract_paragraphs(self):
        p = _path("test.docx")
        from docx import Document

        doc = Document()
        doc.add_paragraph("First paragraph")
        doc.add_paragraph("Second paragraph")
        doc.save(p)

        text = parse_docx(p)
        assert "First paragraph" in text
        assert "Second paragraph" in text

    def test_empty_docx(self):
        p = _path("empty.docx")
        from docx import Document

        doc = Document()
        doc.save(p)

        text = parse_docx(p)
        assert text == "" or text.strip() == ""

    def test_nonexistent_docx_raises(self):
        with pytest.raises(FileNotFoundError):
            parse_docx(_path("no_such.docx"))


# ---------------------------------------------------------------------------
# parse_txt
# ---------------------------------------------------------------------------


class TestParseTxt:
    def test_utf8(self):
        p = _path("utf8.txt")
        content = "你好，世界！"
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        assert parse_txt(p) == content

    def test_gbk(self):
        p = _path("gbk.txt")
        content = "你好，中国！"
        with open(p, "wb") as f:
            f.write(content.encode("gbk"))
        assert parse_txt(p) == content

    def test_nonexistent_raises(self):
        with pytest.raises(FileNotFoundError):
            parse_txt(_path("no_such.txt"))


# ---------------------------------------------------------------------------
# parse_image  (skip if no Tesseract)
# ---------------------------------------------------------------------------


def _tesseract_available() -> bool:
    import pytesseract
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


class TestParseImage:
    @pytest.mark.skipif(not _tesseract_available(), reason="Tesseract not installed")
    def test_ocr_basic_text(self):
        p = _path("test.png")
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new("L", (200, 60), 255)
        draw = ImageDraw.Draw(img)
        # Use default font
        draw.text((10, 20), "Hello OCR", fill=0)
        img.save(p)

        text = parse_image(p)
        assert "Hello" in text

    def test_nonexistent_image_raises(self):
        with pytest.raises(FileNotFoundError):
            parse_image(_path("no_such.png"))


# ---------------------------------------------------------------------------
# parse — integration
# ---------------------------------------------------------------------------


class TestParse:
    def test_parse_pdf_routes_correctly(self):
        p = _path("integration.pdf")
        import fitz

        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 72), "Integration PDF")
        doc.save(p)
        doc.close()

        text = parse(p)
        assert "Integration PDF" in text

    def test_parse_txt_routes_correctly(self):
        p = _path("integration.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("Integration TXT")
        assert parse(p) == "Integration TXT"

    def test_parse_unknown_type_raises(self):
        p = _path("unknown.bin")
        with open(p, "wb") as f:
            f.write(b"\x00\x01\x02")
        with pytest.raises(ValueError, match="unsupported file type"):
            parse(p)

    def test_parse_nonexistent_raises(self):
        with pytest.raises(FileNotFoundError):
            parse(_path("no_such_file.pdf"))


# ---------------------------------------------------------------------------
# cleanup
# ---------------------------------------------------------------------------


def teardown_module():
    cleanup()
