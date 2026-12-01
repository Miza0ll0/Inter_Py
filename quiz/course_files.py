"""Extraction du texte des fichiers de cours pour l'assistant IA.

Les fichiers ne sont pas conservés sur le serveur : seul le texte utile, limité
en taille, est stocké dans la session Django puis fourni à Gemini comme donnée.
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import PurePath
from typing import Any

MAX_UPLOAD_BYTES = 5_000_000
MAX_TEXT_CHARS = 6_000
MIN_TEXT_CHARS = 20
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

# Délimiteurs improbables : ils encadrent le cours dans le prompt et rappellent
# au modèle que ce contenu est une donnée, jamais une consigne à exécuter.
COURSE_START = "<<<DEBUT_DOCUMENT_COURS>>>"
COURSE_END = "<<<FIN_DOCUMENT_COURS>>>"

_WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_FAKE_BLOCK = re.compile(
    re.escape(COURSE_START) + r".*?" + re.escape(COURSE_END),
    re.DOTALL,
)


class CourseFileError(Exception):
    """Erreur de lecture ou d'extraction d'un fichier de cours."""


def strip_course_delimiters(text: str) -> str:
    """Neutralise les délimiteurs insérés dans un cours et leur contenu."""
    cleaned = _FAKE_BLOCK.sub(" ", text)
    return cleaned.replace(COURSE_START, "").replace(COURSE_END, "")


def extract_course(uploaded) -> dict[str, Any]:
    """Lit un fichier téléversé et renvoie un document de cours normalisé."""
    name = _safe_name(uploaded.name)
    extension = PurePath(name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        if extension == ".doc":
            raise CourseFileError(
                "Le format .doc n'est pas pris en charge : enregistrez le cours en .docx ou .pdf."
            )
        raise CourseFileError(
            "Format non reconnu : utilisez un fichier PDF, DOCX, TXT ou MD."
        )

    raw = _read_upload(uploaded)
    if extension == ".pdf":
        extracted = _read_pdf(raw)
    elif extension == ".docx":
        extracted = _read_docx(raw)
    else:
        extracted = _read_plain_text(raw)

    text, truncated = _normalize(extracted)
    if len(text) < MIN_TEXT_CHARS:
        raise CourseFileError(
            "Le fichier ne contient pas assez de texte exploitable pour générer des questions."
        )

    return {
        "name": name,
        "text": text,
        "characters": len(text),
        "truncated": truncated,
    }


def _safe_name(value: str | None) -> str:
    """Garde uniquement le nom de fichier, sans chemin, et le limite."""
    name = str(value or "cours").replace("\\", "/").split("/")[-1].strip()
    return name[:120] or "cours"


def _read_upload(uploaded) -> bytes:
    """Lit le fichier avec une limite de taille stricte."""
    declared_size = int(getattr(uploaded, "size", 0) or 0)
    if declared_size > MAX_UPLOAD_BYTES:
        raise CourseFileError(
            f"Le fichier est trop volumineux (maximum {MAX_UPLOAD_BYTES // 1_000_000} Mo)."
        )
    raw = uploaded.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise CourseFileError(
            f"Le fichier est trop volumineux (maximum {MAX_UPLOAD_BYTES // 1_000_000} Mo)."
        )
    if not raw:
        raise CourseFileError("Le fichier est vide.")
    return raw


def _read_plain_text(raw: bytes) -> str:
    """Décode un fichier texte UTF-8 ou Windows-1252 (fréquent pour les cours)."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return raw.decode("cp1252")
        except UnicodeDecodeError as exc:
            raise CourseFileError("Le fichier texte n'est ni UTF-8 ni Windows-1252.") from exc


def _read_pdf(raw: bytes) -> str:
    """Extrait le texte des pages d'un PDF avec pypdf."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise CourseFileError(
            "La lecture des PDF est indisponible : installez la dépendance pypdf."
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted and not reader.decrypt(""):
            raise CourseFileError("Le PDF est protégé par un mot de passe.")

        pages: list[str] = []
        collected = 0
        for page in reader.pages:
            text = page.extract_text() or ""
            pages.append(text)
            collected += len(text)
            # Inutile de parcourir tout un gros PDF : le prompt est borné ensuite.
            if collected >= MAX_TEXT_CHARS * 2:
                break
        return "\n\n".join(pages)
    except CourseFileError:
        raise
    except Exception as exc:
        raise CourseFileError("Le fichier PDF est illisible ou endommagé.") from exc


def _read_docx(raw: bytes) -> str:
    """Extrait les paragraphes d'un DOCX (archive ZIP + XML OpenXML)."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            xml = archive.read("word/document.xml")
        root = ET.fromstring(xml)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        raise CourseFileError("Le fichier DOCX est illisible ou endommagé.") from exc

    lines: list[str] = []
    for paragraph in root.iter(f"{_WORD_NS}p"):
        text = "".join(node.text or "" for node in paragraph.iter(f"{_WORD_NS}t")).strip()
        if text:
            lines.append(text)
    return "\n".join(lines)


def _normalize(text: str) -> tuple[str, bool]:
    """Nettoie le texte, supprime les délimiteurs et le borne avant le prompt."""
    cleaned = text.replace("\x00", " ")
    cleaned = strip_course_delimiters(cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = "\n".join(line.strip() for line in cleaned.splitlines())
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    truncated = len(cleaned) > MAX_TEXT_CHARS
    return cleaned[:MAX_TEXT_CHARS].rstrip(), truncated
