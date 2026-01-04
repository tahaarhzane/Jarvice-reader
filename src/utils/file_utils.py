"""
File Utils - Utilitaires pour la manipulation de fichiers
"""
import hashlib
import mimetypes
from pathlib import Path
from typing import Optional, List, Tuple
import shutil


class FileUtils:
    """
    Utilitaires pour les opérations sur les fichiers
    """

    # Extensions supportées
    TEXT_EXTENSIONS = {'.txt', '.text', '.md'}
    PDF_EXTENSIONS = {'.pdf'}
    SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | PDF_EXTENSIONS

    @staticmethod
    def get_file_hash(filepath: Path, algorithm: str = 'md5') -> str:
        """
        Calcule le hash d'un fichier

        Args:
            filepath: Chemin du fichier
            algorithm: Algorithme de hash (md5, sha1, sha256)

        Returns:
            str: Hash du fichier
        """
        filepath = Path(filepath)

        hash_func = hashlib.new(algorithm)

        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hash_func.update(chunk)

        return hash_func.hexdigest()

    @staticmethod
    def get_mime_type(filepath: Path) -> Optional[str]:
        """
        Détecte le type MIME d'un fichier

        Args:
            filepath: Chemin du fichier

        Returns:
            Optional[str]: Type MIME ou None
        """
        filepath = Path(filepath)

        mime_type, _ = mimetypes.guess_type(filepath)

        return mime_type

    @staticmethod
    def is_text_file(filepath: Path) -> bool:
        """
        Vérifie si un fichier est un fichier texte

        Args:
            filepath: Chemin du fichier

        Returns:
            bool: True si c'est un fichier texte
        """
        filepath = Path(filepath)
        return filepath.suffix.lower() in FileUtils.TEXT_EXTENSIONS

    @staticmethod
    def is_pdf_file(filepath: Path) -> bool:
        """
        Vérifie si un fichier est un PDF

        Args:
            filepath: Chemin du fichier

        Returns:
            bool: True si c'est un PDF
        """
        filepath = Path(filepath)
        return filepath.suffix.lower() in FileUtils.PDF_EXTENSIONS

    @staticmethod
    def is_supported_file(filepath: Path) -> bool:
        """
        Vérifie si un fichier est supporté

        Args:
            filepath: Chemin du fichier

        Returns:
            bool: True si le fichier est supporté
        """
        filepath = Path(filepath)
        return filepath.suffix.lower() in FileUtils.SUPPORTED_EXTENSIONS

    @staticmethod
    def get_file_size_formatted(filepath: Path) -> str:
        """
        Retourne la taille d'un fichier formatée

        Args:
            filepath: Chemin du fichier

        Returns:
            str: Taille formatée (ex: "1.5 MB")
        """
        filepath = Path(filepath)

        if not filepath.exists():
            return "N/A"

        size_bytes = filepath.stat().st_size

        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0

        return f"{size_bytes:.1f} TB"

    @staticmethod
    def ensure_directory(dirpath: Path) -> Path:
        """
        Crée un dossier s'il n'existe pas

        Args:
            dirpath: Chemin du dossier

        Returns:
            Path: Chemin du dossier
        """
        dirpath = Path(dirpath)
        dirpath.mkdir(parents=True, exist_ok=True)
        return dirpath

    @staticmethod
    def safe_filename(filename: str) -> str:
        """
        Nettoie un nom de fichier pour le rendre safe

        Args:
            filename: Nom de fichier

        Returns:
            str: Nom de fichier safe
        """
        # Caractères invalides
        invalid_chars = '<>:"/\\|?*'

        for char in invalid_chars:
            filename = filename.replace(char, '_')

        # Limiter la longueur
        if len(filename) > 255:
            name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
            filename = name[:250] + ('.' + ext if ext else '')

        return filename.strip()

    @staticmethod
    def find_files_by_extension(
        directory: Path,
        extensions: set,
        recursive: bool = True
    ) -> List[Path]:
        """
        Trouve tous les fichiers avec une extension donnée

        Args:
            directory: Dossier de recherche
            extensions: Extensions à chercher
            recursive: Recherche récursive

        Returns:
            List[Path]: Liste des fichiers trouvés
        """
        directory = Path(directory)

        if not directory.exists():
            return []

        files = []

        if recursive:
            pattern = '**/*'
        else:
            pattern = '*'

        for item in directory.glob(pattern):
            if item.is_file() and item.suffix.lower() in extensions:
                files.append(item)

        return sorted(files)

    @staticmethod
    def copy_file(
        source: Path,
        destination: Path,
        overwrite: bool = False
    ) -> Path:
        """
        Copie un fichier

        Args:
            source: Fichier source
            destination: Destination
            overwrite: Écraser si existe

        Returns:
            Path: Chemin du fichier copié
        """
        source = Path(source)
        destination = Path(destination)

        if not source.exists():
            raise FileNotFoundError(f"Source not found: {source}")

        if destination.exists() and not overwrite:
            raise FileExistsError(f"Destination exists: {destination}")

        # Créer le dossier parent si nécessaire
        destination.parent.mkdir(parents=True, exist_ok=True)

        shutil.copy2(source, destination)

        return destination

    @staticmethod
    def move_file(
        source: Path,
        destination: Path,
        overwrite: bool = False
    ) -> Path:
        """
        Déplace un fichier

        Args:
            source: Fichier source
            destination: Destination
            overwrite: Écraser si existe

        Returns:
            Path: Chemin du fichier déplacé
        """
        source = Path(source)
        destination = Path(destination)

        if not source.exists():
            raise FileNotFoundError(f"Source not found: {source}")

        if destination.exists() and not overwrite:
            raise FileExistsError(f"Destination exists: {destination}")

        # Créer le dossier parent si nécessaire
        destination.parent.mkdir(parents=True, exist_ok=True)

        shutil.move(str(source), str(destination))

        return destination

    @staticmethod
    def delete_file(filepath: Path) -> bool:
        """
        Supprime un fichier

        Args:
            filepath: Chemin du fichier

        Returns:
            bool: True si supprimé
        """
        filepath = Path(filepath)

        if not filepath.exists():
            return False

        try:
            filepath.unlink()
            return True
        except Exception:
            return False

    @staticmethod
    def get_unique_filename(filepath: Path) -> Path:
        """
        Génère un nom de fichier unique si existe déjà

        Args:
            filepath: Chemin du fichier désiré

        Returns:
            Path: Chemin unique
        """
        filepath = Path(filepath)

        if not filepath.exists():
            return filepath

        # Ajouter un suffixe numérique
        stem = filepath.stem
        suffix = filepath.suffix
        parent = filepath.parent

        counter = 1
        while True:
            new_name = f"{stem}_{counter}{suffix}"
            new_path = parent / new_name

            if not new_path.exists():
                return new_path

            counter += 1

    @staticmethod
    def sanitize_path(path: str) -> Path:
        """
        Nettoie un chemin de fichier

        Args:
            path: Chemin à nettoyer

        Returns:
            Path: Chemin nettoyé
        """
        # Remplacer les séparateurs Windows/Unix
        path = path.replace('\\', '/')

        return Path(path).resolve()
