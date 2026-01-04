"""
Pipeline - Orchestration complète de la conversion
"""
import logging
import sys
from pathlib import Path
from typing import List, Optional
from datetime import datetime
import time

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.base_parser import get_parser, Chapter
from processors.chapter_detector import ChapterDetector
from processors.segmenter import TextSegmenter
from processors.text_cleaner import TextCleaner
from core.tts_engine import KokoroEngine
from core.audio_manager import AudioManager
from config import Config

logger = logging.getLogger(__name__)


class ConversionPipeline:
    """
    Pipeline complet de conversion livre → audiobook

    Étapes:
    1. Parsing du fichier (TXT/PDF)
    2. Détection des chapitres
    3. Sélection des chapitres à convertir
    4. Pour chaque chapitre:
       - Nettoyage du texte
       - Segmentation
       - Synthèse TTS
       - Sauvegarde audio
    5. Génération des métadonnées
    """

    def __init__(
        self,
        config: Config,
        input_file: Path
    ):
        """
        Initialise le pipeline

        Args:
            config: Configuration globale
            input_file: Fichier d'entrée
        """
        self.config = config
        self.input_file = Path(input_file)

        # Initialiser les composants
        self.parser = get_parser(self.input_file)
        self.detector = ChapterDetector()
        self.segmenter = TextSegmenter(
            max_chars=config.max_segment_length,
            min_chars=config.min_segment_length,
            respect_paragraphs=config.respect_paragraphs
        )
        self.cleaner = TextCleaner(language='fr')
        self.tts = KokoroEngine(
            voice=config.voice,
            device=config.device,
            use_fp16=config.mixed_precision
        )
        self.audio_manager = AudioManager(
            output_dir=config.output_dir,
            sample_rate=config.sample_rate,
            output_format=config.output_format
        )

        # Statistiques
        self.stats = {
            'start_time': None,
            'end_time': None,
            'total_words': 0,
            'total_chapters': 0,
            'converted_chapters': 0,
            'total_segments': 0,
            'total_duration': 0,
        }

    def run(
        self,
        chapters: Optional[List[int]] = None,
        convert_all: bool = False,
        single_file: bool = False
    ) -> dict:
        """
        Exécute le pipeline complet

        Args:
            chapters: Liste des numéros de chapitres à convertir
            convert_all: Si True, convertir tous les chapitres
            single_file: Si True, génère un seul fichier pour tout le livre

        Returns:
            dict: Statistiques de conversion
        """
        self.stats['start_time'] = time.time()

        try:
            # 1. Extraction du texte
            logger.info("📖 Extraction du texte...")
            text = self.parser.extract_text()
            metadata = self.parser.extract_metadata()

            # S'assurer que total_words est un int
            total_words = metadata.get('total_words', len(text.split()))
            self.stats['total_words'] = int(total_words) if total_words else len(text.split())

            # 2. Détection des chapitres
            logger.info("🔍 Détection des chapitres...")
            toc_chapters = self.parser.get_toc()
            all_chapters = self.detector.detect(text, toc_chapters)

            self.stats['total_chapters'] = len(all_chapters)

            if not all_chapters:
                logger.warning("Aucun chapitre détecté, conversion du texte complet")
                all_chapters = [Chapter(
                    number=1,
                    title="Texte complet",
                    text=text,
                    start_pos=0,
                    end_pos=len(text),
                    word_count=len(text.split())
                )]

            # 3. Sélection des chapitres
            selected_chapters = self._select_chapters(
                all_chapters,
                chapters,
                convert_all
            )

            if not selected_chapters:
                raise ValueError("Aucun chapitre sélectionné pour la conversion")

            logger.info(f"📚 {len(selected_chapters)} chapitre(s) à convertir")

            # 4. Conversion de chaque chapitre
            chapter_files = []

            for chapter in selected_chapters:
                logger.info(f"🎙️ Conversion: {chapter.title}")

                try:
                    output_file = self._convert_chapter(chapter)
                    if output_file:
                        chapter_files.append(output_file)
                        self.stats['converted_chapters'] += 1

                except Exception as e:
                    logger.error(f"Erreur lors de la conversion du chapitre {chapter.number}: {e}")
                    continue

            # 5. Sauvegarder les métadonnées
            self._save_metadata(metadata, selected_chapters, chapter_files)

            # 6. Créer un audiobook complet
            if single_file and len(chapter_files) > 1:
                try:
                    audiobook_file = self.audio_manager.create_audio_book(
                        chapter_files,
                        metadata,
                        output_name=f"{metadata.get('title', 'audiobook')}.{self.config.output_format}"
                    )
                    logger.info(f"📦 Audiobook complet créé: {audiobook_file}")
                except Exception as e:
                    logger.warning(f"Impossible de créer l'audiobook complet: {e}")

            self.stats['end_time'] = time.time()

            # Log final
            duration = self.stats['end_time'] - self.stats['start_time']
            logger.info(f"✅ Conversion terminée en {duration:.1f}s")

            return self.stats

        except Exception as e:
            logger.error(f"Erreur lors de la conversion: {e}")
            raise

    def _select_chapters(
        self,
        all_chapters: List[Chapter],
        chapter_numbers: Optional[List[int]],
        convert_all: bool
    ) -> List[Chapter]:
        """
        Sélectionne les chapitres à convertir

        Args:
            all_chapters: Tous les chapitres détectés
            chapter_numbers: Numéros de chapitres demandés
            convert_all: Convertir tous les chapitres

        Returns:
            List[Chapter]: Chapitres sélectionnés
        """
        if convert_all:
            return all_chapters

        if chapter_numbers:
            # Filtrer par numéro
            selected = []
            for num in chapter_numbers:
                for ch in all_chapters:
                    if ch.number == num:
                        selected.append(ch)
                        break
            return selected

        # Par défaut, ne rien convertir
        return []

    def _convert_chapter(self, chapter: Chapter) -> Optional[Path]:
        """
        Convertit un chapitre en audio

        Args:
            chapter: Chapitre à convertir

        Returns:
            Optional[Path]: Chemin du fichier audio créé
        """
        # 1. Nettoyer le texte
        text = self.cleaner.clean_for_tts(chapter.text)

        if not text or len(text.split()) < 10:
            logger.warning(f"Chapitre {chapter.number} trop court, ignoré")
            return None

        # 2. Segmenter
        segments = self.segmenter.segment(text)
        self.stats['total_segments'] += len(segments)

        logger.debug(f"  {len(segments)} segments à synthétiser")

        # 3. Synthétiser chaque segment
        audio_chunks = []

        for i, segment in enumerate(segments):
            try:
                for chunk in self.tts.synthesize(segment, streaming=True):
                    if chunk is not None and len(chunk) > 0:
                        audio_chunks.append(chunk)

                # Progression
                if (i + 1) % 5 == 0:
                    logger.debug(f"  {i + 1}/{len(segments)} segments traités")

            except Exception as e:
                logger.warning(f"Erreur lors de la synthèse du segment {i}: {e}")
                continue

        # 4. Assembler et sauvegarder
        if audio_chunks:
            output_file = self.audio_manager.save_chapter(
                chapter_num=chapter.number,
                title=chapter.title,
                audio_chunks=audio_chunks,
                book_title=self.input_file.stem
            )

            # Estimer la durée
            audio = self.audio_manager.assemble_audio(audio_chunks)
            duration = self.audio_manager.get_audio_duration(audio)
            self.stats['total_duration'] += duration

            return output_file

        return None

    def _save_metadata(
        self,
        book_metadata: dict,
        chapters: List[Chapter],
        chapter_files: List[Path]
    ):
        """
        Sauvegarde les métadonnées de la conversion

        Args:
            book_metadata: Métadonnées du livre
            chapters: Chapitres convertis
            chapter_files: Fichiers audio créés
        """
        duration_seconds = self.stats.get('total_duration', 0) or 0
        start_time = self.stats.get('start_time', time.time())
        end_time = self.stats.get('end_time') or time.time()
        conversion_time = end_time - start_time

        metadata = {
            'book': {
                'title': book_metadata.get('title', self.input_file.stem),
                'author': book_metadata.get('author'),
                'source_file': str(self.input_file),
                'total_words': self.stats.get('total_words', 0),
                'conversion_date': datetime.now().isoformat(),
            },
            'audio': {
                'voice': self.config.voice,
                'quality': self.config.quality,
                'total_duration_seconds': duration_seconds,
                'total_duration_formatted': self._format_duration(duration_seconds),
                'sample_rate': self.config.sample_rate,
                'format': self.config.output_format,
            },
            'chapters': [],
            'stats': {
                'total_chapters': len(chapters),
                'converted_chapters': len(chapter_files),
                'total_segments': self.stats.get('total_segments', 0),
                'conversion_time_seconds': conversion_time,
                'average_speed_ratio': duration_seconds / conversion_time if conversion_time > 0 else 0,
            }
        }

        # Ajouter les infos de chaque chapitre
        for ch, filepath in zip(chapters, chapter_files):
            file_info = self.audio_manager.get_file_info(filepath)
            metadata['chapters'].append({
                'number': ch.number,
                'title': ch.title,
                'file': str(filepath.name),
                'word_count': ch.word_count,
                'duration_seconds': file_info.get('duration', 0),
                'segments': self.segmenter.estimate_segments_count(ch.text),
            })

        self.audio_manager.save_metadata(metadata)

    def _format_duration(self, seconds: float) -> str:
        """
        Formate une durée en heures:minutes:secondes

        Args:
            seconds: Durée en secondes

        Returns:
            str: Durée formatée
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)

        if hours > 0:
            return f"{hours}h {minutes}m {secs}s"
        elif minutes > 0:
            return f"{minutes}m {secs}s"
        else:
            return f"{secs}s"

    def cleanup(self):
        """Libère les ressources"""
        try:
            self.tts.cleanup()
        except Exception as e:
            logger.warning(f"Erreur lors du nettoyage: {e}")
