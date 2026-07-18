"""文件解析模块 — 支持 PDF/Word/TXT/MD/图片 → 文本的转换。

依赖:
    pip install PyMuPDF python-docx pytesseract pillow chardet
    Tesseract OCR 引擎 (https://github.com/tesseract-ocr/tesseract)
"""

import os
import chardet
import pytesseract
from PIL import Image

# Python 3.13+ 会重新抛出 fitz / docx 的异常为非标准类型，
# 这里统一做文件存在性预检查以保证 `FileNotFoundError` 的兼容性。

# ---------------------------------------------------------------------------
# 魔数检测
# ---------------------------------------------------------------------------

_MAGIC_PDF = b"%PDF"
_MAGIC_DOCX = b"PK\x03\x04"
_MAGIC_DOC = b"\xD0\xCF\x11\xE0"

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}


def detect_file_type(file_path: str) -> str | None:
    """通过魔数检测文件类型（不依赖后缀名），返回 pdf/docx/txt/md/image 或 None。

    检测顺序:
        1. 读取文件头字节匹配魔数 (PDF / docx / doc)
        2. 若无已知魔数，回退检查扩展名
    """
    if not os.path.isfile(file_path):
        return None

    try:
        with open(file_path, "rb") as f:
            header = f.read(4)
    except OSError:
        return None

    if header[:4] == _MAGIC_PDF:
        # %PDF 是 4 字节魔数 (25 50 44 46)
        return "pdf"
    if header[:4] == _MAGIC_DOCX:
        return "docx"
    if header[:4] == _MAGIC_DOC:
        return "doc"

    # 回退到扩展名检测
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".txt":
        return "txt"
    if ext == ".md":
        return "md"
    if ext in _IMAGE_EXTENSIONS:
        return "image"
    return None


# ---------------------------------------------------------------------------
# 具体解析函数
# ---------------------------------------------------------------------------


def parse_pdf(file_path: str) -> str:
    """PyMuPDF 解析 PDF，提取所有页的文本。"""
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    import fitz

    doc = fitz.open(file_path)
    try:
        pages = []
        for page in doc:
            text = page.get_text()
            pages.append(text)
        return "\n".join(pages)
    finally:
        doc.close()


def parse_docx(file_path: str) -> str:
    """python-docx 解析 Word，提取所有段落。"""
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    from docx import Document

    doc = Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs]
    return "\n".join(paragraphs)


def parse_txt(file_path: str) -> str:
    """自动检测编码后读取文本文件（支持 UTF-8/GBK/GB2312 等）。"""
    with open(file_path, "rb") as f:
        raw = f.read()

    result = chardet.detect(raw)
    encoding = result.get("encoding") or "utf-8"
    # chardet 可能返回大写或带 BOM 的编码名，做归一化
    encoding = encoding.lower().replace(" ", "-")

    return raw.decode(encoding, errors="replace")


def parse_image(file_path: str) -> str:
    """Tesseract OCR 识别图片文字（chi_sim+eng）。"""
    img = Image.open(file_path)
    text = pytesseract.image_to_string(img, lang="chi_sim+eng")
    return text.strip()


# ---------------------------------------------------------------------------
# 入口函数
# ---------------------------------------------------------------------------


def parse(file_path: str) -> str:
    """自动检测类型并解析文件。

    支持的类型: pdf, docx, doc, txt, md, image (png/jpg/bmp/tiff/webp)

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 不支持的文件类型
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    file_type = detect_file_type(file_path)

    if file_type == "pdf":
        return parse_pdf(file_path)
    if file_type == "docx":
        return parse_docx(file_path)
    if file_type == "doc":
        # 老版 .doc 格式，尝试用 python-docx 打开（有限支持）
        from docx import Document

        doc = Document(file_path)
        paragraphs = [p.text for p in doc.paragraphs]
        return "\n".join(paragraphs)
    if file_type in ("txt", "md"):
        return parse_txt(file_path)
    if file_type == "image":
        return parse_image(file_path)

    raise ValueError(f"unsupported file type: {file_type}")
