"""
Chapter Detector - Détection intelligente des chapitres
"""
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.base_parser import Chapter


@dataclass
class ChapterMatch:
    """Représente une correspondance de chapitre trouvée"""
    title: str
    position: int
    line_number: int
    confidence: float = 1.0


class ChapterDetector:
    """
    Détecteur de chapitres multi-passes

    Stratégie de détection:
    1. TOC native du document
    2. Patterns explicites (Chapitre X, Chapter X, etc.)
    3. Analyse structurelle (changements de format)
    4. Segmentation par longueur (fallback)
    """

    # Patterns de détection de chapitres
    CHAPTER_PATTERNS = [
        # Français
        (r'^Chapitre\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.95, 'fr'),
        (r'^CHAPITRE\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.95, 'fr'),
        (r'^\d+\.\s+([A-Z][^.]+)$', 0.90, 'fr'),  # "1. Titre"
        (r'^Partie\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.85, 'fr'),
        (r'^PARTIE\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.85, 'fr'),
        (r'^Livre\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.80, 'fr'),

        # Anglais
        (r'^Chapter\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.95, 'en'),
        (r'^CHAPTER\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.95, 'en'),
        (r'^Part\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.85, 'en'),
        (r'^PART\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.85, 'en'),
        (r'^Book\s+[IVXLCDM\d]+[\s:.:\-]\s*(.+)$', 0.80, 'en'),

        # Patterns universels
        (r'^\s*[IVXLCDM]+\.\s+([A-Z][^.]+\.?)$', 0.85, 'universal'),
        (r'^\s*\d+\.\s+([A-Z][^.]+\.?)$', 0.80, 'universal'),
    ]

    # Titres à ignorer (faux positifs)
    IGNORE_TITLES = [
        'table des matières',
        'table of contents',
        'introduction',
        'introduction',
        'préface',
        'preface',
        'appendice',
        'appendix',
        'index',
        'bibliographie',
        'bibliography',
        'à propos',
        'about',
        'remerciements',
        'acknowledgments',
        'éditorial',
        'editorial',
    ]

    # Limites de validation
    MIN_CHAPTER_WORDS = 500
    MAX_CHAPTER_WORDS = 50000
    MIN_CHAPTERS = 2
    MAX_CHAPTERS = 500

    def __init__(self, min_words: int = MIN_CHAPTER_WORDS, max_words: int = MAX_CHAPTER_WORDS):
        """
        Initialise le détecteur de chapitres

        Args:
            min_words: Nombre minimum de mots par chapitre
            max_words: Nombre maximum de mots par chapitre
        """
        self.min_words = min_words
        self.max_words = max_words

    def detect(self, text: str, toc_chapters: Optional[List[Chapter]] = None) -> List[Chapter]:
        """
        Détecte les chapitres dans un texte

        Args:
            text: Texte complet du livre
            toc_chapters: Chapitres de la TOC native (optionnel)

        Returns:
            List[Chapter]: Liste des chapitres détectés
        """
        # Pass 1: TOC native
        if toc_chapters and len(toc_chapters) > 0:
            validated = self._validate_chapters(toc_chapters, text)
            if validated:
                return validated

        # Pass 2: Patterns de chapitres
        chapters = self._find_chapter_markers(text)
        if chapters:
            validated = self._validate_chapters(chapters, text)
            if validated:
                return validated

        # Pass 3: Analyse structurelle
        chapters = self._analyze_structure(text)
        if chapters:
            validated = self._validate_chapters(chapters, text)
            if validated:
                return validated

        # Pass 4: Fallback segmentation
        return self._fallback_segmentation(text)

    def _find_chapter_markers(self, text: str) -> List[Chapter]:
        """
        Trouve les marqueurs de chapitres par patterns

        Args:
            text: Texte à analyser

        Returns:
            List[Chapter]: Chapitres détectés
        """
        lines = text.split('\n')
        matches = []

        for line_num, line in enumerate(lines):
            line = line.strip()

            if not line or len(line) < 3:
                continue

            # Tester tous les patterns
            for pattern, confidence, lang in self.CHAPTER_PATTERNS:
                match = re.match(pattern, line, re.MULTILINE | re.IGNORECASE)
                if match:
                    title = match.group(1).strip() if match.groups() else line

                    # Ignorer les titres à ignorer
                    if self._should_ignore_title(title):
                        continue

                    matches.append(ChapterMatch(
                        title=title,
                        position=self._find_line_position(text, line_num, lines),
                        line_number=line_num,
                        confidence=confidence
                    ))
                    break  # Un seul pattern par ligne

        # Trier par position et fusionner les doublons
        matches = sorted(matches, key=lambda m: m.position)
        matches = self._deduplicate_matches(matches)

        # Créer les chapitres
        return self._create_chapters_from_matches(text, matches)

    def _analyze_structure(self, text: str) -> List[Chapter]:
        """
        Analyse la structure du texte pour trouver les chapitres

        Cherche:
        - Lignes en majuscules isolées
        - Changements de style/format
        - Séparateurs

        Args:
            text: Texte à analyser

        Returns:
            List[Chapter]: Chapitres détectés
        """
        lines = text.split('\n')
        matches = []

        for line_num, line in enumerate(lines):
            line = line.strip()

            # Ligne potentiellement un titre si:
            # - Court (< 100 caractères)
            # - Principalement en majuscules
            # - Pas de ponctuation finale sauf point
            if (3 < len(line) < 100 and
                line.isupper() and
                not any(c in line for c in '!?:;') and
                line.count(' ') < 10):

                # Vérifier que c'est une ligne isolée
                is_isolated = True
                if line_num > 0 and lines[line_num - 1].strip():
                    if len(lines[line_num - 1].strip()) > 50:
                        is_isolated = False
                if line_num < len(lines) - 1 and lines[line_num + 1].strip():
                    if len(lines[line_num + 1].strip()) > 50:
                        is_isolated = False

                if is_isolated and not self._should_ignore_title(line):
                    matches.append(ChapterMatch(
                        title=line.title(),
                        position=self._find_line_position(text, line_num, lines),
                        line_number=line_num,
                        confidence=0.70
                    ))

        if not matches:
            return []

        matches = sorted(matches, key=lambda m: m.position)
        matches = self._deduplicate_matches(matches)

        return self._create_chapters_from_matches(text, matches)

    def _fallback_segmentation(self, text: str) -> List[Chapter]:
        """
        Segmentation par longueur (fallback)

        Divise le texte en segments de ~5000 mots

        Args:
            text: Texte à segmenter

        Returns:
            List[Chapter]: Chapitres créés par segmentation
        """
        target_words = 5000
        words = text.split()
        total_words = len(words)

        if total_words < self.min_words:
            # Un seul chapitre
            return [Chapter(
                number=1,
                title="Chapitre unique",
                text=text,
                start_pos=0,
                end_pos=len(text),
                word_count=total_words
            )]

        chapters = []
        current_pos = 0
        chapter_num = 1

        while current_pos < total_words:
            # Calculer la fin du chapitre
            end_pos = min(current_pos + target_words, total_words)

            # Trouver une bonne coupe (respect des paragraphes)
            if end_pos < total_words:
                # Reculer jusqu'à trouver une phrase complète
                for i in range(end_pos, current_pos + self.min_words, -1):
                    if i < len(words) and words[i].endswith(('.', '!', '?')):
                        end_pos = i + 1
                        break

            # Extraire le texte du chapitre
            chapter_words = words[current_pos:end_pos]
            chapter_text = ' '.join(chapter_words)
            start_char = len(' '.join(words[:current_pos]))
            end_char = len(' '.join(words[:end_pos]))

            chapters.append(Chapter(
                number=chapter_num,
                title=f"Chapitre {chapter_num}",
                text=chapter_text,
                start_pos=start_char,
                end_pos=end_char,
                word_count=len(chapter_words)
            ))

            current_pos = end_pos
            chapter_num += 1

        return chapters

    def _validate_chapters(self, chapters: List[Chapter], text: str) -> Optional[List[Chapter]]:
        """
        Valide et filtre les chapitres

        Args:
            chapters: Liste des chapitres à valider
            text: Texte complet

        Returns:
            Optional[List[Chapter]]: Chapitres validés ou None si invalides
        """
        if not chapters:
            return None

        # Vérifier le nombre de chapitres
        if not (self.MIN_CHAPTERS <= len(chapters) <= self.MAX_CHAPTERS):
            return None

        # Vérifier les chevauchements
        for i in range(len(chapters) - 1):
            if chapters[i].end_pos > chapters[i + 1].start_pos:
                # Chevauchement détecté
                return None

        # Vérifier la longueur des chapitres
        valid_chapters = []
        for ch in chapters:
            word_count = len(ch.text.split())
            if self.min_words <= word_count <= self.max_words:
                valid_chapters.append(ch)

        # Au moins 50% des chapitres doivent être valides
        if len(valid_chapters) < len(chapters) * 0.5:
            return None

        return valid_chapters

    def _create_chapters_from_matches(self, text: str, matches: List[ChapterMatch]) -> List[Chapter]:
        """
        Crée des chapitres à partir des correspondances

        Args:
            text: Texte complet
            matches: Correspondances trouvées

        Returns:
            List[Chapter]: Liste des chapitres
        """
        if not matches:
            return []

        chapters = []

        for i, match in enumerate(matches):
            # Trouver le début et la fin
            start_pos = match.position

            if i + 1 < len(matches):
                end_pos = matches[i + 1].position
            else:
                end_pos = len(text)

            # Extraire le texte
            chapter_text = text[start_pos:end_pos].strip()

            # Ignorer si trop court
            if len(chapter_text.split()) < self.min_words:
                continue

            chapters.append(Chapter(
                number=len(chapters) + 1,
                title=match.title,
                text=chapter_text,
                start_pos=start_pos,
                end_pos=end_pos
            ))

        return chapters

    def _should_ignore_title(self, title: str) -> bool:
        """Vérifie si un titre doit être ignoré"""
        title_lower = title.lower().strip()
        return any(ignore in title_lower for ignore in self.IGNORE_TITLES)

    def _deduplicate_matches(self, matches: List[ChapterMatch]) -> List[ChapterMatch]:
        """Élimine les correspondances en double (trop proches)"""
        if not matches:
            return []

        deduped = [matches[0]]

        for match in matches[1:]:
            # Si trop proche du dernier (moins de 1000 caractères)
            if match.position - deduped[-1].position < 1000:
                # Garder celui avec la plus haute confiance
                if match.confidence > deduped[-1].confidence:
                    deduped[-1] = match
            else:
                deduped.append(match)

        return deduped

    def _find_line_position(self, text: str, line_num: int, lines: List[str]) -> int:
        """Trouve la position en caractères d'une ligne"""
        position = 0
        for i in range(line_num):
            position += len(lines[i]) + 1  # +1 pour le \n
        return position
