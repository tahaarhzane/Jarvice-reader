"""
CLI Interface for Jarvice Reader
"""
import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from pathlib import Path
import sys
import io

# Fix UTF-8 encoding for Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config import config
from utils.voice_manager import VoiceManager
from utils.logger import setup_logging

# Setup logging
logger = setup_logging(
    level=config.log_level,
    log_dir=config.log_dir,
    save_logs=config.save_logs
)

console = Console()


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """
    Jarvice Reader - Convertisseur de livres en audiobooks

    Transformez vos livres (PDF/TXT) en audiobooks avec Kokoro-82M
    """
    pass


@cli.command()
@click.argument('file', type=click.Path(exists=True))
@click.option('--voice', '-v', default=None, help='Voix à utiliser (défaut: af_heart)')
@click.option('--chapters', '-c', default=None, help='Chapitres à convertir (ex: 1,3,5-7)')
@click.option('--all', '-a', 'convert_all', is_flag=True, help='Convertir tout le livre')
@click.option('--output', '-o', type=click.Path(), help='Dossier de sortie personnalisé')
@click.option('--format', '-f', type=click.Choice(['wav', 'mp3']), help='Format audio de sortie')
@click.option('--quality', '-q', type=click.Choice(['fast', 'balanced', 'high']), 
              help='Qualité de conversion')
@click.option('--speed', '-s', type=float, help='Vitesse de lecture (0.5-2.0)')
def convert(file, voice, chapters, convert_all, output, format, quality, speed):
    """
    Convertir un livre en audiobook
    
    Exemples:
    
    \b
    # Convertir tout le livre
    jarvice convert mon-livre.pdf --all
    
    \b
    # Convertir chapitres spécifiques
    jarvice convert livre.txt -c 1,5-7,10 -v am_michael
    
    \b
    # Mode rapide pour test
    jarvice convert livre.pdf -c 1 --quality fast
    """
    # Override config with CLI options
    if voice:
        config.voice = voice
    if quality:
        config.quality = quality
    if speed:
        config.speed = speed
    if format:
        config.output_format = format
    if output:
        config.output_dir = Path(output)
    
    # Validate
    try:
        config.validate()
    except ValueError as e:
        console.print(f"[red]❌ Erreur de configuration: {e}[/red]")
        return
    
    # Check if chapters or all flag is provided
    if not chapters and not convert_all:
        console.print("[yellow]⚠️  Veuillez spécifier --all ou --chapters[/yellow]")
        console.print("Utilisez 'jarvice analyze' pour voir les chapitres disponibles")
        return
    
    file_path = Path(file)
    
    console.print(f"\n[bold cyan]🎙️  Jarvice Reader - Conversion[/bold cyan]")
    console.print(f"📖 Fichier: {file_path.name}")
    console.print(f"🎭 Voix: {config.voice}")
    console.print(f"⚡ Qualité: {config.quality}")
    console.print(f"💾 Format: {config.output_format.upper()}\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Chargement des modules...", total=None)
        
        try:
            # Import heavy modules only when needed
            from core.pipeline import ConversionPipeline
            
            progress.update(task, description="[cyan]Initialisation du pipeline...")
            pipeline = ConversionPipeline(config, file_path)
            
            progress.update(task, description="[cyan]Conversion en cours...")
            progress.stop()
            
            # Parse chapters selection
            chapter_list = None
            if chapters:
                chapter_list = parse_chapter_selection(chapters)
            
            # Run conversion
            pipeline.run(chapters=chapter_list, convert_all=convert_all)
            
            console.print("\n[bold green]✅ Conversion terminée avec succès![/bold green]")
            console.print(f"📁 Fichiers sauvegardés dans: {config.output_dir}")
            
        except ImportError as e:
            console.print(f"[red]❌ Erreur: Module manquant - {e}[/red]")
            console.print("Installez les dépendances: pip install -r requirements.txt")
        except Exception as e:
            console.print(f"[red]❌ Erreur lors de la conversion: {e}[/red]")
            if config.log_level == 'DEBUG':
                import traceback
                console.print(traceback.format_exc())


@cli.command()
@click.argument('file', type=click.Path(exists=True))
def analyze(file):
    """
    Analyser la structure d'un livre
    
    Affiche les chapitres détectés sans les convertir
    
    Exemple:
    \b
    jarvice analyze mon-livre.pdf
    """
    file_path = Path(file)
    
    console.print(f"\n[bold cyan]🔍 Analyse de: {file_path.name}[/bold cyan]\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]Analyse en cours...", total=None)
        
        try:
            from parsers.base_parser import get_parser
            from processors.chapter_detector import ChapterDetector
            
            # Parse file
            progress.update(task, description="[cyan]Extraction du texte...")
            parser = get_parser(file_path)
            text = parser.extract_text()
            metadata = parser.extract_metadata()
            
            # Detect chapters
            progress.update(task, description="[cyan]Détection des chapitres...")
            detector = ChapterDetector()
            chapters = detector.detect(text)
            
            progress.stop()
            
            # Display metadata
            if metadata.get('title'):
                console.print(f"[bold]Titre:[/bold] {metadata['title']}")
            if metadata.get('author'):
                console.print(f"[bold]Auteur:[/bold] {metadata['author']}")
            
            console.print(f"\n[bold]📊 Statistiques:[/bold]")
            console.print(f"   Nombre de mots: {len(text.split()):,}")
            console.print(f"   Nombre de chapitres: {len(chapters)}")
            
            # Display chapters table
            display_chapters_table(chapters)
            
        except Exception as e:
            console.print(f"[red]❌ Erreur lors de l'analyse: {e}[/red]")


@cli.group()
def voices():
    """Gérer les voix Kokoro"""
    pass


@voices.command('list')
def list_voices():
    """
    Lister toutes les voix disponibles
    
    Exemple:
    \b
    jarvice voices list
    """
    console.print("\n[bold cyan]🎭 Voix Kokoro disponibles[/bold cyan]\n")
    
    try:
        manager = VoiceManager()
        all_voices = manager.list_voices()
        
        table = Table(title="Voix disponibles")
        table.add_column("ID", style="cyan")
        table.add_column("Nom", style="magenta")
        table.add_column("Genre", style="blue")
        table.add_column("Langue", justify="center")
        table.add_column("Style", style="green")
        
        for voice in all_voices:
            table.add_row(
                voice['id'],
                voice['name'],
                voice['gender'].capitalize(),
                voice['language'].upper(),
                voice['style']
            )
        
        console.print(table)
        console.print(f"\n💡 [dim]Utilisez --voice <ID> pour sélectionner une voix[/dim]")
        
    except Exception as e:
        console.print(f"[red]❌ Erreur: {e}[/red]")


@voices.command('info')
@click.argument('voice_id')
def voice_info(voice_id):
    """
    Afficher les détails d'une voix
    
    Exemple:
    \b
    jarvice voices info af_heart
    """
    try:
        manager = VoiceManager()
        info = manager.get_voice_info(voice_id)
        
        console.print(f"\n[bold cyan]🎭 Informations sur la voix: {voice_id}[/bold cyan]\n")
        console.print(f"[bold]Nom:[/bold] {info['name']}")
        console.print(f"[bold]Genre:[/bold] {info['gender'].capitalize()}")
        console.print(f"[bold]Langue:[/bold] {info['language'].upper()}")
        console.print(f"[bold]Style:[/bold] {info['style']}")
        console.print(f"[bold]Sample Rate:[/bold] {info['sample_rate']} Hz")
        
    except KeyError:
        console.print(f"[red]❌ Voix '{voice_id}' introuvable[/red]")
        console.print("Utilisez 'jarvice voices list' pour voir les voix disponibles")
    except Exception as e:
        console.print(f"[red]❌ Erreur: {e}[/red]")


def parse_chapter_selection(selection: str) -> list:
    """
    Parse chapter selection string
    
    Examples:
        "1,3,5" -> [1, 3, 5]
        "1-5" -> [1, 2, 3, 4, 5]
        "1,3-5,8" -> [1, 3, 4, 5, 8]
    """
    chapters = []
    parts = selection.split(',')
    
    for part in parts:
        part = part.strip()
        if '-' in part:
            start, end = map(int, part.split('-'))
            chapters.extend(range(start, end + 1))
        else:
            chapters.append(int(part))
    
    return sorted(set(chapters))


def display_chapters_table(chapters):
    """Display chapters in a rich table"""
    table = Table(title="\n📚 Chapitres détectés")
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Titre", style="magenta")
    table.add_column("Mots", justify="right", style="yellow")
    table.add_column("~Durée", justify="right", style="green")
    
    for ch in chapters:
        duration_minutes = ch.word_count / 150  # ~150 words/minute
        duration_str = f"{int(duration_minutes)}m" if duration_minutes < 60 else f"{duration_minutes/60:.1f}h"
        
        table.add_row(
            str(ch.number),
            ch.title[:50] + "..." if len(ch.title) > 50 else ch.title,
            f"{ch.word_count:,}",
            duration_str
        )
    
    console.print(table)
    
    total_words = sum(ch.word_count for ch in chapters)
    total_duration = total_words / 150 / 60  # hours
    console.print(f"\n[bold]Total:[/bold] {total_words:,} mots (~{total_duration:.1f}h)")


# Interactive mode command
@cli.command()
@click.option('--input-dir', '-i', type=click.Path(), default='input',
              help='Dossier contenant les PDFs (defaut: ./input)')
def interactive(input_dir):
    """
    Mode interactif avec interface graphique TUI

    Permet de:
    - Lister les PDFs disponibles
    - Voir les chapitres détectés
    - Choisir une voix
    - Convertir des chapitres spécifiques ou tout le livre

    Exemple:
    \b
    jarvice interactive
    """
    from interactive import JarviceTUI

    input_path = Path(input_dir)

    if not input_path.exists():
        input_path.mkdir(parents=True, exist_ok=True)
        console.print(f"[yellow]Dossier créé: {input_path}[/yellow]")
        console.print(f"Placez vos PDF/TXT dans ce dossier, puis relancez.")

    tui = JarviceTUI(input_dir=input_path)
    tui.run()


if __name__ == '__main__':
    cli()

