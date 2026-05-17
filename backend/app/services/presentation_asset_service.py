from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from uuid import uuid4

from fastapi import UploadFile

from app.config import Settings


class PresentationAssetError(RuntimeError):
    """Raised when a presentation cannot be converted into preview assets."""


@dataclass(frozen=True)
class PresentationSlideAsset:
    id: str
    index: int
    image_url: str
    notes: str
    duration: int
    keywords: list[str]


@dataclass(frozen=True)
class PresentationDeckAsset:
    deck_id: str
    title: str
    original_url: str
    pdf_url: str
    slides: list[PresentationSlideAsset]
    total_slides: int
    status: str


class PresentationAssetService:
    """Save uploaded decks and convert them to static slide previews."""

    allowed_suffixes = {".ppt", ".pptx", ".pdf"}

    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.media_path / "presentations"
        self.root.mkdir(parents=True, exist_ok=True)

    async def upload_and_convert(self, file: UploadFile) -> PresentationDeckAsset:
        filename = Path(file.filename or "presentation.pptx").name
        suffix = Path(filename).suffix.lower()
        if suffix not in self.allowed_suffixes:
            raise PresentationAssetError("仅支持上传 .ppt、.pptx 或 .pdf 演示文件。")

        deck_id = uuid4().hex
        deck_dir = self.root / deck_id
        source_dir = deck_dir / "source"
        slides_dir = deck_dir / "slides"
        source_dir.mkdir(parents=True, exist_ok=True)
        slides_dir.mkdir(parents=True, exist_ok=True)

        original_path = source_dir / filename
        original_path.write_bytes(await file.read())
        if original_path.stat().st_size == 0:
            raise PresentationAssetError("上传文件为空，请重新选择演示文件。")

        pdf_path = self._ensure_pdf(original_path, deck_dir)
        image_paths = self._render_pdf_pages(pdf_path, slides_dir)
        title = Path(filename).stem or "未命名演示"
        slides = [
            PresentationSlideAsset(
                id=f"{deck_id}-slide-{index}",
                index=index,
                image_url=self._media_url(path),
                notes=f"第{index}页讲解：请结合当前PPT画面，介绍「{title}」的核心内容。",
                duration=24,
                keywords=[],
            )
            for index, path in enumerate(image_paths, start=1)
        ]

        return PresentationDeckAsset(
            deck_id=deck_id,
            title=title,
            original_url=self._media_url(original_path),
            pdf_url=self._media_url(pdf_path),
            slides=slides,
            total_slides=len(slides),
            status="converted",
        )

    def _ensure_pdf(self, original_path: Path, deck_dir: Path) -> Path:
        if original_path.suffix.lower() == ".pdf":
            pdf_path = deck_dir / "deck.pdf"
            shutil.copyfile(original_path, pdf_path)
            return pdf_path

        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            raise PresentationAssetError("未找到 LibreOffice/soffice，无法离线转换PPT。请安装 LibreOffice 或使用 Docker 镜像。")

        output_dir = deck_dir / "converted"
        output_dir.mkdir(parents=True, exist_ok=True)
        command = [
            soffice,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir),
            str(original_path),
        ]
        self._run(command, "PPT 转 PDF 失败")

        candidates = list(output_dir.glob("*.pdf"))
        if not candidates:
            raise PresentationAssetError("PPT 转换完成但未生成 PDF 文件。")
        pdf_path = deck_dir / "deck.pdf"
        shutil.move(str(candidates[0]), pdf_path)
        return pdf_path

    def _render_pdf_pages(self, pdf_path: Path, slides_dir: Path) -> list[Path]:
        pdftoppm = shutil.which("pdftoppm")
        if not pdftoppm:
            return self._render_pdf_pages_with_pymupdf(pdf_path, slides_dir)

        prefix = slides_dir / "slide"
        command = [
            pdftoppm,
            "-png",
            "-r",
            "144",
            str(pdf_path),
            str(prefix),
        ]
        self._run(command, "PDF 转图片失败")

        image_paths = sorted(slides_dir.glob("slide-*.png"), key=self._natural_key)
        if not image_paths:
            raise PresentationAssetError("PDF 转图片完成但未生成幻灯片页面。")
        return image_paths

    def _render_pdf_pages_with_pymupdf(self, pdf_path: Path, slides_dir: Path) -> list[Path]:
        try:
            import fitz
        except ImportError as exc:
            raise PresentationAssetError("未找到 Poppler/pdftoppm 或 PyMuPDF，无法生成PPT页图。请安装 poppler-utils、PyMuPDF 或使用 Docker 镜像。") from exc

        image_paths: list[Path] = []
        try:
            with fitz.open(pdf_path) as document:
                if document.page_count == 0:
                    raise PresentationAssetError("PDF 文件没有可渲染页面。")
                matrix = fitz.Matrix(2, 2)
                for page_index in range(document.page_count):
                    page = document.load_page(page_index)
                    pixmap = page.get_pixmap(matrix=matrix, alpha=False)
                    target = slides_dir / f"slide-{page_index + 1}.png"
                    pixmap.save(target)
                    image_paths.append(target)
        except PresentationAssetError:
            raise
        except Exception as exc:
            raise PresentationAssetError(f"PDF 转图片失败：{exc}") from exc

        return image_paths

    def _run(self, command: list[str], message: str) -> None:
        try:
            result = subprocess.run(command, capture_output=True, check=False, text=True, timeout=120)
        except subprocess.TimeoutExpired as exc:
            raise PresentationAssetError(f"{message}：转换超时。") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise PresentationAssetError(f"{message}：{detail or '转换工具返回错误。'}")

    def _media_url(self, path: Path) -> str:
        relative = path.resolve().relative_to(self.settings.media_path.resolve())
        return f"{self.settings.MEDIA_URL_PREFIX}/{relative.as_posix()}"

    def _natural_key(self, path: Path) -> Iterable[int | str]:
        return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.name)]
