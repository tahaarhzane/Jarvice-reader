"""
PDF Parser - Parser avancé pour fichiers PDF
"""
import re
from pathlib import Path
from typing import Dict, Optional, List, Tuple
from .base_parser import BaseParser, BookMetadata, Chapter


class PDFParser(BaseParser):
    """
    Parser pour fichiers PDF avec support avancé

    Fonctionnalités:
    - Extraction texte via PyMuPDF (rapide)
    - Fallback via pdfplumber si nécessaire
    - Table des matières native
    - Détection de chapitres par heuristique
    - Métadonnées PDF (titre, auteur)
    """

    def __init__(self, file_path: Path):
        """
        Initialise le parser PDF

        Args:
            file_path: Chemin vers le fichier PDF
        """
        super().__init__(file_path)
        self.doc = None
        self.use_pdfplumber = False

    def _open_document(self):
        """Ouvre le document PDF avec le bon backend"""
        if self.doc is not None:
            return

        try:
            import fitz  # PyMuPDF
            self.doc = fitz.open(self.file_path)

            # Vérifier qu'il y a du texte extractible
            if self._has_extractable_text():
                self.use_pdfplumber = False
            else:
                # Si pas de texte, essayer pdfplumber (OCR)
                self._try_pdfplumber()

        except Exception as e:
            # Fallback à pdfplumber
            self._try_pdfplumber()

    def _has_extractable_text(self) -> bool:
        """Vérifie si le PDF a du texte extractible"""
        if self.doc is None:
            return False

        # Vérifier les 3 premières pages
        for page_num in range(min(3, len(self.doc))):
            page = self.doc[page_num]
            text = page.get_text()
            if len(text.strip()) > 50:
                return True

        return False

    def _try_pdfplumber(self):
        """Essaye d'utiliser pdfplumber comme backend"""
        try:
            import pdfplumber
            self.use_pdfplumber = True
            # pdfplumber n'a pas besoin de document ouvert à l'avance
            self.doc = None
        except ImportError:
            raise ImportError(
                "PDF cannot be parsed. Neither PyMuPDF nor pdfplumber is available. "
                "Install them with: pip install PyMuPDF pdfplumber"
            )

    def extract_text(self) -> str:
        """
        Extrait le texte de toutes les pages

        Returns:
            str: Texte complet du PDF
        """
        self._open_document()

        if not self.use_pdfplumber:
            return self._extract_text_with_pymupdf()
        else:
            return self._extract_text_with_pdfplumber()

    def _extract_text_with_pymupdf(self) -> str:
        """Extrait le texte avec PyMuPDF (rapide)"""
        import fitz

        full_text = []

        for page_num in range(len(self.doc)):
            page = self.doc[page_num]
            text = page.get_text()

            # Nettoyer le texte de la page
            text = self._clean_page_text(text)
            full_text.append(text)

        return '\n\n'.join(full_text)

    def _extract_text_with_pdfplumber(self) -> str:
        """Extrait le texte avec pdfplumber (plus robuste)"""
        import pdfplumber

        full_text = []

        with pdfplumber.open(self.file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ''
                text = self._clean_page_text(text)
                full_text.append(text)

        return '\n\n'.join(full_text)

    def _clean_page_text(self, text: str) -> str:
        """
        Nettoie le texte extrait d'une page

        Args:
            text: Texte brut de la page

        Returns:
            str: Texte nettoyé
        """
        # Supprimer les numéros de page isolés
        text = re.sub(r'\n\s*\d+\s*\n', '\n', text)

        # Supprimer les lignes de pieds de page courants
        text = re.sub(r'\n.*?Page\s+\d+.*?\n', '\n', text)

        # Normaliser les espaces
        text = re.sub(r'[ \t]+', ' ', text)

        # Supprimer les lignes vides multiples
        text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)

        return text.strip()

    def extract_metadata(self) -> Dict[str, any]:
        """
        Extrait les métadonnées du PDF

        Returns:
            Dict: Métadonnées du PDF
        """
        self._open_document()

        if not self.use_pdfplumber:
            return self._extract_metadata_pymupdf()
        else:
            return self._extract_metadata_pdfplumber()

    def _extract_metadata_pymupdf(self) -> Dict[str, any]:
        """Extrait les métadonnées avec PyMuPDF"""
        import fitz

        # Métadonnées PDF natives
        metadata = self.doc.metadata

        title = metadata.get('title', '')
        author = metadata.get('author', '')
        subject = metadata.get('subject', '')

        # Utiliser le nom de fichier si pas de titre
        if not title or title.lower() in ['untitled', '']:
            title = self.file_path.stem.replace('_', ' ').replace('-', ' ')
            title = ' '.join(word.capitalize() for word in title.split())

        # Compter les pages et mots
        total_pages = len(self.doc)
        text = self.extract_text()
        total_words = len(text.split())

        return {
            'title': title,
            'author': author or None,
            'subject': subject or None,
            'total_pages': total_pages,
            'total_words': total_words,
            'language': self.metadata.language,
            'source_file': str(self.metadata.source_file),
        }

    def _extract_metadata_pdfplumber(self) -> Dict[str, any]:
        """Extrait les métadonnées avec pdfplumber"""
        import pdfplumber

        with pdfplumber.open(self.file_path) as pdf:
            metadata = pdf.metadata or {}

            title = metadata.get('Title', '')
            author = metadata.get('Author', '')

            if not title:
                title = self.file_path.stem.replace('_', ' ').replace('-', ' ')
                title = ' '.join(word.capitalize() for word in title.split())

            total_pages = len(pdf.pages)
            text = self.extract_text()
            total_words = len(text.split())

            return {
                'title': title,
                'author': author or None,
                'total_pages': total_pages,
                'total_words': total_words,
                'language': self.metadata.language,
                'source_file': str(self.metadata.source_file),
            }

    def get_toc(self) -> List[Chapter]:
        """
        Extrait la table des matières native du PDF

        Returns:
            List[Chapter]: Liste des chapitres trouvés dans la TOC
        """
        self._open_document()

        if self.use_pdfplumber:
            return []  # pdfplumber n'a pas de TOC native

        return self._extract_toc_pymupdf()

    def _extract_toc_pymupdf(self) -> List[Chapter]:
        """Extrait la TOC avec PyMuPDF"""
        import fitz

        toc = self.doc.get_toc()

        if not toc:
            return []

        chapters = []
        text = self.extract_text()
        char_positions = self._get_char_positions(text)

        for i, entry in enumerate(toc):
            level, title, page_num = entry

            # S'assurer que level est un int
            try:
                level = int(level)
            except (ValueError, TypeError):
                continue

            # S'assurer que page_num est un int
            try:
                page_num = int(page_num)
            except (ValueError, TypeError):
                continue

            # Ignorer les entrées de trop haut niveau
            if level > 2:
                continue

            # Trouver la position du texte dans le document
            start_pos = char_positions.get(page_num, 0)

            # Trouver la fin (prochain chapitre ou fin du document)
            next_chapter_page = None
            for j in range(i + 1, len(toc)):
                next_level = toc[j][1]
                try:
                    next_level = int(next_level)
                except (ValueError, TypeError):
                    continue

                if next_level <= 2:  # Niveau similaire
                    next_chapter_page = toc[j][2]
                    try:
                        next_chapter_page = int(next_chapter_page)
                    except (ValueError, TypeError):
                        continue
                    break

            if next_chapter_page:
                end_pos = char_positions.get(next_chapter_page, len(text))
            else:
                end_pos = len(text)

            # Extraire le texte du chapitre
            chapter_text = text[start_pos:end_pos].strip()

            if len(chapter_text) > 100:  # Chapitre significatif
                chapters.append(Chapter(
                    number=len(chapters) + 1,
                    title=title,
                    text=chapter_text,
                    start_pos=start_pos,
                    end_pos=end_pos
                ))

        return chapters

    def _get_char_positions(self, text: str) -> Dict[int, int]:
        """
        Estime la position en caractères de chaque page

        Args:
            text: Texte complet du document

        Returns:
            Dict[int, int]: Mapping numéro de page -> position caractère
        """
        # Approximation basée sur le nombre total de pages
        if not self.doc:
            return {}

        total_pages = len(self.doc)
        total_chars = len(text)
        chars_per_page = total_chars // total_pages

        positions = {}
        for page_num in range(1, total_pages + 1):
            positions[page_num] = (page_num - 1) * chars_per_page

        return positions

    def validate(self) -> bool:
        """
        Valide que le fichier est un PDF valide

        Returns:
            bool: True si le fichier est un PDF valide
        """
        if not super().validate():
            return False

        # Vérifier l'extension
        if self.file_path.suffix.lower() != '.pdf':
            return False

        # Tenter d'ouvrir le document
        try:
            self._open_document()

            if not self.use_pdfplumber:
                return len(self.doc) > 0
            else:
                import pdfplumber
                with pdfplumber.open(self.file_path) as pdf:
                    return len(pdf.pages) > 0

        except Exception:
            return False

    def __del__(self):
        """Ferme le document à la destruction"""
        if self.doc is not None and not self.use_pdfplumber:
            try:
                self.doc.close()
            except Exception:
                pass
