"""
Base Parser - Interface abstraite pour tous les parsers
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Dict


@dataclass
class Chapter:
    """Représente un chapitre d'un livre"""
    number: int
    title: str
    text: str
    start_pos: int
    end_pos: int
    word_count: int = 0

    def __post_init__(self):
        """Calculate word count if not provided"""
        if self.word_count == 0:
            self.word_count = len(self.text.split())


@dataclass
class BookMetadata:
    """Métadonnées d'un livre"""
    title: Optional[str] = None
    author: Optional[str] = None
    language: Optional[str] = None
    total_words: int = 0
    total_chapters: int = 0
    source_file: Optional[Path] = None
    encoding: Optional[str] = None


class BaseParser(ABC):
    """
    Interface abstraite pour tous les parsers de fichiers

    Tous les parsers doivent implémenter ces méthodes pour assurer
    une cohérence dans le traitement des différents formats de fichiers.
    """

    def __init__(self, file_path: Path):
        """
        Initialise le parser

        Args:
            file_path: Chemin vers le fichier à parser
        """
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        self.metadata = BookMetadata(source_file=self.file_path)

    @abstractmethod
    def extract_text(self) -> str:
        """
        Extrait le texte intégral du fichier

        Returns:
            str: Texte complet du livre
        """
        pass

    @abstractmethod
    def extract_metadata(self) -> Dict[str, any]:
        """
        Extrait les métadonnées du fichier

        Returns:
            Dict: Dictionnaire contenant les métadonnées
                  (titre, auteur, langue, etc.)
        """
        pass

    def get_toc(self) -> List[Chapter]:
        """
        Extrait la table des matières si disponible

        Cette méthode peut être surchargée par les parsers qui
        supportent l'extraction de TOC native (PDF, EPUB, etc.)

        Returns:
            List[Chapter]: Liste des chapitres avec positions
        """
        return []

    def validate(self) -> bool:
        """
        Valide que le fichier est dans le format attendu

        Returns:
            bool: True si le fichier est valide
        """
        return self.file_path.exists() and self.file_path.is_file()

    def get_file_size(self) -> int:
        """
        Retourne la taille du fichier en octets

        Returns:
            int: Taille du fichier en octets
        """
        return self.file_path.stat().st_size

    def get_file_extension(self) -> str:
        """
        Retourne l'extension du fichier

        Returns:
            str: Extension du fichier (sans le point)
        """
        return self.file_path.suffix.lstrip('.')


def get_parser(file_path: Path) -> 'BaseParser':
    """
    Factory function qui retourne le parser approprié pour un fichier

    Args:
        file_path: Chemin vers le fichier

    Returns:
        BaseParser: Instance du parser approprié
    """
    from .text_parser import TextParser
    from .pdf_parser import PDFParser

    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    # Formats texte
    if extension in ['.txt', '.text', '.md']:
        return TextParser(file_path)

    # Formats PDF
    elif extension in ['.pdf']:
        return PDFParser(file_path)

    else:
        raise ValueError(
            f"Unsupported file format: {extension}\n"
            f"Supported formats: TXT, PDF"
        )
