"""
Text Cleaner - Nettoyage et normalisation du texte pour TTS
"""
import re
import unicodedata
from typing import List, Tuple


class TextCleaner:
    """
    Nettoyeur de texte pour optimiser la synthèse vocale

    Fonctionnalités:
    - Suppression des artefacts de formatage
    - Normalisation des espaces et ponctuation
    - Gestion des abréviations
    - Expansion des symboles
    - Correction des problèmes courants
    """

    # Abréviations courantes à étendre
    ABBREVIATIONS = {
        # Français
        'M.': 'Monsieur',
        'Mme': 'Madame',
        'Mlle': 'Mademoiselle',
        'Dr': 'Docteur',
        'Pr': 'Professeur',
        'Mgr': 'Monseigneur',
        'S.à r.l.': 'société à responsabilité limitée',
        'SARL': 'société à responsabilité limitée',
        'SA': 'société anonyme',
        'etc.': 'et cetera',
        'cf.': 'confer',
        'ibid.': 'ibidem',
        'vol.': 'volume',
        't.': 'tome',
        'p.': 'page',
        'pp.': 'pages',
        'éd': 'édition',
        'fig.': 'figure',
        'ex.': 'exemple',
        'nbr': 'numéro',

        # Anglais
        'Mr.': 'Mister',
        'Mrs.': 'Misses',
        'Ms.': 'Miss',
        'Prof.': 'Professor',
        'Dr.': 'Doctor',
        'Sr.': 'Senior',
        'Jr.': 'Junior',
        'etc': 'et cetera',
        'i.e.': 'that is',
        'e.g.': 'for example',
        'vs.': 'versus',
        'No.': 'number',
    }

    # Symboles à convertir en mots
    SYMBOLS = {
        '&': 'et',
        '@': 'arobase',
        '€': 'euros',
        '$': 'dollars',
        '£': 'livres',
        '¥': 'yens',
        '%': 'pour cent',
        '°': 'degrés',
        '±': 'plus ou moins',
        '≤': 'inférieur ou égal à',
        '≥': 'supérieur ou égal à',
        '≈': 'environ',
        '≠': 'différent de',
        '→': 'vers',
        '←': 'de',
        '©': 'copyright',
        '®': 'marque déposée',
        '™': 'marque',
    }

    # Patterns de nettoyage
    PATTERNS_TO_REMOVE = [
        # URLs
        r'https?://[^\s]+',
        r'www\.[^\s]+',

        # Emails
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',

        # Numéros de téléphone
        r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',

        # Codes/ISBNs
        r'\bISBN\s+\d[-\s\d]+\d\b',
        r'\bISSN\s+\d{4}-\d{4}\b',

        # Notes de bas de page
        r'\[\d+\]',
        r'\[\w+\]',

        # Artifacts PDF
        r'\f',  # Form feed
        r'\x0c',  # Form feed (alt)
    ]

    def __init__(
        self,
        expand_abbreviations: bool = True,
        normalize_quotes: bool = True,
        remove_urls: bool = True,
        language: str = 'fr'
    ):
        """
        Initialise le nettoyeur de texte

        Args:
            expand_abbreviations: Étendre les abréviations
            normalize_quotes: Normaliser les guillemets
            remove_urls: Supprimer URLs et emails
            language: Langue principale ('fr' ou 'en')
        """
        self.expand_abbreviations = expand_abbreviations
        self.normalize_quotes = normalize_quotes
        self.remove_urls = remove_urls
        self.language = language

    def clean(self, text: str) -> str:
        """
        Nettoie et normalise le texte pour le TTS

        Args:
            text: Texte à nettoyer

        Returns:
            str: Texte nettoyé
        """
        if not text:
            return ''

        # 1. Supprimer les artefacts
        text = self._remove_artifacts(text)

        # 2. Normaliser les guillemets
        if self.normalize_quotes:
            text = self._normalize_quotes(text)

        # 3. Normaliser la ponctuation
        text = self._normalize_punctuation(text)

        # 4. Étendre les abréviations
        if self.expand_abbreviations:
            text = self._expand_abbreviations(text)

        # 5. Convertir les symboles
        text = self._convert_symbols(text)

        # 6. Normaliser les espaces
        text = self._normalize_whitespace(text)

        # 7. Normaliser l'Unicode
        text = self._normalize_unicode(text)

        return text.strip()

    def _remove_artifacts(self, text: str) -> str:
        """Supprime les artefacts de formatage"""
        # Appliquer tous les patterns de suppression
        for pattern in self.PATTERNS_TO_REMOVE:
            text = re.sub(pattern, '', text)

        # Supprimer les en-têtes et pieds de page courants
        text = re.sub(r'(?i)page\s+\d+\s*de\s*\d+', '', text)
        text = re.sub(r'(?i)chapitre\s+\d+', '', text)

        return text

    def _normalize_quotes(self, text: str) -> str:
        """Normalise les guillemets vers des guillemets français"""
        # Guillemets français
        text = re.sub(r'["\']([\s\w]+)["\']', r'" \1 "', text)
        text = re.sub(r"(['\'])([\s\w]+)\1", r'" \2 "', text)

        return text

    def _normalize_punctuation(self, text: str) -> str:
        """Normalise la ponctuation"""
        # Espaces autour de la ponctuation
        text = re.sub(r'\s+([.,!?;:])', r'\1', text)
        text = re.sub(r'([«"\'(])\s+', r'\1', text)
        text = re.sub(r'\s+([»"\')])', r'\1', text)

        # Espaces après la ponctuation forte
        text = re.sub(r'([.!?])([A-Z])', r'\1 \2', text)

        # Points de suspension unifiés
        text = re.sub(r'\.{2,}', '...', text)
        text = re.sub(r'…', '...', text)

        # Tirets unifiés
        text = re.sub(r'–', '-', text)
        text = re.sub(r'—', ' -- ', text)

        return text

    def _expand_abbreviations(self, text: str) -> str:
        """Étend les abréviations courantes"""
        # Trier par longueur décroissante pour éviter les remplacements partiels
        sorted_abbr = sorted(
            self.ABBREVIATIONS.items(),
            key=lambda x: len(x[0]),
            reverse=True
        )

        for abbr, expansion in sorted_abbr:
            # Remplacer avec préservation de la casse
            pattern = r'\b' + re.escape(abbr) + r'\b'
            text = re.sub(pattern, expansion, text)

        return text

    def _convert_symbols(self, text: str) -> str:
        """Convertit les symboles en mots"""
        for symbol, word in self.SYMBOLS.items():
            text = text.replace(symbol, f' {word} ')

        return text

    def _normalize_whitespace(self, text: str) -> str:
        """Normalise les espaces"""
        # Remplacer les espaces multiples par un seul
        text = re.sub(r' +', ' ', text)

        # Remplacer les tabulations par des espaces
        text = re.sub(r'\t+', ' ', text)

        # Normaliser les sauts de ligne
        text = re.sub(r'\r\n', '\n', text)
        text = re.sub(r'\r', '\n', text)

        # Supprimer les espaces en début/fin de ligne
        lines = text.split('\n')
        lines = [line.strip() for line in lines]
        text = '\n'.join(lines)

        # Supprimer les lignes vides multiples
        text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)

        return text

    def _normalize_unicode(self, text: str) -> str:
        """Normalise les caractères Unicode"""
        # Normalisation NFC
        text = unicodedata.normalize('NFC', text)

        # Supprimer les caractères de contrôle sauf \n
        text = ''.join(
            c for c in text
            if not unicodedata.category(c).startswith('C') or c == '\n'
        )

        return text

    def clean_for_tts(self, text: str) -> str:
        """
        Nettoie spécifiquement pour la synthèse vocale

        Applique des nettoyages supplémentaires pour optimiser
        la prononciation par le TTS

        Args:
            text: Texte à nettoyer

        Returns:
            str: Texte optimisé pour TTS
        """
        text = self.clean(text)

        # Corrections spécifiques TTS
        text = self._fix_numbers(text)
        text = self._fix_dates(text)
        text = self._fix_acronyms(text)

        return text

    def _fix_numbers(self, text: str) -> str:
        """
        Améliore la prononciation des nombres

        Args:
            text: Texte contenant des nombres

        Returns:
            str: Texte avec nombres améliorés
        """
        # Séparer les nombres collés aux mots
        text = re.sub(r'(\d)([A-Za-z])', r'\1 \2', text)
        text = re.sub(r'([A-Za-z])(\d)', r'\1 \2', text)

        return text

    def _fix_dates(self, text: str) -> str:
        """
        Améliore la prononciation des dates

        Args:
            text: Texte contenant des dates

        Returns:
            str: Texte avec dates améliorées
        """
        # Format YYYY-MM-DD -> jour mois année
        text = re.sub(
            r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b',
            r'\3/\2/\1',
            text
        )

        return text

    def _fix_acronyms(self, text: str) -> str:
        """
        Améliore la prononciation des acronymes

        Args:
            text: Texte contenant des acronymes

        Returns:
            str: Texte avec acronymes améliorés
        """
        # Ajouter des espaces entre les lettres des acronymes en majuscules
        text = re.sub(
            r'\b([A-Z]{2,})\b',
            lambda m: ' '.join(list(m.group(1))),
            text
        )

        return text

    def get_cleaning_stats(self, original: str, cleaned: str) -> dict:
        """
        Retourne des statistiques sur le nettoyage

        Args:
            original: Texte original
            cleaned: Texte nettoyé

        Returns:
            dict: Statistiques de nettoyage
        """
        original_chars = len(original)
        cleaned_chars = len(cleaned)

        return {
            'original_chars': original_chars,
            'cleaned_chars': cleaned_chars,
            'chars_removed': original_chars - cleaned_chars,
            'reduction_percent': (1 - cleaned_chars / original_chars) * 100 if original_chars > 0 else 0,
        }
