"""
TTS Engine - Wrapper optimisé pour Kokoro-82M
"""
import torch
import numpy as np
from typing import Generator, Optional, List
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class KokoroEngine:
    """
    Moteur TTS basé sur Kokoro-82M

    Optimisé pour RTX 4070 Super avec:
    - Support CUDA
    - Mixed precision (FP16)
    - Streaming pour réduire la latence
    - Gestion mémoire optimisée
    """

    def __init__(
        self,
        voice: str = 'af_heart',
        device: str = 'cuda',
        language: str = 'a',  # 'a' pour auto-detect
        use_fp16: bool = True
    ):
        """
        Initialise le moteur TTS

        Args:
            voice: Identifiant de la voix Kokoro
            device: Device PyTorch ('cuda' ou 'cpu')
            language: Code langue ('a' = auto-detect, 'f' = français, 'e' = anglais)
            use_fp16: Utiliser la précision mixte (FP16)
        """
        self.voice = voice
        self.device_str = device
        self.language = language
        self.use_fp16 = use_fp16

        # Déterminer le device
        if device == 'cuda' and not torch.cuda.is_available():
            logger.warning("CUDA non disponible, basculement sur CPU")
            self.device = torch.device('cpu')
            self.use_fp16 = False
        else:
            self.device = torch.device(device)

        # Optimisations CUDA
        if self.device.type == 'cuda':
            self._setup_cuda_optimizations()

        # Pipeline Kokoro (chargé paresseusement)
        self._pipeline = None

    def _setup_cuda_optimizations(self):
        """Configure les optimisations CUDA"""
        # Activer le benchmark pour les tailles fixes
        torch.backends.cudnn.benchmark = True

        # Autoriser TF32 pour Ampere+ (RTX 4070)
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

        # Limiter l'utilisation de la mémoire GPU
        torch.cuda.set_per_process_memory_fraction(0.9)

    @property
    def pipeline(self):
        """Charge le pipeline Kokoro de manière paresseuse"""
        if self._pipeline is None:
            self._load_pipeline()
        return self._pipeline

    def _load_pipeline(self):
        """Charge le pipeline Kokoro"""
        try:
            from kokoro import KPipeline

            logger.info(f"Chargement du pipeline Kokoro sur {self.device}...")
            self._pipeline = KPipeline(
                lang_code=self.language,
                device=self.device
            )
            logger.info("Pipeline Kokoro chargé avec succès")

        except ImportError:
            raise ImportError(
                "Kokoro n'est pas installé. "
                "Installez-le avec: pip install kokoro"
            )
        except Exception as e:
            raise RuntimeError(f"Erreur lors du chargement de Kokoro: {e}")

    def synthesize(
        self,
        text: str,
        streaming: bool = True
    ) -> Generator[np.ndarray, None, None]:
        """
        Synthétise du texte en audio

        Args:
            text: Texte à synthétiser
            streaming: Si True, yield les chunks audio au fur et à mesure

        Yields:
            np.ndarray: Chunks audio (sample rate 24000 Hz)
        """
        if not text or not text.strip():
            return

        # Nettoyer le texte
        text = text.strip()

        try:
            if streaming:
                yield from self._synthesize_streaming(text)
            else:
                audio = self._synthesize_full(text)
                yield audio

        except Exception as e:
            logger.error(f"Erreur lors de la synthèse: {e}")
            raise

    def _synthesize_streaming(self, text: str) -> Generator[np.ndarray, None, None]:
        """
        Synthétise avec streaming pour réduire la latence

        Args:
            text: Texte à synthétiser

        Yields:
            np.ndarray: Chunks audio
        """
        # Context pour la précision mixte
        autocast = torch.cuda.amp.autocast if self.use_fp16 and self.device.type == 'cuda' else torch.no_grad

        with autocast():
            # Générer l'audio
            generator = self.pipeline(
                text,
                voice=self.voice,
                speed=1.0,
                split_pattern=r'\n+'
            )

            for i, (gs, ps, audio) in enumerate(generator):
                if audio is not None and len(audio) > 0:
                    yield audio

    def _synthesize_full(self, text: str) -> np.ndarray:
        """
        Synthétise le texte complet en une seule fois

        Args:
            text: Texte à synthétiser

        Returns:
            np.ndarray: Audio complet
        """
        audio_chunks = []

        autocast = torch.cuda.amp.autocast if self.use_fp16 and self.device.type == 'cuda' else torch.no_grad

        with autocast():
            generator = self.pipeline(
                text,
                voice=self.voice,
                speed=1.0
            )

            for gs, ps, audio in generator:
                if audio is not None and len(audio) > 0:
                    audio_chunks.append(audio)

        # Concaténer tous les chunks
        if audio_chunks:
            return np.concatenate(audio_chunks)
        else:
            return np.array([])

    def synthesize_batch(
        self,
        texts: List[str],
        streaming: bool = True
    ) -> Generator[tuple[str, np.ndarray], None, None]:
        """
        Synthétise plusieurs textes

        Args:
            texts: Liste de textes à synthétiser
            streaming: Si True, yield les résultats au fur et à mesure

        Yields:
            tuple: (texte_original, audio)
        """
        for i, text in enumerate(texts):
            if not text or not text.strip():
                continue

            try:
                audio_chunks = []
                for chunk in self.synthesize(text, streaming=streaming):
                    audio_chunks.append(chunk)

                audio = np.concatenate(audio_chunks) if audio_chunks else np.array([])
                yield (text, audio)

                # Nettoyer la mémoire GPU entre les textes
                if self.device.type == 'cuda' and i % 5 == 0:
                    torch.cuda.empty_cache()

            except Exception as e:
                logger.error(f"Erreur lors de la synthèse du texte {i}: {e}")
                yield (text, np.array([]))

    def get_memory_usage(self) -> dict:
        """
        Retourne l'utilisation actuelle de la mémoire

        Returns:
            dict: Statistiques de mémoire
        """
        if self.device.type != 'cuda':
            return {'device': 'cpu', 'memory_used': 0, 'memory_total': 0}

        return {
            'device': 'cuda',
            'memory_used': torch.cuda.memory_allocated(),
            'memory_reserved': torch.cuda.memory_reserved(),
            'memory_total': torch.cuda.get_device_properties(self.device).total_memory,
        }

    def cleanup(self):
        """Libère les ressources GPU"""
        if self.device.type == 'cuda':
            torch.cuda.empty_cache()

        self._pipeline = None

    def __del__(self):
        """Nettoyage à la destruction"""
        try:
            self.cleanup()
        except Exception:
            pass

    def get_supported_voices(self) -> List[str]:
        """
        Retourne la liste des voix supportées

        Returns:
            List[str]: IDs des voix Kokoro
        """
        # Voix officielles Kokoro v1.0 (mises à jour pour correspondre au repo HuggingFace)
        return [
            'af', 'af_sky', 'af_bella', 'af_nicole', 'af_sarah',
            'am_adam', 'am_michael',
            'bf_emma', 'bf_isabella',
            'bm_george', 'bm_lewis'
        ]

    def estimate_duration(self, text: str) -> float:
        """
        Estime la durée audio en secondes

        Args:
            text: Texte à analyser

        Returns:
            float: Durée estimée en secondes
        """
        # Estimation: ~150 mots/minute
        words = len(text.split())
        duration_minutes = words / 150
        return duration_minutes * 60

    def get_sample_rate(self) -> int:
        """
        Retourne le sample rate de l'audio généré

        Returns:
            int: Sample rate en Hz (24000 pour Kokoro)
        """
        return 24000
