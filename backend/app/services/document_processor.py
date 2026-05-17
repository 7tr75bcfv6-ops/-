from pathlib import Path
from typing import BinaryIO, List, Optional

from fastapi import UploadFile
from langchain_text_splitters import RecursiveCharacterTextSplitter


class DocumentProcessor:
    """文档解析与文本分块服务。支持 txt/md/pdf/docx 常见知识库格式。"""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "。", "！", "？", ";", "；", ",", "，", " ", ""],
        )

    async def process_upload(self, file: UploadFile, upload_dir: Path) -> tuple[str, str, Path, List[str]]:
        upload_dir.mkdir(parents=True, exist_ok=True)
        filename = Path(file.filename or "knowledge.txt").name
        target = upload_dir / filename
        content = await file.read()
        target.write_bytes(content)

        text = self.extract_text(target, raw_bytes=content)
        chunks = self.split_text(text)
        return filename, text, target, chunks

    def extract_text(self, path: Path, raw_bytes: Optional[bytes] = None) -> str:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self._extract_pdf(path)
        if suffix == ".docx":
            return self._extract_docx(path)
        if suffix in {".txt", ".md", ".csv", ".json"}:
            data = raw_bytes if raw_bytes is not None else path.read_bytes()
            return data.decode("utf-8", errors="ignore").strip()

        data = raw_bytes if raw_bytes is not None else path.read_bytes()
        fallback = data.decode("utf-8", errors="ignore").strip()
        return fallback or f"{path.name} 已上传，但当前未识别该文件格式，请接入对应解析器。"

    def split_text(self, content: str) -> List[str]:
        clean = content.strip()
        if not clean:
            return []
        return [chunk.strip() for chunk in self.text_splitter.split_text(clean) if chunk.strip()]

    def _extract_pdf(self, path: Path) -> str:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(page.strip() for page in pages if page.strip())

    def _extract_docx(self, path: Path) -> str:
        from docx import Document

        document = Document(str(path))
        paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
        return "\n".join(paragraphs)

