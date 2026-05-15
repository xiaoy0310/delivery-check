"""文件处理：PDF转图片、图片转base64、图片存盘"""

import base64
import os
import shutil

import fitz  # PyMuPDF

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = IMAGE_EXTENSIONS | PDF_EXTENSIONS


def pdf_to_base64_images(pdf_path: str) -> list[str]:
    """将PDF每页渲染为JPEG图片并返回base64列表（带data URI前缀）"""
    doc = fitz.open(pdf_path)
    images = []
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        zoom = min(150 / 72, 3000 / max(page.rect.width, page.rect.height))
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
        img_bytes = pix.tobytes("jpeg", jpg_quality=85)
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        images.append(f"data:image/jpeg;base64,{b64}")
    doc.close()
    return images


def image_to_base64(image_path: str) -> str:
    """将图片文件转为base64（不带data URI前缀）"""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def get_file_base64_list(file_path: str) -> list[str]:
    """根据文件类型返回base64列表"""
    ext = os.path.splitext(file_path)[1].lower()
    if ext in PDF_EXTENSIONS:
        return pdf_to_base64_images(file_path)
    elif ext in IMAGE_EXTENSIONS:
        return [f"data:image/jpeg;base64,{image_to_base64(file_path)}"]
    else:
        raise ValueError(f"不支持的文件格式: {ext}")


def save_images_to_disk(file_path: str, output_dir: str) -> list[str]:
    """将 PDF/图片渲染为 JPEG 文件存盘，返回文件名列表"""
    os.makedirs(output_dir, exist_ok=True)
    ext = os.path.splitext(file_path)[1].lower()
    filenames = []

    if ext in PDF_EXTENSIONS:
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            zoom = min(150 / 72, 3000 / max(page.rect.width, page.rect.height))
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
            filename = f"page_{page_num + 1}.jpg"
            out_path = os.path.join(output_dir, filename)
            pix.save(out_path)
            filenames.append(filename)
        doc.close()
    elif ext in IMAGE_EXTENSIONS:
        filename = "page_1.jpg"
        out_path = os.path.join(output_dir, filename)
        shutil.copy2(file_path, out_path)
        filenames.append(filename)
    else:
        raise ValueError(f"不支持的文件格式: {ext}")

    return filenames


def scan_files(input_folder: str) -> list[str]:
    """扫描目录下的PDF和图片文件（不递归子目录）"""
    files = []
    for item in os.listdir(input_folder):
        full_path = os.path.join(input_folder, item)
        if not os.path.isfile(full_path):
            continue
        ext = os.path.splitext(item)[1].lower()
        if ext in SUPPORTED_EXTENSIONS:
            files.append(full_path)
    return files
