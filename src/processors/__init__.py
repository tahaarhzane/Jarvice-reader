"""Processors module - Chapter detection and segmentation"""

from .chapter_detector import ChapterDetector, ChapterMatch
from .segmenter import TextSegmenter
from .text_cleaner import TextCleaner

__all__ = [
    'ChapterDetector',
    'ChapterMatch',
    'TextSegmenter',
    'TextCleaner',
]
