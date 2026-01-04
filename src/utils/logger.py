"""
Logger - Configuration de logging structuré
"""
import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime


class JarviceLogger:
    """
    Logger configuré pour Jarvice Reader

    Fournit un logging structuré avec:
    - Niveaux de log configurables
    - Sortie fichier et console
    - Rotation des logs
    - Messages colorés en console
    """

    def __init__(
        self,
        name: str = 'jarvice',
        level: str = 'INFO',
        log_dir: Optional[Path] = None,
        save_logs: bool = True
    ):
        """
        Initialise le logger

        Args:
            name: Nom du logger
            level: Niveau de log (DEBUG, INFO, WARNING, ERROR)
            log_dir: Dossier pour les logs
            save_logs: Si True, sauvegarde les logs dans un fichier
        """
        self.name = name
        self.level = getattr(logging, level.upper(), logging.INFO)
        self.log_dir = log_dir
        self.save_logs = save_logs

        # Créer le logger
        self.logger = logging.getLogger(name)
        self.logger.setLevel(self.level)

        # Éviter les doublons
        if self.logger.handlers:
            self.logger.handlers.clear()

        # Handler console avec couleurs
        self._setup_console_handler()

        # Handler fichier
        if self.save_logs and self.log_dir:
            self._setup_file_handler()

    def _setup_console_handler(self):
        """Configure le handler console"""
        # Formatter simple pour console
        formatter = ColoredFormatter(
            '%(log_color)s%(levelname)-8s%(reset)s %(message)s',
            datefmt=None,
            reset=True,
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg-white',
            }
        )

        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        handler.setLevel(self.level)

        self.logger.addHandler(handler)

    def _setup_file_handler(self):
        """Configure le handler fichier"""
        # Créer le dossier si nécessaire
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # Nom du fichier avec date
        date_str = datetime.now().strftime('%Y%m%d')
        log_file = self.log_dir / f'{self.name}_{date_str}.log'

        # Formatter détaillé pour fichier
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        handler = logging.FileHandler(log_file, encoding='utf-8')
        handler.setFormatter(formatter)
        handler.setLevel(logging.DEBUG)  # Tout logger dans le fichier

        self.logger.addHandler(handler)

    def get_logger(self) -> logging.Logger:
        """Retourne le logger configuré"""
        return self.logger


class ColoredFormatter(logging.Formatter):
    """
    Formatter avec couleurs pour la console
    """

    # Codes ANSI
    COLORS = {
        'reset': '\033[0m',
        'bold': '\033[1m',
        'cyan': '\033[36m',
        'green': '\033[32m',
        'yellow': '\033[33m',
        'red': '\033[31m',
        'white': '\033[37m',
    }

    def __init__(self, fmt: str, datefmt: Optional[str] = None, **kwargs):
        """
        Initialise le formatter coloré

        Args:
            fmt: Format du message
            datefmt: Format de la date
            **kwargs: Arguments supplémentaires
        """
        self.log_colors = kwargs.pop('log_colors', {})
        self.reset = kwargs.pop('reset', True)
        logging.Formatter.__init__(self, fmt, datefmt)

    def format(self, record):
        """Formate un enregistrement avec couleurs"""
        # Ajouter les codes de couleur
        levelname = record.levelname
        if levelname in self.log_colors:
            levelname_color = self.COLORS.get(self.log_colors[levelname], '') + levelname
            if self.reset:
                levelname_color += self.COLORS['reset']
            record.levelname = levelname_color

        # Formater
        return logging.Formatter.format(self, record)


# Instance globale
_global_logger = None


def setup_logging(
    level: str = 'INFO',
    log_dir: Optional[Path] = None,
    save_logs: bool = True
) -> logging.Logger:
    """
    Configure et retourne le logger global

    Args:
        level: Niveau de log
        log_dir: Dossier pour les logs
        save_logs: Sauvegarder les logs dans un fichier

    Returns:
        logging.Logger: Logger configuré
    """
    global _global_logger

    if _global_logger is None:
        jarvice_logger = JarviceLogger(
            level=level,
            log_dir=log_dir,
            save_logs=save_logs
        )
        _global_logger = jarvice_logger.get_logger()

    return _global_logger


def get_logger(name: str = 'jarvice') -> logging.Logger:
    """
    Retourne un logger

    Args:
        name: Nom du logger

    Returns:
        logging.Logger: Logger
    """
    return logging.getLogger(name)
