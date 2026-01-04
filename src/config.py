"""
Configuration module for Jarvice Reader
"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
import torch

# Load environment variables
load_dotenv()


@dataclass
class Config:
    """Global configuration for Jarvice Reader"""
    
    # TTS Settings
    voice: str = field(default_factory=lambda: os.getenv('VOICE', 'af_heart'))
    quality: Literal['fast', 'balanced', 'high'] = field(
        default_factory=lambda: os.getenv('QUALITY', 'balanced')
    )
    speed: float = field(default_factory=lambda: float(os.getenv('SPEED', '1.0')))
    
    # GPU Settings
    device: str = field(
        default_factory=lambda: os.getenv('CUDA_DEVICE', 'cuda' if torch.cuda.is_available() else 'cpu')
    )
    mixed_precision: bool = field(
        default_factory=lambda: os.getenv('MIXED_PRECISION', 'true').lower() == 'true'
    )
    max_batch_size: int = field(
        default_factory=lambda: int(os.getenv('MAX_BATCH_SIZE', '4'))
    )
    gpu_memory_fraction: float = field(
        default_factory=lambda: float(os.getenv('GPU_MEMORY_FRACTION', '0.9'))
    )
    
    # Segmentation Settings
    max_segment_length: int = field(
        default_factory=lambda: int(os.getenv('MAX_SEGMENT_LENGTH', '3000'))
    )
    min_segment_length: int = field(
        default_factory=lambda: int(os.getenv('MIN_SEGMENT_LENGTH', '500'))
    )
    respect_paragraphs: bool = field(
        default_factory=lambda: os.getenv('RESPECT_PARAGRAPHS', 'true').lower() == 'true'
    )
    
    # Audio Settings
    sample_rate: int = field(
        default_factory=lambda: int(os.getenv('SAMPLE_RATE', '24000'))
    )
    output_format: Literal['wav', 'mp3'] = field(
        default_factory=lambda: os.getenv('OUTPUT_FORMAT', 'wav')
    )
    bitrate: str = field(default_factory=lambda: os.getenv('BITRATE', '192k'))
    
    # Paths
    output_dir: Path = field(
        default_factory=lambda: Path(os.getenv('OUTPUT_DIR', './output'))
    )
    voices_dir: Path = field(
        default_factory=lambda: Path(os.getenv('VOICES_DIR', './voices'))
    )
    cache_dir: Path = field(
        default_factory=lambda: Path(os.getenv('CACHE_DIR', './.cache'))
    )
    
    # Logging
    log_level: str = field(default_factory=lambda: os.getenv('LOG_LEVEL', 'INFO'))
    save_logs: bool = field(
        default_factory=lambda: os.getenv('SAVE_LOGS', 'true').lower() == 'true'
    )
    log_dir: Path = field(
        default_factory=lambda: Path(os.getenv('LOG_DIR', './logs'))
    )
    
    def __post_init__(self):
        """Create directories if they don't exist"""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        if self.save_logs:
            self.log_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    def quality_config(self) -> dict:
        """Get quality-specific configuration"""
        configs = {
            'fast': {
                'streaming': True,
                'precision': 'fp16',
                'chunk_size': 1000,
            },
            'balanced': {
                'streaming': True,
                'precision': 'fp16',
                'chunk_size': 2000,
            },
            'high': {
                'streaming': False,
                'precision': 'fp32',
                'chunk_size': 3000,
                'post_processing': True,
            }
        }
        return configs.get(self.quality, configs['balanced'])
    
    def validate(self) -> bool:
        """Validate configuration"""
        # Check CUDA availability
        if self.device.startswith('cuda') and not torch.cuda.is_available():
            raise ValueError("CUDA device requested but not available")

        # Ensure speed is float
        try:
            speed_val = float(self.speed)
        except (ValueError, TypeError):
            speed_val = 1.0

        # Validate speed
        if not 0.5 <= speed_val <= 2.0:
            raise ValueError("Speed must be between 0.5 and 2.0")

        # Validate segment lengths
        if isinstance(self.min_segment_length, int) and isinstance(self.max_segment_length, int):
            if self.min_segment_length >= self.max_segment_length:
                raise ValueError("min_segment_length must be < max_segment_length")

        return True


# Global config instance
config = Config()
