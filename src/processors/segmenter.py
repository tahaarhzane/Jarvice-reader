"""
Text Segmenter - Segmentation optimisée pour TTS
"""
import re
from typing import List


class TextSegmenter:
    """
    Segmenter intelligent pour optimiser la synthèse TTS

    Règles de segmentation:
    - Respecter les limites de caractères du modèle (max 3000)
    - Terminer toujours les paragraphes complets
    - Respecter les limites de phrases
    - Préserver la ponctuation naturelle
    - Éviter de couper les dialogues
    """

    # Limites de Kokoro
    MAX_SEGMENT_CHARS = 3000
    MIN_SEGMENT_CHARS = 500
    OPTIMAL_SEGMENT_CHARS = 2000

    # Patterns de fin de phrase
    SENTENCE_ENDINGS = r'(?<=[.!?])\s+(?=[A-Z])'
    DIALOG_PATTERN = r'([«"\' ].*?[»"\'])'

    def __init__(
        self,
        max_chars: int = MAX_SEGMENT_CHARS,
        min_chars: int = MIN_SEGMENT_CHARS,
        respect_paragraphs: bool = True
    ):
        """
        Initialise le segmenter

        Args:
            max_chars: Taille maximale d'un segment
            min_chars: Taille minimale d'un segment
            respect_paragraphs: Respecter les limites de paragraphes
        """
        self.max_chars = max_chars
        self.min_chars = min_chars
        self.respect_paragraphs = respect_paragraphs

    def segment(self, text: str) -> List[str]:
        """
        Segment le texte en morceaux optimisés pour le TTS

        Args:
            text: Texte à segmenter

        Returns:
            List[str]: Liste des segments
        """
        if not text or not text.strip():
            return []

        # Nettoyer le texte
        text = self._preprocess_text(text)

        # Diviser en paragraphes
        paragraphs = self._split_paragraphs(text)

        if not paragraphs:
            return [text]

        # Grouper les paragraphes en segments
        segments = self._group_paragraphs(paragraphs)

        # Diviser les paragraphes trop longs
        segments = self._split_long_segments(segments)

        return segments

    def _preprocess_text(self, text: str) -> str:
        """
        Prétraite le texte avant segmentation

        Args:
            text: Texte brut

        Returns:
            str: Texte prétraité
        """
        # Normaliser les espaces
        text = re.sub(r'\s+', ' ', text)

        # Corriger les espaces autour de la ponctuation
        text = re.sub(r'\s+([.,!?:;])', r'\1', text)
        text = re.sub(r'([«"\'\(])\s+', r'\1', text)
        text = re.sub(r'\s+([»"\'])', r'\1', text)

        # S'assurer qu'il y a un espace après la ponctuation forte
        text = re.sub(r'([.!?])([A-Z])', r'\1 \2', text)

        return text.strip()

    def _split_paragraphs(self, text: str) -> List[str]:
        """
        Divise le texte en paragraphes

        Un paragraphe est défini comme une suite de phrases séparées par
        des sauts de ligne multiples.

        Args:
            text: Texte à diviser

        Returns:
            List[str]: Liste des paragraphes
        """
        # Diviser par sauts de ligne multiples
        paragraphs = re.split(r'\n\s*\n', text)

        # Nettoyer et filtrer
        paragraphs = [
            p.strip()
            for p in paragraphs
            if p.strip() and len(p.strip()) > 10
        ]

        return paragraphs

    def _group_paragraphs(self, paragraphs: List[str]) -> List[str]:
        """
        Groupe les paragraphes en segments de taille optimale

        Args:
            paragraphs: Liste des paragraphes

        Returns:
            List[str]: Liste des segments groupés
        """
        segments = []
        current_segment = []
        current_length = 0

        for para in paragraphs:
            para_len = len(para)

            # Si le paragraphe dépasse la limite max, le garder seul
            if para_len > self.max_chars:
                # Sauvegarder le segment en cours
                if current_segment:
                    segments.append('\n\n'.join(current_segment))
                    current_segment = []
                    current_length = 0

                # Ajouter le long paragraphe comme segment unique
                segments.append(para)
                continue

            # Vérifier si on peut ajouter ce paragraphe
            if current_length + para_len + 2 <= self.max_chars:  # +2 pour \n\n
                current_segment.append(para)
                current_length += para_len + 2
            else:
                # Sauvegarder le segment en cours
                if current_segment:
                    segments.append('\n\n'.join(current_segment))

                # Commencer un nouveau segment
                current_segment = [para]
                current_length = para_len

        # Ajouter le dernier segment
        if current_segment:
            segments.append('\n\n'.join(current_segment))

        return segments

    def _split_long_segments(self, segments: List[str]) -> List[str]:
        """
        Divise les segments qui dépassent la limite maximale

        Essaie de respecter:
        1. Les limites de phrases
        2. Les limites de dialogues
        3. Les virgules (dernier recours)

        Args:
            segments: Liste des segments

        Returns:
            List[str]: Liste des segments avec les longs divisés
        """
        final_segments = []

        for segment in segments:
            if len(segment) <= self.max_chars:
                final_segments.append(segment)
                continue

            # Segment trop long, le diviser intelligemment
            sub_segments = self._smart_split(segment)
            final_segments.extend(sub_segments)

        return final_segments

    def _smart_split(self, text: str) -> List[str]:
        """
        Divise intelligemment un texte trop long

        Args:
            text: Texte à diviser

        Returns:
            List[str]: Sous-segments
        """
        if len(text) <= self.max_chars:
            return [text]

        # Stratégie 1: Diviser par phrases complètes
        parts = self._split_by_sentences(text)

        if all(len(p) <= self.max_chars for p in parts):
            return parts

        # Stratégie 2: Diviser par virgules (dernier recours)
        return self._split_by_commas(text)

    def _split_by_sentences(self, text: str) -> List[str]:
        """
        Divise le texte en essayant de respecter les limites de phrases

        Args:
            text: Texte à diviser

        Returns:
            List[str]: Sous-segments
        """
        segments = []
        current_segment = []
        current_length = 0

        # Diviser par fins de phrases
        sentences = re.split(r'(?<=[.!?])\s+', text)

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            sentence_len = len(sentence)

            # Si la phrase elle-même est trop longue
            if sentence_len > self.max_chars:
                # Sauvegarder le segment en cours
                if current_segment:
                    segments.append(' '.join(current_segment))
                    current_segment = []
                    current_length = 0

                # Diviser la phrase par virgules
                sub_parts = self._split_by_commas(sentence)
                segments.extend(sub_parts[:-1])
                current_segment = [sub_parts[-1]] if sub_parts else []
                current_length = len(current_segment[0]) if current_segment else 0
                continue

            # Vérifier si on peut ajouter cette phrase
            if current_length + sentence_len + 1 <= self.max_chars:  # +1 pour l'espace
                current_segment.append(sentence)
                current_length += sentence_len + 1
            else:
                # Sauvegarder le segment en cours
                if current_segment:
                    segments.append(' '.join(current_segment))

                # Commencer un nouveau segment
                current_segment = [sentence]
                current_length = sentence_len

        # Ajouter le dernier segment
        if current_segment:
            segments.append(' '.join(current_segment))

        return segments

    def _split_by_commas(self, text: str) -> List[str]:
        """
        Divise le texte par virgules (dernier recours)

        Args:
            text: Texte à diviser

        Returns:
            List[str]: Sous-segments
        """
        segments = []
        current_segment = []
        current_length = 0

        # Diviser par virgules
        parts = text.split(',')

        for i, part in enumerate(parts):
            part = part.strip()
            if not part:
                continue

            # Ajouter la virgule sauf pour le dernier élément
            if i < len(parts) - 1:
                part += ','

            part_len = len(part)

            # Vérifier si on peut ajouter cette partie
            if current_length + part_len + 1 <= self.max_chars:
                current_segment.append(part)
                current_length += part_len + 1
            else:
                # Sauvegarder le segment en cours
                if current_segment:
                    segments.append(' '.join(current_segment))

                # Commencer un nouveau segment
                current_segment = [part]
                current_length = part_len

        # Ajouter le dernier segment
        if current_segment:
            segments.append(' '.join(current_segment))

        # Si un segment est encore trop long, couper brutalement
        final_segments = []
        for seg in segments:
            while len(seg) > self.max_chars:
                final_segments.append(seg[:self.max_chars])
                seg = seg[self.max_chars:]
            if seg:
                final_segments.append(seg)

        return final_segments

    def estimate_segments_count(self, text: str) -> int:
        """
        Estime le nombre de segments nécessaires pour un texte

        Args:
            text: Texte à analyser

        Returns:
            int: Nombre estimé de segments
        """
        if not text:
            return 0

        total_chars = len(text)
        return max(1, (total_chars + self.OPTIMAL_SEGMENT_CHARS - 1) // self.OPTIMAL_SEGMENT_CHARS)

    def get_segment_stats(self, text: str) -> dict:
        """
        Retourne des statistiques sur la segmentation

        Args:
            text: Texte à analyser

        Returns:
            dict: Statistiques de segmentation
        """
        segments = self.segment(text)

        if not segments:
            return {
                'total_segments': 0,
                'total_chars': 0,
                'avg_chars': 0,
                'min_chars': 0,
                'max_chars': 0,
            }

        lengths = [len(s) for s in segments]

        return {
            'total_segments': len(segments),
            'total_chars': sum(lengths),
            'avg_chars': sum(lengths) / len(lengths),
            'min_chars': min(lengths),
            'max_chars': max(lengths),
        }
