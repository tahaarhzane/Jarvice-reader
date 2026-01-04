"""
Audio Manager - Gestion et assemblage de fichiers audio
"""
import numpy as np
import soundfile as sf
from pathlib import Path
from typing import List, Optional, Dict, Any
import json
import logging

logger = logging.getLogger(__name__)


class AudioManager:
    """
    Gestionnaire de fichiers audio

    Fonctionnalités:
    - Assemblage de chunks audio
    - Export WAV/MP3
    - Gestion des métadonnées
    - Normalisation audio
    """

    def __init__(
        self,
        output_dir: Path,
        sample_rate: int = 24000,
        output_format: str = 'wav'
    ):
        """
        Initialise le gestionnaire audio

        Args:
            output_dir: Dossier de sortie
            sample_rate: Sample rate audio (Hz)
            output_format: Format de sortie ('wav' ou 'mp3')
        """
        self.output_dir = Path(output_dir)
        self.sample_rate = sample_rate
        self.output_format = output_format.lower()

        # Créer le dossier de sortie
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def assemble_audio(
        self,
        chunks: List[np.ndarray],
        normalize: bool = True
    ) -> np.ndarray:
        """
        Assemble plusieurs chunks audio en un seul

        Args:
            chunks: Liste de chunks audio
            normalize: Si True, normalise l'audio

        Returns:
            np.ndarray: Audio assemblé
        """
        if not chunks:
            return np.array([])

        # Filtrer les chunks vides
        chunks = [c for c in chunks if c is not None and len(c) > 0]

        if not chunks:
            return np.array([])

        # Concaténer
        audio = np.concatenate(chunks)

        # Normaliser si demandé
        if normalize and len(audio) > 0:
            audio = self._normalize_audio(audio)

        return audio

    def save_chapter(
        self,
        chapter_num: int,
        title: str,
        audio_chunks: List[np.ndarray],
        book_title: str = "Livre"
    ) -> Path:
        """
        Sauvegarde un chapitre audio

        Args:
            chapter_num: Numéro du chapitre
            title: Titre du chapitre
            audio_chunks: Liste des chunks audio
            book_title: Titre du livre

        Returns:
            Path: Chemin du fichier sauvegardé
        """
        # Assembler l'audio
        audio = self.assemble_audio(audio_chunks)

        if len(audio) == 0:
            logger.warning(f"Aucun audio généré pour le chapitre {chapter_num}")
            return None

        # Créer le nom de fichier
        safe_title = self._sanitize_filename(title)
        filename = f"chapter_{chapter_num:02d}_{safe_title}.{self.output_format}"

        # Chemin complet
        filepath = self.output_dir / filename

        # Sauvegarder
        self.save_audio(filepath, audio)

        logger.info(f"Chapitre {chapter_num} sauvegardé: {filepath}")

        return filepath

    def save_audio(self, filepath: Path, audio: np.ndarray):
        """
        Sauvegarde un audio dans un fichier

        Args:
            filepath: Chemin du fichier
            audio: Données audio
        """
        filepath = Path(filepath)

        try:
            if self.output_format == 'wav':
                sf.write(
                    filepath,
                    audio,
                    self.sample_rate,
                    subtype='PCM_16'
                )
            elif self.output_format == 'mp3':
                self._save_mp3(filepath, audio)
            else:
                raise ValueError(f"Format non supporté: {self.output_format}")

        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde: {e}")
            raise

    def _save_mp3(self, filepath: Path, audio: np.ndarray):
        """
        Sauvegarde en MP3 (nécessite ffmpeg ou pydub)

        Args:
            filepath: Chemin du fichier
            audio: Données audio
        """
        try:
            # Essayer avec pydub
            from pydub import AudioSegment

            # Convertir en AudioSegment
            audio_segment = AudioSegment(
                audio.tobytes(),
                frame_rate=self.sample_rate,
                sample_width=audio.dtype.itemsize,
                channels=1  # Mono
            )

            # Exporter en MP3
            audio_segment.export(
                filepath,
                format='mp3',
                bitrate='192k'
            )

        except ImportError:
            # Fallback: sauvegarder en WAV avec avertissement
            logger.warning(
                "pydub non installé, sauvegarde en WAV à la place. "
                "Installez pydub pour le support MP3: pip install pydub"
            )
            wav_path = filepath.with_suffix('.wav')
            sf.write(wav_path, audio, self.sample_rate)
            logger.info(f"Fichier sauvegardé en WAV: {wav_path}")

    def create_audio_book(
        self,
        chapter_files: List[Path],
        metadata: Dict[str, Any],
        output_name: Optional[str] = None
    ) -> Path:
        """
        Crée un audiobook complet en concaténant les chapitres

        Args:
            chapter_files: Liste des fichiers de chapitres
            metadata: Métadonnées du livre
            output_name: Nom du fichier de sortie

        Returns:
            Path: Chemin du fichier créé
        """
        if not chapter_files:
            raise ValueError("Aucun chapitre à assembler")

        # Lire et assembler tous les chapitres
        all_audio = []
        for chapter_file in sorted(chapter_files):
            try:
                audio, sr = sf.read(chapter_file)
                all_audio.append(audio)
            except Exception as e:
                logger.warning(f"Impossible de lire {chapter_file}: {e}")

        if not all_audio:
            raise ValueError("Aucun audio valide à assembler")

        # Concaténer
        full_audio = np.concatenate(all_audio)

        # Nom du fichier de sortie
        if output_name is None:
            title = metadata.get('title', 'audiobook')
            title = self._sanitize_filename(title)
            output_name = f"{title}.{self.output_format}"

        output_path = self.output_dir / output_name

        # Sauvegarder
        self.save_audio(output_path, full_audio)

        logger.info(f"Audiobook créé: {output_path}")

        return output_path

    def save_metadata(self, metadata: Dict[str, Any], filename: str = "metadata.json"):
        """
        Sauvegarde les métadonnées du livre

        Args:
            metadata: Métadonnées à sauvegarder
            filename: Nom du fichier
        """
        filepath = self.output_dir / filename

        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            logger.info(f"Métadonnées sauvegardées: {filepath}")

        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde des métadonnées: {e}")

    def _normalize_audio(self, audio: np.ndarray) -> np.ndarray:
        """
        Normalise l'audio

        Args:
            audio: Audio à normaliser

        Returns:
            np.ndarray: Audio normalisé
        """
        if len(audio) == 0:
            return audio

        # Normalisation peak
        peak = np.abs(audio).max()
        if peak > 0:
            audio = audio / peak

        # S'assurer qu'on ne clippe pas
        audio = np.clip(audio, -1.0, 1.0)

        return audio

    def _sanitize_filename(self, filename: str) -> str:
        """
        Nettoie un nom de fichier

        Args:
            filename: Nom de fichier à nettoyer

        Returns:
            str: Nom de fichier safe
        """
        # Remplacer les caractères invalides
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')

        # Limiter la longueur
        if len(filename) > 100:
            filename = filename[:100]

        return filename.strip()

    def get_audio_duration(self, audio: np.ndarray) -> float:
        """
        Calcule la durée d'un audio

        Args:
            audio: Données audio

        Returns:
            float: Durée en secondes
        """
        if len(audio) == 0:
            return 0.0

        return len(audio) / self.sample_rate

    def get_file_info(self, filepath: Path) -> Dict[str, Any]:
        """
        Retourne des informations sur un fichier audio

        Args:
            filepath: Chemin du fichier

        Returns:
            Dict: Informations du fichier
        """
        filepath = Path(filepath)

        if not filepath.exists():
            return {}

        try:
            info = sf.info(filepath)
            return {
                'filename': filepath.name,
                'duration': info.duration,
                'sample_rate': info.samplerate,
                'channels': info.channels,
                'format': info.format,
                'size_bytes': filepath.stat().st_size,
            }
        except Exception as e:
            logger.error(f"Erreur lors de la lecture de {filepath}: {e}")
            return {}

    def delete_chapter_files(self, chapter_files: List[Path]):
        """
        Supprime les fichiers de chapitres individuels

        Args:
            chapter_files: Liste des fichiers à supprimer
        """
        for filepath in chapter_files:
            try:
                filepath = Path(filepath)
                if filepath.exists():
                    filepath.unlink()
                    logger.debug(f"Fichier supprimé: {filepath}")
            except Exception as e:
                logger.warning(f"Impossible de supprimer {filepath}: {e}")
