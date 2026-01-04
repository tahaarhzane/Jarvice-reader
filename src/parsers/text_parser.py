"""
Text Parser - Parser pour fichiers texte (TXT, MD, RTF basique)
"""
import chardet
import re
from pathlib import Path
from typing import Dict, Optional
from .base_parser import BaseParser, BookMetadata


class TextParser(BaseParser):
    """
    Parser pour fichiers texte brut

    Supporte:
    - TXT (fichiers texte standard)
    - MD (Markdown)
    - Détection automatique de l'encodage
    - Préservation des paragraphes
    - Extraction basique de métadonnées
    """

    # Patterns pour détecter les métadonnées dans le texte
    TITLE_PATTERNS = [
        r'^Title:\s*(.+)$',
        r'^Titre:\s*(.+)$',
        r'^#\s+(.+)$',  # Markdown title
    ]

    AUTHOR_PATTERNS = [
        r'^Author:\s*(.+)$',
        r'^Auteur:\s*(.+)$',
        r'^By:\s*(.+)$',
    ]

    def __init__(self, file_path: Path):
        """
        Initialise le parser de texte

        Args:
            file_path: Chemin vers le fichier texte
        """
        super().__init__(file_path)
        self.encoding = self._detect_encoding()
        self.metadata.encoding = self.encoding

    def _detect_encoding(self) -> str:
        """
        Détecte l'encodage du fichier

        Returns:
            str: Encodage détecté (ex: 'utf-8', 'latin-1')
        """
        with open(self.file_path, 'rb') as f:
            raw_data = f.read()
            result = chardet.detect(raw_data)

            encoding = result['encoding']
            confidence = result['confidence']

            # Utiliser UTF-8 par défaut si faible confiance
            if confidence < 0.7:
                encoding = 'utf-8'

            # Fallback pour les encodages Windows courants
            if encoding and encoding.lower().startswith('windows'):
                encoding = 'cp1252'

            return encoding or 'utf-8'

    def extract_text(self) -> str:
        """
        Extrait le texte du fichier

        Returns:
            str: Texte complet avec préservation des paragraphes
        """
        try:
            # Essayer l'encodage détecté
            with open(self.file_path, 'r', encoding=self.encoding) as f:
                text = f.read()

        except UnicodeDecodeError:
            # Fallback: essayer utf-8
            try:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    text = f.read()
                self.encoding = 'utf-8'

            except UnicodeDecodeError:
                # Dernier recours: latin-1 (accepte tous les octets)
                with open(self.file_path, 'r', encoding='latin-1') as f:
                    text = f.read()
                self.encoding = 'latin-1'

        # Normaliser les fins de ligne
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        return text

    def extract_metadata(self) -> Dict[str, any]:
        """
        Extrait les métadonnées du fichier

        Cherche des patterns de titre/auteur dans les premières lignes

        Returns:
            Dict: Métadonnées extraites
        """
        # Lire les premières lignes pour les métadonnées
        try:
            with open(self.file_path, 'r', encoding=self.encoding) as f:
                first_lines = [f.readline().strip() for _ in range(20)]

            # Chercher le titre
            title = self._extract_from_patterns(first_lines, self.TITLE_PATTERNS)
            if not title:
                # Utiliser le nom de fichier comme titre
                title = self.file_path.stem.replace('_', ' ').replace('-', ' ')
                title = ' '.join(word.capitalize() for word in title.split())

            self.metadata.title = title

            # Chercher l'auteur
            author = self._extract_from_patterns(first_lines, self.AUTHOR_PATTERNS)
            self.metadata.author = author

            # Compter les mots
            text = self.extract_text()
            self.metadata.total_words = len(text.split())

        except Exception as e:
            # En cas d'erreur, utiliser les valeurs par défaut
            self.metadata.title = self.file_path.stem
            self.metadata.author = None

        return {
            'title': self.metadata.title,
            'author': self.metadata.author,
            'language': self.metadata.language,
            'total_words': self.metadata.total_words,
            'encoding': self.metadata.encoding,
            'source_file': str(self.metadata.source_file),
        }

    def _extract_from_patterns(self, lines: list, patterns: list) -> Optional[str]:
        """
        Extrait une valeur d'une liste de lignes en utilisant des patterns regex

        Args:
            lines: Liste de lignes de texte
            patterns: Liste de patterns regex à tester

        Returns:
            Optional[str]: Première correspondance trouvée ou None
        """
        for line in lines:
            for pattern in patterns:
                match = re.match(pattern, line, re.IGNORECASE)
                if match:
                    return match.group(1).strip()
        return None

    def get_paragraphs(self) -> list:
        """
        Extrait les paragraphes du texte

        Un paragraphe est défini comme une suite de lignes non vides

        Returns:
            list: Liste des paragraphes
        """
        text = self.extract_text()

        # Séparer les paragraphes (lignes vides)
        paragraphs = re.split(r'\n\s*\n', text)

        # Nettoyer chaque paragraphe
        paragraphs = [
            ' '.join(line.strip() for line in p.split('\n'))
            for p in paragraphs
            if p.strip()
        ]

        return paragraphs

    def validate(self) -> bool:
        """
        Valide que le fichier est un fichier texte valide

        Returns:
            bool: True si le fichier est valide
        """
        if not super().validate():
            return False

        # Vérifier que c'est bien du texte
        try:
            with open(self.file_path, 'r', encoding=self.encoding) as f:
                f.read(1000)  # Lire les 1000 premiers caractères
            return True
        except Exception:
            return False
