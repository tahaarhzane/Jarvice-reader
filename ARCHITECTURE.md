# Jarvice Reader - Architecture Technique Complète

## 🎯 Vue d'ensemble du projet

**Jarvice Reader** est un système de conversion de livres (texte/PDF) en livres audio utilisant le modèle TTS Kokoro-82M optimisé pour RTX 4070 Super.

### Objectifs principaux
- ✅ Conversion ultra-rapide avec qualité maximale
- ✅ Support multi-formats (TXT, PDF)
- ✅ Détection intelligente des chapitres
- ✅ Sélection granulaire de chapitres à convertir
- ✅ Gestion intelligente de la segmentation (respect des paragraphes)
- ✅ Interface CLI intuitive
- ✅ Architecture modulaire et extensible

---

## 🏗️ Architecture Système

### Stack technologique

```yaml
Langage: Python 3.11+
Modèle TTS: Kokoro-82M (hexgrad/Kokoro-82M)
Accélération: CUDA (RTX 4070 Super)
Format audio: WAV 24kHz (sortie), MP3 (optionnel)
```

### Dépendances principales

```python
# TTS Engine
kokoro>=0.9.2          # Moteur TTS principal
torch>=2.0.0           # PyTorch avec support CUDA
soundfile>=0.12.1      # I/O audio
espeak-ng              # Phonétisation (système)

# Traitement PDF
PyMuPDF>=1.23.0        # Extraction PDF (pymupdf/fitz) - le plus rapide
pdfplumber>=0.10.0     # Fallback pour PDFs complexes

# Traitement texte
chardet>=5.2.0         # Détection d'encodage
regex>=2023.0.0        # Expressions régulières avancées
langdetect>=1.0.9      # Détection de langue

# CLI & Utils
click>=8.1.0           # Framework CLI moderne
rich>=13.0.0           # Interface CLI colorée/interactive
tqdm>=4.66.0           # Barres de progression
python-dotenv>=1.0.0   # Configuration environnement

# Performance
multiprocessing        # Parallélisation (standard lib)
concurrent.futures     # Gestion async (standard lib)
```

---

## 📁 Structure du projet

```
Jarvice-reader/
├── README.md                      # Documentation utilisateur
├── ARCHITECTURE.md                # Ce document
├── requirements.txt               # Dépendances Python
├── .env.example                   # Template configuration
├── .gitignore                     
│
├── src/
│   ├── __init__.py
│   │
│   ├── cli.py                     # Point d'entrée CLI
│   ├── config.py                  # Configuration globale
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── tts_engine.py          # Wrapper Kokoro optimisé
│   │   ├── audio_manager.py       # Gestion/assemblage audio
│   │   └── pipeline.py            # Orchestration conversion
│   │
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base_parser.py         # Interface abstraite
│   │   ├── text_parser.py         # Parser fichiers texte
│   │   └── pdf_parser.py          # Parser PDF avancé
│   │
│   ├── processors/
│   │   ├── __init__.py
│   │   ├── chapter_detector.py    # Détection intelligente chapitres
│   │   ├── segmenter.py           # Segmentation optimisée
│   │   └── text_cleaner.py        # Nettoyage/normalisation
│   │
│   └── utils/
│       ├── __init__.py
│       ├── logger.py              # Logging structuré
│       ├── file_utils.py          # Utilitaires fichiers
│       └── voice_manager.py       # Gestion bibliothèque voix
│
├── voices/                        # Bibliothèque voix Kokoro
│   ├── voices.json                # Métadonnées voix
│   └── [fichiers .pt préchargés]
│
├── output/                        # Répertoire de sortie
│   └── [livres générés]/
│
└── tests/                         # Tests unitaires
    ├── __init__.py
    ├── test_parsers.py
    ├── test_chapter_detector.py
    └── test_tts_engine.py
```

---

## 🧠 Architecture des composants

### 1. **CLI (cli.py)**

Interface utilisateur avec commandes intuitives :

```bash
# Commandes principales
jarvice convert <fichier> [options]
jarvice voices list                  # Lister voix disponibles
jarvice voices info <voice_id>       # Info détaillée voix
jarvice analyze <fichier>            # Analyser structure livre

# Options de conversion
--voice, -v          # Sélection voix (défaut: af_heart)
--chapters, -c       # Chapitres à convertir (ex: 1,3,5-7)
--all, -a            # Convertir tout le livre
--output, -o         # Dossier de sortie
--format             # Format audio (wav/mp3)
--speed              # Vitesse de lecture (0.5-2.0)
--quality            # Qualité (fast/balanced/high)
```

#### Workflow CLI
```
Input → Validation → Parsing → Détection chapitres → Segmentation → TTS → Assemblage → Output
```

---

### 2. **Parsers (parsers/)**

#### **Base Parser (base_parser.py)**
```python
class BaseParser(ABC):
    @abstractmethod
    def extract_text(self) -> str
    
    @abstractmethod
    def extract_metadata(self) -> dict
    
    @abstractmethod
    def get_toc(self) -> List[Chapter]  # Table of Contents
```

#### **Text Parser (text_parser.py)**
- Détection automatique encodage (UTF-8, Latin-1, etc.)
- Support formats : TXT, MD, RTF (basique)
- Extraction métadonnées (titre, auteur si présent)
- Préservation formatage paragraphes

#### **PDF Parser (pdf_parser.py)**
Stratégie multi-couches :

```python
# Priorité 1: Table des matières native
toc = pdf.get_toc()  # PyMuPDF

# Priorité 2: Détection heuristique
# - Analyse des changements de police/taille
# - Mots-clés : "Chapitre", "Chapter", "Partie"
# - Patterns numériques (1., I., etc.)

# Priorité 3: Fallback segmentation fixe
# Segments de ~5000 mots avec respect paragraphes
```

**Optimisations PDF** :
- PyMuPDF pour vitesse (C backend)
- Extraction texte page par page (économie mémoire)
- Cache layout pour réutilisation

---

### 3. **Chapter Detector (processors/chapter_detector.py)**

#### Algorithme de détection multi-pass

```python
class ChapterDetector:
    def detect(self, text: str) -> List[Chapter]:
        # Pass 1: TOC explicite
        chapters = self._find_toc_section(text)
        
        # Pass 2: Patterns chapitres
        if not chapters:
            chapters = self._find_chapter_markers(text)
        
        # Pass 3: Analyse structurelle
        if not chapters:
            chapters = self._analyze_structure(text)
        
        # Pass 4: Fallback segmentation
        if not chapters:
            chapters = self._fallback_segmentation(text)
        
        return self._validate_chapters(chapters)
```

#### Patterns de détection

```regex
# Français
^Chapitre\s+[IVXLCDM\d]+[\s:.\-]
^CHAPITRE\s+[IVXLCDM\d]+
^\d+\.\s+[A-Z]         # "1. Titre"
^Partie\s+[IVXLCDM\d]+

# Anglais
^Chapter\s+[IVXLCDM\d]+
^CHAPTER\s+[IVXLCDM\d]+

# Patterns universels
^\s*[IVXLCDM]+\.\s+[A-Z]
```

#### Validation de chapitres
- Longueur minimale : 500 mots
- Longueur maximale : 50,000 mots
- Overlap check (pas de chevauchement)
- Continuité du texte

---

### 4. **Segmenter (processors/segmenter.py)**

Segmentation intelligente pour optimiser TTS :

```python
class TextSegmenter:
    MAX_SEGMENT_CHARS = 3000      # Limite Kokoro
    MIN_SEGMENT_CHARS = 500
    
    def segment(self, text: str) -> List[str]:
        # 1. Split par paragraphes
        paragraphs = self._split_paragraphs(text)
        
        # 2. Grouper paragraphes
        segments = []
        current = []
        current_len = 0
        
        for para in paragraphs:
            if current_len + len(para) > self.MAX_SEGMENT_CHARS:
                segments.append('\n\n'.join(current))
                current = [para]
                current_len = len(para)
            else:
                current.append(para)
                current_len += len(para)
        
        # 3. Split paragraphes trop longs
        segments = self._split_long_paragraphs(segments)
        
        return segments
```

**Règles de segmentation** :
- ✅ Toujours terminer un paragraphe complet
- ✅ Respecter les limites de phrases
- ✅ Préserver ponctuation et pauses naturelles
- ✅ Éviter découpage dialogue

---

### 5. **TTS Engine (core/tts_engine.py)**

Wrapper optimisé pour Kokoro-82M :

```python
class KokoroEngine:
    def __init__(self, voice: str = 'af_heart', device: str = 'cuda'):
        self.device = torch.device(device)
        
        # Optimisations CUDA
        torch.backends.cudnn.benchmark = True
        torch.backends.cuda.matmul.allow_tf32 = True
        
        # Chargement modèle
        self.pipeline = KPipeline(
            lang_code='a',  # Auto-detect
            device=self.device
        )
        self.voice = voice
    
    def synthesize(self, text: str, streaming: bool = True):
        """
        Génère audio avec streaming pour minimiser latence
        """
        with torch.cuda.amp.autocast():  # Mixed precision
            generator = self.pipeline(text, voice=self.voice)
            
            for i, (gs, ps, audio) in enumerate(generator):
                yield audio  # Stream chunks
    
    def synthesize_batch(self, texts: List[str]):
        """
        Traitement batch pour segments courts
        """
        # Précharger tous les textes en mémoire GPU
        with torch.no_grad():
            for text in texts:
                yield from self.synthesize(text)
```

#### Optimisations RTX 4070 Super

```python
# Configuration GPU optimale
GPU_CONFIG = {
    'device': 'cuda:0',
    'dtype': torch.float16,          # Mixed precision
    'max_batch_size': 4,             # 12GB VRAM
    'num_workers': 4,                # CPU workers
    'pin_memory': True,              # DMA transfers
    'non_blocking': True,            # Async GPU ops
}

# Gestion mémoire
torch.cuda.empty_cache()             # Entre chapitres
torch.cuda.set_per_process_memory_fraction(0.9)
```

#### Profil de qualité

```yaml
fast:
  streaming: true
  precision: fp16
  chunk_size: 1000
  
balanced:  # Recommandé
  streaming: true
  precision: fp16
  chunk_size: 2000
  
high:
  streaming: false
  precision: fp32
  chunk_size: 3000
  post_processing: true  # Normalisation, noise gate
```

---

### 6. **Voice Manager (utils/voice_manager.py)**

Gestion de la bibliothèque de voix Kokoro :

```python
class VoiceManager:
    VOICE_CATALOG = {
        'af_heart': {
            'name': 'Heart (AF)',
            'gender': 'female',
            'language': 'en',
            'style': 'warm, narrative',
            'sample_rate': 24000
        },
        'af_sky': {
            'name': 'Sky (AF)',
            'gender': 'female',
            'language': 'en',
            'style': 'clear, professional'
        },
        # ... autres voix
    }
    
    def list_voices(self) -> List[dict]:
        """Liste toutes les voix disponibles"""
        
    def get_voice_info(self, voice_id: str) -> dict:
        """Informations détaillées sur une voix"""
        
    def download_voice(self, voice_id: str):
        """Télécharge une voix depuis HuggingFace"""
```

**Voix Kokoro disponibles** (v1.0) :
- `af_heart`, `af_sky`, `af_bella`, `af_sarah`
- `am_adam`, `am_michael`, `am_leo`
- `bf_emma`, `bf_isabella`
- `bm_george`, `bm_lewis`

---

### 7. **Pipeline (core/pipeline.py)**

Orchestration du processus complet :

```python
class ConversionPipeline:
    def __init__(self, config: Config):
        self.parser = self._get_parser(config.input_file)
        self.detector = ChapterDetector()
        self.segmenter = TextSegmenter()
        self.tts = KokoroEngine(config.voice, config.device)
        self.audio_manager = AudioManager(config.output_dir)
    
    def run(self, chapters: List[int] = None, convert_all: bool = False):
        # 1. Extraction texte
        logger.info("📖 Extraction du texte...")
        text = self.parser.extract_text()
        
        # 2. Détection chapitres
        logger.info("🔍 Détection des chapitres...")
        all_chapters = self.detector.detect(text)
        
        # 3. Sélection chapitres
        selected = self._select_chapters(all_chapters, chapters, convert_all)
        
        # 4. Conversion par chapitre
        for idx, chapter in enumerate(selected, 1):
            logger.info(f"🎙️ Conversion chapitre {idx}/{len(selected)}: {chapter.title}")
            
            # Segmentation
            segments = self.segmenter.segment(chapter.text)
            
            # TTS avec barre de progression
            audio_chunks = []
            for segment in tqdm(segments, desc="Segments"):
                audio = self.tts.synthesize(segment)
                audio_chunks.extend(audio)
            
            # Assemblage et sauvegarde
            output_path = self.audio_manager.save_chapter(
                chapter_num=chapter.number,
                title=chapter.title,
                audio_chunks=audio_chunks
            )
            
            logger.success(f"✅ Chapitre sauvegardé: {output_path}")
        
        # 5. Génération métadonnées
        self._generate_metadata(selected)
```

---

## ⚡ Optimisations de performance

### Stratégie de parallélisation

```python
# Option 1: Segments en parallèle (même chapitre)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    futures = [executor.submit(tts.synthesize, seg) for seg in segments]
    audios = [f.result() for f in futures]

# Option 2: Chapitres en parallèle (si RAM suffisant)
# ⚠️ Attention: 1 pipeline = ~2GB VRAM
# RTX 4070 Super (12GB) → max 4 pipelines simultanés

# Option 3: Pipeline multi-stage
# Parser → Queue → TTS (GPU) → Queue → Encoder (CPU)
```

### Gestion mémoire

```python
class MemoryManager:
    def __init__(self):
        self.max_gpu_memory = 10 * 1024**3  # 10GB sur 12GB
        self.max_cpu_memory = 8 * 1024**3   # 8GB
    
    def monitor_usage(self):
        gpu_used = torch.cuda.memory_allocated()
        if gpu_used > self.max_gpu_memory:
            torch.cuda.empty_cache()
            gc.collect()
```

### Estimations de performance

**Configuration: RTX 4070 Super (12GB VRAM)**

| Profil   | Vitesse       | VRAM    | Qualité |
|----------|---------------|---------|---------|
| Fast     | ~50x realtime | 2-3 GB  | Bonne   |
| Balanced | ~30x realtime | 3-4 GB  | Très bonne |
| High     | ~15x realtime | 4-6 GB  | Excellente |

**Exemple concret** :
- Livre 100,000 mots (~7h audio)
- Mode Balanced
- Temps conversion: **~14 minutes**

---

## 🔧 Configuration (config.py)

```python
@dataclass
class Config:
    # TTS
    voice: str = 'af_heart'
    quality: str = 'balanced'
    speed: float = 1.0
    
    # GPU
    device: str = 'cuda' if torch.cuda.is_available() else 'cpu'
    mixed_precision: bool = True
    
    # Segmentation
    max_segment_length: int = 3000
    min_segment_length: int = 500
    respect_paragraphs: bool = True
    
    # Audio
    sample_rate: int = 24000
    output_format: str = 'wav'
    bitrate: str = '192k'  # Pour MP3
    
    # Chemins
    voices_dir: Path = Path('./voices')
    output_dir: Path = Path('./output')
    cache_dir: Path = Path('./.cache')
    
    # Logging
    log_level: str = 'INFO'
    save_logs: bool = True
```

---

## 📊 Format de métadonnées

Chaque livre converti génère un fichier `metadata.json` :

```json
{
  "book": {
    "title": "Le Comte de Monte-Cristo",
    "author": "Alexandre Dumas",
    "source_file": "monte-cristo.pdf",
    "conversion_date": "2026-01-03T14:30:00Z"
  },
  "audio": {
    "voice": "af_heart",
    "quality": "balanced",
    "total_duration_seconds": 25200,
    "sample_rate": 24000,
    "format": "wav"
  },
  "chapters": [
    {
      "number": 1,
      "title": "Marseille - L'arrivée",
      "file": "chapter_01_marseille.wav",
      "duration_seconds": 1200,
      "word_count": 3500,
      "segments": 15
    }
  ],
  "stats": {
    "total_words": 120000,
    "total_chapters": 21,
    "conversion_time_seconds": 840,
    "average_speed_ratio": 30.0
  }
}
```

---

## 🎨 Interface CLI avec Rich

```python
from rich.console import Console
from rich.table import Table
from rich.progress import Progress

console = Console()

def display_chapters(chapters: List[Chapter]):
    table = Table(title="📚 Chapitres détectés")
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Titre", style="magenta")
    table.add_column("Mots", justify="right")
    table.add_column("~Durée", justify="right")
    
    for ch in chapters:
        duration = f"{ch.word_count / 150:.1f}m"  # ~150 mots/min
        table.add_row(
            str(ch.number),
            ch.title,
            f"{ch.word_count:,}",
            duration
        )
    
    console.print(table)
```

---

## 🚀 Exemples d'utilisation

### 1. Conversion complète

```bash
jarvice convert "mon-livre.pdf" --voice af_heart --all --output ./audiobooks/
```

### 2. Chapitres sélectifs

```bash
# Convertir chapitres 1, 5, 6, 7, 10
jarvice convert "livre.txt" -v am_michael -c 1,5-7,10
```

### 3. Analyse préalable

```bash
# Voir la structure détectée avant conversion
jarvice analyze "livre.pdf"
```

### 4. Mode rapide pour test

```bash
jarvice convert "livre.txt" -c 1 --quality fast
```

---

## 🧪 Tests et validation

### Tests unitaires

```python
# tests/test_chapter_detector.py
def test_detect_french_chapters():
    text = """
    Chapitre 1: Le début
    Lorem ipsum...
    
    Chapitre 2: La suite
    Dolor sit amet...
    """
    detector = ChapterDetector()
    chapters = detector.detect(text)
    
    assert len(chapters) == 2
    assert chapters[0].title == "Le début"
    assert chapters[1].title == "La suite"
```

### Tests d'intégration

```bash
# Test complet avec petit fichier
pytest tests/ --integration -v

# Test performance GPU
pytest tests/test_tts_engine.py --benchmark
```

---

## 📦 Installation et déploiement

### Installation

```bash
# 1. Cloner le repo
git clone <repo-url> jarvice-reader
cd jarvice-reader

# 2. Créer environnement virtuel
python -m venv venv
venv\Scripts\activate  # Windows

# 3. Installer dépendances système
# espeak-ng requis pour phonétisation
winget install espeak-ng

# 4. Installer dépendances Python
pip install -r requirements.txt

# 5. Télécharger voix de base
python -c "from kokoro import KPipeline; KPipeline(lang_code='a')"

# 6. Configuration
cp .env.example .env
# Éditer .env si nécessaire

# 7. Test installation
jarvice voices list
```

### Configuration CUDA

```bash
# Vérifier installation CUDA
nvidia-smi

# Vérifier PyTorch CUDA
python -c "import torch; print(torch.cuda.is_available())"
# Doit afficher: True

# Installer PyTorch avec CUDA (si nécessaire)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

---

## 🛠️ Extensions futures possibles

### Phase 2: Interface web

```
Frontend: React + TailwindCSS
Backend: FastAPI
Features:
  - Upload drag & drop
  - Prévisualisation structure
  - Lecteur audio intégré
  - Gestion bibliothèque
```

### Phase 3: Fonctionnalités avancées

- **Multi-voix** : Voix différentes par personnage (dialogues)
- **Effets audio** : Musique de fond, effets sonores
- **SSML** : Contrôle prosody avancé
- **Clonage voix** : Intégration modèle custom
- **Formats e-book** : Support EPUB, MOBI
- **Cloud processing** : Option GPU cloud si pas de GPU local

---

## 📈 Métriques de succès

### Performance cible
- ✅ Vitesse: >20x realtime en mode balanced
- ✅ Qualité: Naturalness score >4/5
- ✅ Précision chapitres: >95% détection correcte
- ✅ Stabilité: 0 crash sur livres <100k mots

### Benchmarks

```python
# Script de benchmark
python scripts/benchmark.py --book test_books/sample.pdf --iterations 5

# Résultats attendus RTX 4070 Super:
# - Temps parsing: <2s
# - Temps détection: <1s
# - TTS 10k mots: ~20-30s
# - VRAM peak: <5GB
# - CPU usage: <30%
```

---

## 🐛 Troubleshooting

### Problèmes courants

#### 1. CUDA out of memory
```python
# Solution: Réduire batch size ou quality
jarvice convert livre.pdf --quality fast
```

#### 2. Voix non trouvée
```bash
# Re-télécharger voix
python -m kokoro.download --voice af_heart
```

#### 3. PDF extraction incomplète
```python
# Essayer parser alternatif
USE_PDFPLUMBER=1 jarvice convert livre.pdf
```

#### 4. Chapitres mal détectés
```bash
# Mode manuel: spécifier ranges
jarvice convert livre.pdf --manual-chapters "0-5000,5001-10000,..."
```

---

## 📚 Références

### Documentation technique
- **Kokoro-82M**: https://huggingface.co/hexgrad/Kokoro-82M
- **Kokoro GitHub**: https://github.com/hexgrad/kokoro
- **StyleTTS2**: https://arxiv.org/abs/2306.07691

### Bibliothèques
- **PyTorch**: https://pytorch.org/docs/stable/
- **PyMuPDF**: https://pymupdf.readthedocs.io/
- **Click**: https://click.palletsprojects.com/
- **Rich**: https://rich.readthedocs.io/

### Ressources GPU
- **CUDA Best Practices**: https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/
- **RTX 4070 Super Specs**: 12GB GDDR6X, 7168 CUDA cores

---

## ✅ Checklist développement

### MVP (Minimum Viable Product)
- [ ] Structure projet complète
- [ ] Parser texte fonctionnel
- [ ] Parser PDF basique
- [ ] Détection chapitres (patterns simples)
- [ ] Segmentation paragraphes
- [ ] Intégration Kokoro TTS
- [ ] CLI de base (convert, list-voices)
- [ ] Export WAV
- [ ] Tests unitaires core

### Version 1.0
- [ ] Détection chapitres avancée (ML?)
- [ ] Support multi-langues
- [ ] Export MP3 + métadonnées
- [ ] Gestion cache/reprise
- [ ] Profils qualité
- [ ] Documentation complète
- [ ] CI/CD pipeline
- [ ] Binaire standalone (PyInstaller)

### Version 2.0
- [ ] Interface web
- [ ] API REST
- [ ] Gestion utilisateurs/bibliothèque
- [ ] Multi-voix intelligent
- [ ] Prévisualisation audio
- [ ] Édition post-conversion

---

## 🎯 Guide pour l'IA de développement

### Ordre d'implémentation recommandé

1. **Setup initial** (1h)
   - Créer structure dossiers
   - requirements.txt
   - Configuration de base

2. **Parser texte** (2h)
   - Classe BaseParser
   - TextParser avec détection encodage
   - Tests basiques

3. **TTS Engine** (3h)
   - Wrapper Kokoro
   - Optimisations CUDA
   - Tests génération audio

4. **Segmenter** (2h)
   - Logique segmentation paragraphes
   - Validation limites
   - Tests edge cases

5. **Chapter Detector** (4h)
   - Patterns regex français/anglais
   - Validation/scoring
   - Fallback segmentation
   - Tests sur vrais livres

6. **Parser PDF** (3h)
   - Intégration PyMuPDF
   - Extraction texte + structure
   - Tests PDF variés

7. **Pipeline** (3h)
   - Orchestration complète
   - Gestion erreurs
   - Logging/monitoring

8. **CLI** (3h)
   - Interface Click
   - Rich formatting
   - Toutes commandes

9. **Audio Manager** (2h)
   - Assemblage chunks
   - Export formats
   - Métadonnées

10. **Polish** (4h)
    - Tests d'intégration
    - Documentation
    - Optimisations finales

**Total estimation: ~27h de développement**

### Principes à suivre

1. **Modulaire**: Chaque composant indépendant
2. **Testable**: Tests dès le début
3. **Performant**: Profiler régulièrement
4. **Maintenable**: Code propre, commenté
5. **Extensible**: Interfaces abstraites
6. **Robuste**: Gestion erreurs complète

### Points d'attention

⚠️ **Critique**:
- Gestion mémoire GPU (éviter OOM)
- Validation input utilisateur
- Encoding texte (chardet crucial)
- Respect limites Kokoro (3000 chars)

⚡ **Performance**:
- Streaming TTS dès que possible
- Cache parsing PDF
- Parallélisation intelligente
- Cleanup GPU entre chapitres

🧪 **Tests**:
- Livres de tailles variées (1k-100k mots)
- PDFs de sources diverses (scans, natifs)
- Cas limites (pas de chapitres, 1 seul, etc.)
- Stress test GPU (livres >50k mots)

---

## 📝 Notes de fin

Ce document est un guide complet pour développer **Jarvice Reader**. Il couvre:
- ✅ Architecture technique détaillée
- ✅ Choix technologiques justifiés
- ✅ Optimisations GPU spécifiques RTX 4070 Super
- ✅ Structure code modulaire
- ✅ Algorithmes détaillés (segmentation, détection)
- ✅ Plan d'implémentation étape par étape
- ✅ Tests et validation
- ✅ Extensions futures

**Prochaine étape**: Commencer l'implémentation avec la structure de base et le TTS engine.

---

*Document généré le 3 janvier 2026*  
*Version: 1.0*  
*Architecture pour: RTX 4070 Super (12GB VRAM)*
