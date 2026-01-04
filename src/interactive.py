"""
Interactive Mode - Interface TUS beautiful pour Jarvice Reader
"""
import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich import box
from pathlib import Path
import sys
from typing import List, Optional, Dict
import time

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config import config
from parsers.base_parser import get_parser
from processors.chapter_detector import ChapterDetector
from utils.voice_manager import VoiceManager

console = Console()


class JarviceTUI:
    """
    Interface Textuelle Interactive pour Jarvice Reader

    Fonctionnalités:
    - Détection automatique des PDFs dans un dossier
    - Sélection interactive des fichiers
    - Affichage des chapitres détectés
    - Choix des voix
    - Conversion de chapitres spécifiques ou livre complet
    """

    def __init__(self, input_dir: Optional[Path] = None):
        """
        Initialise l'interface TUI

        Args:
            input_dir: Dossier contenant les PDFs (défaut: ./input)
        """
        self.input_dir = Path(input_dir) if input_dir else Path("./input")
        self.input_dir.mkdir(parents=True, exist_ok=True)

        self.voice_manager = VoiceManager()
        self.current_file = None
        self.current_chapters = []

    def show_welcome(self):
        """Affiche l'écran de bienvenue"""
        welcome_text = """
[bold cyan]🎙️  Jarvice Reader - Mode Interactif[/bold cyan]

[dim]Convertissez vos livres en audiobooks avec Kokoro-82M[/dim]

[green]✓[/green] Support PDF et TXT
[green]✓[/green] Détection automatique des chapitres
[green]✓[/green] 11 voix différentes disponibles
[green]✓[/green] Accélération GPU (RTX 4070 Super)
        """

        console.print(Panel(welcome_text, border_style="cyan", box=box.DOUBLE))

    def show_main_menu(self) -> str:
        """Affiche le menu principal"""
        choice = questionary.select(
            "Que souhaitez-vous faire?",
            choices=[
                {"name": "📚 Lister les PDFs disponibles", "value": "list"},
                {"name": "🎭 Choisir une voix", "value": "voice"},
                {"name": "⚙️  Configuration", "value": "config"},
                {"name": "🔄 Convertir un livre", "value": "convert"},
                {"name": "❌ Quitter", "value": "quit"},
            ],
            qmark="🔹",
            pointer="➤"
        ).ask()

        return choice

    def list_pdfs(self) -> List[Path]:
        """
        Liste les PDFs disponibles dans le dossier input

        Returns:
            List[Path]: Liste des fichiers PDF
        """
        pdf_files = set()

        for ext in ['*.pdf', '*.txt']:
            pdf_files.update(self.input_dir.glob(ext))

        return sorted(pdf_files, key=lambda x: x.name.lower())

    def show_file_selection(self) -> Optional[Path]:
        """
        Affiche la sélection de fichiers

        Returns:
            Optional[Path]: Fichier sélectionné ou None
        """
        pdf_files = self.list_pdfs()

        if not pdf_files:
            console.print(Panel(
                "[yellow]Aucun fichier trouvé![/yellow]\n"
                f"Placez vos PDF/TXT dans: {self.input_dir}",
                title="📁 Dossier vide",
                border_style="yellow"
            ))
            questionary.press_any_key_to_continue().ask()
            return None

        choices = [
            {
                "name": f"📖 {f.name} ({self._format_size(f)})",
                "value": str(f)
            }
            for f in pdf_files
        ]

        choices.append({"name": "⬅️  Retour", "value": "back"})

        selected = questionary.select(
            "Sélectionnez un fichier:",
            choices=choices,
            qmark="📁",
            pointer="➤"
        ).ask()

        if selected == "back":
            return None

        return Path(selected)

    def show_chapters(self, file_path: Path) -> bool:
        """
        Affiche les chapitres d'un fichier

        Args:
            file_path: Chemin du fichier

        Returns:
            bool: True pour continuer, False pour revenir
        """
        with console.status("[bold cyan]🔍 Analyse du fichier...", spinner="dots"):
            parser = get_parser(file_path)
            text = parser.extract_text()
            metadata = parser.extract_metadata()

            detector = ChapterDetector()
            toc_chapters = parser.get_toc()
            self.current_chapters = detector.detect(text, toc_chapters)

        # Afficher les métadonnées
        total_words = metadata.get('total_words', len(text.split()))
        info_panel = Panel(
            f"[bold]Titre:[/bold] {metadata.get('title', file_path.stem)}\n"
            f"[bold]Auteur:[/bold] {metadata.get('author', 'Inconnu')}\n"
            f"[bold]Mots:[/bold] {total_words:,}\n"
            f"[bold]Chapitres:[/bold] {len(self.current_chapters)}",
            title=f"📖 {file_path.name}",
            border_style="blue"
        )
        console.print(info_panel)

        # Afficher les chapitres
        table = Table(title="Chapitres détectés", box=box.ROUNDED)
        table.add_column("#", style="cyan", width=3)
        table.add_column("Titre", style="magenta")
        table.add_column("Mots", justify="right", style="yellow")
        table.add_column("Durée", justify="right", style="green")

        for ch in self.current_chapters[:20]:  # Limiter à 20 pour l'affichage
            duration = ch.word_count / 150  # ~150 mots/min
            duration_str = f"{int(duration)}m" if duration < 60 else f"{duration/60:.1f}h"

            table.add_row(
                str(ch.number),
                ch.title[:60] + "..." if len(ch.title) > 60 else ch.title,
                f"{ch.word_count:,}",
                duration_str
            )

        if len(self.current_chapters) > 20:
            table.add_row("...", f"(et {len(self.current_chapters) - 20} autres)", "", "")

        console.print(table)

        return True

    def select_voice(self) -> str:
        """
        Affiche la sélection de voix

        Returns:
            str: ID de la voix sélectionnée
        """
        voices = self.voice_manager.list_voices()

        choices = [
            {
                "name": f"{'♀' if v['gender'] == 'female' else '♂'} {v['id']:12} - {v['name']} ({v['style']})",
                "value": v['id']
            }
            for v in voices
        ]

        choices.append({"name": "⬅️  Retour", "value": "back"})

        selected = questionary.select(
            "Sélectionnez une voix:",
            choices=choices,
            qmark="🎭",
            pointer="➤"
        ).ask()

        if selected == "back":
            return config.voice

        # Afficher un aperçu
        voice_info = self.voice_manager.get_voice_info(selected)
        console.print(Panel(
            f"[bold]Voix:[/bold] {voice_info['name']}\n"
            f"[bold]Genre:[/bold] {voice_info['gender'].capitalize()}\n"
            f"[bold]Style:[/bold] {voice_info['style']}\n"
            f"[bold]Langue:[/bold] {voice_info['language'].upper()}",
            title="🎭 Voix sélectionnée",
            border_style="magenta"
        ))

        return selected

    def select_chapters_to_convert(self) -> Optional[str]:
        """
        Sélectionne les chapitres à convertir

        Returns:
            Optional[str]: 'all', 'select', ou None
        """
        if not self.current_chapters:
            console.print("[yellow]Aucun chapitre détecté![/yellow]")
            return None

        choice = questionary.select(
            "Que voulez-vous convertir?",
            choices=[
                {"name": "📚 Tout le livre", "value": "all"},
                {"name": "📖 Chapitres spécifiques", "value": "select"},
                {"name": "⬅️  Retour", "value": "back"},
            ],
            qmark="📋",
            pointer="➤"
        ).ask()

        if choice == "back":
            return None

        return choice

    def select_output_format(self) -> str:
        """
        Sélectionne le format de sortie audio

        Returns:
            str: 'separate' ou 'single'
        """
        choice = questionary.select(
            "Format de sortie audio:",
            choices=[
                {
                    "name": "📦 Fichier unique - Un seul fichier pour tout le livre",
                    "value": "single"
                },
                {
                    "name": "📂 Fichiers séparés - Un fichier par chapitre",
                    "value": "separate"
                },
            ],
            qmark="💾",
            pointer="➤"
        ).ask()

        return choice

    def select_specific_chapters(self) -> Optional[List[int]]:
        """
        Sélectionne des chapitres spécifiques

        Returns:
            Optional[List[int]]: Liste des numéros de chapitres
        """
        max_chapter = len(self.current_chapters)

        input_str = questionary.text(
            f"Entrez les numéros (ex: 1,3,5-7) [1-{max_chapter}]:",
            qmark="📝"
        ).ask()

        if not input_str:
            return None

        # Parser la sélection
        chapters = []
        for part in input_str.split(','):
            part = part.strip()
            if '-' in part:
                try:
                    start, end = map(int, part.split('-'))
                    chapters.extend(range(start, end + 1))
                except ValueError:
                    continue
            else:
                try:
                    chapters.append(int(part))
                except ValueError:
                    continue

        # Filtrer et valider
        chapters = [c for c in chapters if 1 <= c <= max_chapter]
        return sorted(set(chapters)) if chapters else None

    def select_quality(self) -> str:
        """
        Sélectionne la qualité de conversion

        Returns:
            str: Qualité ('fast', 'balanced', 'high')
        """
        choice = questionary.select(
            "Qualité de conversion:",
            choices=[
                {
                    "name": "⚡ Rapide - Pour tester (streaming, FP16)",
                    "value": "fast"
                },
                {
                    "name": "⚖️  Équilibré - Recommandé (streaming, FP16)",
                    "value": "balanced"
                },
                {
                    "name": "🎙️  Haute qualité - Meilleur son (pas de streaming, FP32)",
                    "value": "high"
                },
            ],
            qmark="⚙️",
            pointer="➤"
        ).ask()

        return choice

    def select_speed(self) -> float:
        """
        Sélectionne la vitesse de lecture

        Returns:
            float: Vitesse (0.5-2.0)
        """
        choice = questionary.select(
            "Vitesse de lecture:",
            choices=[
                {
                    "name": "🐢 0.75x - Lent (étude, digestion)",
                    "value": 0.75
                },
                {
                    "name": "🚶 1.0x - Normal (recommandé)",
                    "value": 1.0
                },
                {
                    "name": "🚶 1.25x - Rapide",
                    "value": 1.25
                },
                {
                    "name": "🏃 1.5x - Très rapide",
                    "value": 1.5
                },
                {
                    "name": "🚀 1.75x - Ultra rapide",
                    "value": 1.75
                },
            ],
            qmark="⏱️",
            pointer="➤"
        ).ask()

        return choice

    def convert_book(
        self,
        file_path: Path,
        chapters: Optional[List[int]] = None,
        convert_all: bool = False
    ):
        """
        Lance la conversion

        Args:
            file_path: Fichier à convertir
            chapters: Chapitres spécifiques
            convert_all: Convertir tout
        """
        # Sélectionner la voix
        console.print("\n")
        voice = self.select_voice()
        config.voice = voice

        # Sélectionner la qualité
        console.print("\n")
        quality = self.select_quality()
        config.quality = quality

        # Sélectionner la vitesse
        console.print("\n")
        speed = self.select_speed()
        config.speed = speed

        # Sélectionner le format de sortie SEULEMENT si plusieurs chapitres
        output_format = None
        chapter_count = len(chapters) if chapters else (len(self.current_chapters) if convert_all else 1)

        if chapter_count > 1:
            console.print("\n")
            output_format = self.select_output_format()

        # Résumer
        console.print("\n")
        format_display = 'Fichier unique' if output_format == 'single' else ('Fichiers séparés' if chapter_count > 1 else 'Un seul fichier')
        console.print(Panel(
            f"[bold]Fichier:[/bold] {file_path.name}\n"
            f"[bold]Voix:[/bold] {voice}\n"
            f"[bold]Qualité:[/bold] {quality}\n"
            f"[bold]Vitesse:[/bold] {speed}x\n"
            f"[bold]Format:[/bold] {format_display}\n"
            f"[bold]Chapitres:[/bold] {'Tous' if convert_all else ', '.join(map(str, chapters))}",
            title="📋 Résumé de la conversion",
            border_style="green"
        ))

        confirm = questionary.confirm(
            "Lancer la conversion?",
            default=True,
            qmark="❓"
        ).ask()

        if not confirm:
            console.print("[yellow]Conversion annulée[/yellow]")
            return

        # Lancer la conversion
        from core.pipeline import ConversionPipeline

        with console.status("[bold cyan]🎙️ Conversion en cours...", spinner="dots"):
            pipeline = ConversionPipeline(config, file_path)
            single_file_mode = output_format == 'single' if output_format else False
            pipeline.run(chapters=chapters, convert_all=convert_all, single_file=single_file_mode)

        console.print("\n[bold green]✅ Conversion terminée![/bold green]")
        console.print(f"📁 Fichiers sauvegardés dans: {config.output_dir}")

        questionary.press_any_key_to_continue().ask()

    def _format_size(self, path: Path) -> str:
        """Formate la taille d'un fichier"""
        size = path.stat().st_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def run(self):
        """Boucle principale de l'interface TUI"""
        self.show_welcome()

        while True:
            console.print("\n")
            choice = self.show_main_menu()

            if choice == "quit":
                console.print("[cyan]Au revoir! 👋[/cyan]")
                break

            elif choice == "list":
                console.print("\n")
                pdf_files = self.list_pdfs()

                if pdf_files:
                    table = Table(title="📚 Fichiers disponibles", box=box.ROUNDED)
                    table.add_column("Fichier", style="cyan")
                    table.add_column("Taille", justify="right", style="yellow")

                    for f in pdf_files:
                        table.add_row(f.name, self._format_size(f))

                    console.print(table)

                    questionary.press_any_key_to_continue().ask()
                else:
                    console.print("[yellow]Aucun fichier trouvé[/yellow]")
                    console.print(f"Placez vos PDF/TXT dans: {self.input_dir}")
                    questionary.press_any_key_to_continue().ask()

            elif choice == "voice":
                console.print("\n")
                voice = self.select_voice()
                if voice != config.voice:
                    config.voice = voice
                    console.print(f"[green]Voix changée: {voice}[/green]")
                questionary.press_any_key_to_continue().ask()

            elif choice == "config":
                console.print("\n[bold]Configuration actuelle:[/bold]")
                console.print(f"  Voix: {config.voice}")
                console.print(f"  Qualité: {config.quality}")
                console.print(f"  Device: {config.device}")
                console.print(f"  Output: {config.output_dir}")
                console.print(f"  Input: {self.input_dir}")
                questionary.press_any_key_to_continue().ask()

            elif choice == "convert":
                console.print("\n")
                file_path = self.show_file_selection()

                if file_path:
                    console.print("\n")
                    self.show_chapters(file_path)
                    console.print("\n")

                    chapter_choice = self.select_chapters_to_convert()

                    if chapter_choice == "all":
                        self.convert_book(file_path, convert_all=True)
                    elif chapter_choice == "select":
                        chapters = self.select_specific_chapters()
                        if chapters:
                            self.convert_book(file_path, chapters=chapters)


def main():
    """Point d'entrée pour le mode interactif"""
    import argparse

    parser = argparse.ArgumentParser(description="Jarvice Reader - Mode Interactif")
    parser.add_argument(
        '--input-dir', '-i',
        type=Path,
        default=None,
        help='Dossier contenant les PDFs (défaut: ./input)'
    )

    args = parser.parse_args()

    tui = JarviceTUI(input_dir=args.input_dir)
    tui.run()


if __name__ == '__main__':
    main()
