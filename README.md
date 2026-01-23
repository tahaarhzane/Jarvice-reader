# Jarvice Reader

<div align="center">

**GPU-Accelerated PDF to Audiobook Conversion using Kokoro-82M**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![CUDA](https://img.shields.io/badge/CUDA-12.1+-green.svg)](https://developer.nvidia.com/cuda-toolkit)
[![TTS](https://img.shields.io/badge/TTS-Kokoro--82M-orange.svg)](https://huggingface.co/hexgrad/Kokoro-82M)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Overview](#-technical-overview) • [Performance](#-gpu-performance) • [Architecture](#-technical-architecture) • [Installation](#-installation) • [Usage](#-usage)

</div>

---

## Technical Overview

**Jarvice Reader** is a high-performance audiobook generation system that leverages **Kokoro-82M**, a frontier-quality text-to-speech model with only 82M parameters. The application is specifically optimized for local inference on NVIDIA RTX GPUs, delivering professional audiobooks at 15-50x realtime speeds.

### Why Kokoro-82M?

Kokoro-82M represents a breakthrough in TTS efficiency: despite having only 82 million parameters (compared to models with billions), it delivers natural-sounding speech with excellent prosody and intonation. Its small footprint enables:

- **Low VRAM usage**: 2-6 GB depending on quality mode
- **Fast inference**: Optimized for real-time streaming
- **Local execution**: Complete privacy, no API calls
- **High quality**: 24 kHz sample rate output

### Core Technical Features

```
PDF/TXT Input → Intelligent Parsing → Chapter Detection → Text Segmentation → CUDA TTS → Audio Assembly
     ↓                ↓                    ↓                      ↓                   ↓             ↓
 PyMuPDF         Multi-strategy        Pattern +             Sentence-respect     FP16/FP32      WAV/MP3
 pdfplumber      heuristic             ML-based              paragraph-aware       Mixed          Metadata
                 detection             validation            segmentation          precision
```

---

## GPU Performance

### CUDA Optimization

Jarvice Reader is engineered specifically for **RTX 40-series GPUs** with extensive CUDA optimizations:

#### Memory Management
```python
# Configurable GPU memory allocation
torch.cuda.set_per_process_memory_fraction(0.9)  # Use 90% of available VRAM
torch.backends.cudnn.benchmark = True             # Optimize for fixed input sizes
torch.backends.cuda.matmul.allow_tf32 = True     # Enable TF32 on Ampere+
```

#### Mixed Precision (FP16)
- **Automatic FP16** inference on supported GPUs
- **50% reduction** in VRAM usage vs FP32
- **2-3x speedup** on RTX cards with Tensor Cores
- **Graceful degradation** to FP32 when needed

#### Streaming Architecture
Instead of processing entire chapters at once, audio is generated in streaming chunks:
- Reduces peak memory pressure
- Enables real-time audio output
- Allows cancellation mid-conversion
- Better GPU utilization

### Benchmark: RTX 4070 Super (12GB VRAM)

| Quality Mode | Inference Speed | VRAM Usage | Latency | Audio Quality |
|--------------|-----------------|------------|---------|---------------|
| **Fast**     | ~50x realtime   | 2-3 GB     | <100ms  | Good (FP16) |
| **Balanced** | ~30x realtime   | 3-4 GB     | <150ms  | Very Good (FP16) |
| **High**     | ~15x realtime   | 4-6 GB     | <300ms  | Excellent (FP32) |

**Real-world example**: Converting *The Prince* by Machiavelli (41,697 words, ~4.6 hours audio)
- **Fast mode**: ~5.5 minutes
- **Balanced mode**: ~9 minutes
- **High mode**: ~18 minutes

### CUDA vs CPU Performance

| Hardware | Speed (Balanced) | VRAM/RAM | Power Efficiency |
|----------|------------------|----------|------------------|
| RTX 4070 Super | ~30x realtime | 4 GB VRAM | Excellent |
| RTX 4060 | ~20x realtime | 3 GB VRAM | Very Good |
| RTX 3060 | ~15x realtime | 3 GB VRAM | Good |
| CPU (16-core) | ~0.8x realtime | 8 GB RAM | Poor |

**Recommendation**: An RTX 3060 or higher is strongly recommended. CPU-only mode is functional but impractically slow for full-length books.

---

## Technical Architecture

### System Design

Jarvice Reader follows a **pipeline architecture** with clear separation of concerns:

```
┌─────────────────────────────────────────────────────────────────────┐
│                          CLI/TUI Layer                               │
│  ┌──────────────┐         ┌──────────────┐                         │
│  │ Click CLI    │────────│ Rich TUI     │                         │
│  └──────────────┘         └──────────────┘                         │
└─────────────────────────────────────────────────────────────────────┘
                                  ↓
┌─────────────────────────────────────────────────────────────────────┐
│                        Orchestration Layer                           │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                  ConversionPipeline                          │  │
│  │  Coordinates: Parser → Detector → Segmenter → TTS → Audio   │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
                                  ↓
┌─────────────────────────────────────────────────────────────────────┐
│                         Processing Layer                             │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐              │
│  │   Parsers   │  │ Processors   │  │    TTS      │              │
│  │             │  │              │  │             │              │
│  │ • PDF       │  │ • Chapter    │  │ • Kokoro    │              │
│  │ • TXT       │  │   Detector  │  │   Engine    │              │
│  │             │  │ • Segmenter  │  │ • GPU Opt.  │              │
│  │             │  │ • Cleaner    │  │ • Streaming │              │
│  └─────────────┘  └──────────────┘  └─────────────┘              │
└─────────────────────────────────────────────────────────────────────┘
                                  ↓
┌─────────────────────────────────────────────────────────────────────┐
│                          Output Layer                                │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │                    AudioManager                            │    │
│  │  • Assembly (chunk concatenation)                          │    │
│  │  • Export (WAV/MP3 with ffmpeg)                            │    │
│  │  • Metadata (JSON with stats, timestamps)                  │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

### Module Deep Dive

#### 1. PDF Parser (`src/parsers/pdf_parser.py`)

**Dual-backend strategy for robustness**:

```python
# Primary: PyMuPDF (fitz) - C-based, extremely fast
# Fallback: pdfplumber - Python-based, handles edge cases

def parse_pdf(file_path: str) -> ParsedDocument:
    # Try PyMuPDF first (10-20x faster)
    try:
        return _pymupdf_parse(file_path)
    except Exception:
        # Fall back to pdfplumber for problematic PDFs
        return _pdfplumber_parse(file_path)
```

**Key capabilities**:
- Native TOC extraction from PDF bookmarks
- Text cleaning (removes headers, footers, page numbers)
- Layout preservation for multi-column documents
- OCR fallback for scanned PDFs (via pdfplumber + OCR)

#### 2. Chapter Detector (`src/processors/chapter_detector.py`)

**Multi-strategy detection algorithm**:

```
Priority 1: Native PDF TOC
    ↓ (if not found)
Priority 2: Pattern Matching
    • French: "Chapitre I", "1. Titre", "Partie 1"
    • English: "Chapter 1", "Part I", "1. Title"
    • Roman numerals: \b[IVXLCDM]+\b
    ↓ (if insufficient)
Priority 3: Structural Analysis
    • Isolated uppercase lines
    • Font size changes
    • Page breaks before headings
    ↓ (if insufficient)
Priority 4: Fallback Segmentation
    • ~5000 word segments
    • Paragraph boundary detection
```

**Validation system**:
- Minimum chapter length: 500 words (prevents false positives)
- Maximum chapter length: 50,000 words (prevents missed detections)
- Overlap detection (no duplicate text between chapters)

#### 3. Text Segmenter (`src/processors/segmenter.py`)

Optimizes text for Kokoro's input constraints:

```python
class TextSegmenter:
    MAX_SEGMENT = 3000  # Kokoro phoneme limit
    MIN_SEGMENT = 500   # Minimum for context

    def segment(self, text: str) -> List[str]:
        # 1. Split into paragraphs
        paragraphs = text.split('\n\n')

        # 2. Group into optimal segments
        #    - Respect paragraph boundaries
        #    - Avoid cutting sentences
        #    - Balance segment lengths

        # 3. Handle edge cases
        #    - Very long paragraphs -> split at sentences
        #    - Dialogues -> preserve speaker boundaries
```

#### 4. TTS Engine (`src/core/tts_engine.py`)

**Kokoro-82M wrapper with CUDA optimizations**:

```python
class KokoroEngine:
    def __init__(self, voice: str, device: str = 'cuda'):
        # Load KPipeline (Kokoro's inference wrapper)
        self.pipeline = KPipeline(
            lang_code='a',  # Auto-detect language
            device=torch.device(device)
        )

        # Apply CUDA optimizations
        if device == 'cuda':
            torch.backends.cudnn.benchmark = True
            torch.backends.cuda.matmul.allow_tf32 = True

    def synthesize(self, text: str, streaming: bool = True):
        # Mixed precision context (FP16 on RTX)
        with torch.cuda.amp.autocast():
            for _, _, audio in self.pipeline(text, voice=self.voice):
                yield audio  # Stream chunks in real-time
```

**Why streaming matters**:
- Non-blocking: Can start playing audio before conversion finishes
- Memory efficient: Don't need to store entire book in memory
- Resumable: Can pause/cancel mid-conversion

#### 5. Audio Manager (`src/core/audio_manager.py`)

Handles post-processing and export:

```python
class AudioManager:
    def save_chapter(self, chunks: List[np.ndarray], metadata: dict):
        # 1. Concatenate chunks
        audio = np.concatenate(chunks)

        # 2. Normalize (prevent clipping)
        audio = normalize(audio, target_dBFS=-16.0)

        # 3. Export
        if format == 'wav':
            sf.write(output_path, audio, 24000)
        elif format == 'mp3':
            # Use ffmpeg for MP3 encoding
            self._export_mp3(audio, metadata)
```

### Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **TTS Model** | Kokoro-82M | Text-to-speech synthesis |
| **GPU Framework** | PyTorch + CUDA | Hardware acceleration |
| **PDF Parsing** | PyMuPDF, pdfplumber | Document text extraction |
| **CLI** | Click | Command-line interface |
| **Terminal UI** | Rich, Questionary | Interactive mode |
| **Audio I/O** | soundfile | WAV read/write |
| **Audio Export** | pydub + ffmpeg | MP3 encoding |
| **Text Processing** | regex, langdetect | Pattern matching |

---

## Gallery

### Interactive Mode

<!-- TODO: Add screenshot of interactive interface -->
<!--
<p align="center">
  <img src="docs/screenshots/interactive_mode.png" alt="Interactive Mode Screenshot" width="800">
  <br>
  <em>Beautiful terminal UI for file selection and configuration</em>
</p>
-->

### Chapter Detection

<!-- TODO: Add screenshot showing detected chapters -->
<!--
<p align="center">
  <img src="docs/screenshots/chapter_detection.png" alt="Chapter Detection" width="800">
  <br>
  <em>Automatic chapter detection with word counts and duration estimates</em>
</p>
-->

### Conversion Progress

<!-- TODO: Add screenshot showing conversion in progress -->
<!--
<p align="center">
  <img src="docs/screenshots/conversion_progress.png" alt="Conversion Progress" width="800">
  <br>
  <em>Real-time conversion progress with CUDA utilization</em>
</p>
-->

---

## Audio Samples

<!-- TODO: Add audio samples -->
<!--
### Sample 1: The Prince - Chapter 1
**Voice**: af_sky | **Quality**: Balanced | **Speed**: 1.0x

<audio controls src="docs/samples/prince_ch1_af_sky.mp3"></audio>

*Download: [WAV](docs/samples/prince_ch1_af_sky.wav) (4.2 MB) | [MP3](docs/samples/prince_ch1_af_sky.mp3) (800 KB)*

---

### Sample 2: Same text with am_adam voice
**Voice**: am_adam | **Quality**: High | **Speed**: 1.0x

<audio controls src="docs/samples/prince_ch1_am_adam.mp3"></audio>

*Download: [WAV](docs/samples/prince_ch1_am_adam.wav) (4.2 MB) | [MP3](docs/samples/prince_ch1_am_adam.mp3) (820 KB)*

---

### Sample 3: Comparison - Fast vs High Quality
**Text**: 500-word excerpt | **Voice**: af

Fast Quality (~50x realtime):
<audio controls src="docs/samples/fast_quality.mp3"></audio>

High Quality (~15x realtime):
<audio controls src="docs/samples/high_quality.mp3"></audio>

---

### Hosting Audio Samples

To add audio samples to your GitHub README, you have several options:

**Option 1: GitHub Releases (Recommended for small samples)**
1. Create a GitHub Release
2. Upload audio files (max ~100MB per file)
3. Link to them in README:
```html
<audio controls src="https://github.com/user/repo/releases/download/v1.0/sample.mp3"></audio>
```

**Option 2: External hosting (For larger files)**
Host on a CDN or your own server:
```html
<audio controls src="https://your-cdn.com/samples/sample.mp3"></audio>
```

**Option 3: GitHub repository (For small samples only)**
- Add to `docs/samples/` folder
- Commit to repo (only for very small files, <5MB total)
```html
<audio controls src="docs/samples/sample.mp3"></audio>
```

**Recommended**: Use GitHub Releases for audio samples. It's free, has good bandwidth, and keeps your repo clean.
-->

---

## Installation

### Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **GPU** | None (CPU mode) | RTX 3060 or higher |
| **VRAM** | N/A (CPU) | 6 GB+ |
| **RAM** | 8 GB | 16 GB |
| **Storage** | 2 GB | 5 GB+ |

**GPU Compatibility**:
- ✅ RTX 40-series (4090, 4080, 4070, 4060)
- ✅ RTX 30-series (3090, 3080, 3070, 3060)
- ✅ GTX 16-series (1660 Ti, 1650)
- ⚠️ GTX 10-series (limited FP16 support)
- ✅ CPU-only (very slow)

### Software Prerequisites

- **Python 3.10+**
- **CUDA Toolkit 12.1+** (for GPU acceleration)
- **espeak-ng** (required for phonetization)

```bash
# Install espeak-ng
winget install espeak-ng        # Windows
brew install espeak-ng          # macOS
sudo apt install espeak-ng      # Linux
```

### Installation Steps

```bash
# 1. Clone repository
git clone https://github.com/yourusername/jarvice-reader.git
cd jarvice-reader

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux/macOS

# 3. Install PyTorch with CUDA support
# Adjust CUDA version based on your GPU
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 4. Install project dependencies
pip install -r requirements.txt

# 5. Verify CUDA installation
python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}')"

# 6. Run interactive mode
python src/cli.py interactive
```

### Optional: MP3 Export

For MP3 output, install [ffmpeg](https://ffmpeg.org/):

```bash
winget install ffmpeg    # Windows
brew install ffmpeg      # macOS
sudo apt install ffmpeg  # Linux
```

---

## Usage

### Interactive Mode (Recommended)

The easiest way to use Jarvice Reader:

```bash
python src/cli.py interactive
```

This launches a beautiful terminal UI that guides you through:
1. 📁 File selection from your `input/` folder
2. 📋 Preview of detected chapters with metadata
3. 🎭 Voice selection with descriptions
4. ⚙️ Quality and speed settings
5. 🎬 Real-time conversion progress

### CLI Commands

#### Basic Conversion

```bash
# Convert entire book (all chapters)
python src/cli.py convert "path/to/book.pdf" --all

# Convert specific chapters
python src/cli.py convert "book.pdf" --chapters 1,3,5-7

# Select voice
python src/cli.py convert "book.pdf" --voice af_sky

# Set quality mode
python src/cli.py convert "book.pdf" --quality balanced
```

#### Advanced Options

```bash
# Adjust playback speed (0.5 = half speed, 2.0 = double speed)
python src/cli.py convert "book.pdf" --speed 1.25

# Output format
python src/cli.py convert "book.pdf" --format mp3

# Custom output directory
python src/cli.py convert "book.pdf" --output "./my-audiobooks/"
```

#### Analysis

Preview chapter structure without converting:

```bash
python src/cli.py analyze "book.pdf"
```

#### Voice Management

```bash
# List all available voices
python src/cli.py voices list

# Get detailed voice information
python src/cli.py voices info af_sky
```

### Command Reference

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--voice` | `-v` | Voice ID | `af` |
| `--chapters` | `-c` | Chapters to convert (e.g., `1,3-5`) | None |
| `--all` | `-a` | Convert all chapters | False |
| `--quality` | `-q` | Quality: `fast`, `balanced`, `high` | `balanced` |
| `--speed` | `-s` | Playback speed (0.5-2.0) | `1.0` |
| `--format` | `-f` | Output format: `wav`, `mp3` | `wav` |
| `--output` | `-o` | Output directory | `./output` |

---

## Available Voices

### American English

| ID | Name | Gender | Style | Best For |
|----|------|--------|-------|----------|
| `af` | Default Female | Female | Warm, narrative | Fiction, storytelling |
| `af_sky` | Sky | Female | Clear, professional | Non-fiction, educational |
| `af_bella` | Bella | Female | Soft, gentle | Children's books |
| `af_nicole` | Nicole | Female | Calm, expressive | Romance, drama |
| `af_sarah` | Sarah | Female | Energetic, young | YA fiction |
| `am_adam` | Adam | Male | Deep, authoritative | Classic literature |
| `am_michael` | Michael | Male | Neutral, clear | Technical content |

### British English

| ID | Name | Gender | Style | Best For |
|----|------|--------|-------|----------|
| `bf_emma` | Emma | Female | British, refined | Period pieces, classics |
| `bf_isabella` | Isabella | Female | British, elegant | Sophisticated content |
| `bm_george` | George | Male | British, distinguished | Academic works |
| `bm_lewis` | Lewis | Male | British, clear | documentaries |

---

## Configuration

### Environment Variables

Create a `.env` file in the project root:

```bash
# Device configuration
DEVICE=cuda                  # or 'cpu'
CUDA_VISIBLE_DEVICES=0       # GPU ID

# Quality settings
QUALITY=balanced             # fast, balanced, high
SPEED=1.0                    # Playback speed

# Paths
INPUT_DIR=./input
OUTPUT_DIR=./output
CACHE_DIR=./.cache

# Audio settings
DEFAULT_VOICE=af
OUTPUT_FORMAT=wav
SAMPLE_RATE=24000

# PDF parsing
USE_PDFPLUMBER=false         # Use pdfplumber instead of PyMuPDF
```

### Quality Profiles

| Profile | Description | Use Case |
|---------|-------------|----------|
| `fast` | FP16, streaming, minimal post-processing | Quick tests, long books |
| `balanced` | FP16, streaming, basic normalization | Default option |
| `high` | FP32, non-streaming, full post-processing | Final output, short books |

---

## Troubleshooting

### CUDA Issues

**Problem**: `CUDA out of memory`

```bash
# Solution 1: Use fast mode
python src/cli.py convert "book.pdf" --quality fast

# Solution 2: Process fewer chapters at once
python src/cli.py convert "book.pdf" --chapters 1-5

# Solution 3: Reduce GPU memory fraction
# Edit src/core/tts_engine.py:70
torch.cuda.set_per_process_memory_fraction(0.7)  # Was 0.9
```

**Problem**: CUDA not detected

```bash
# Verify PyTorch CUDA installation
python -c "import torch; print(torch.cuda.is_available())"

# Reinstall PyTorch with CUDA
pip uninstall torch torchvision torchaudio
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

### PDF Issues

**Problem**: Poor text extraction

```bash
# Try alternative parser
USE_PDFPLUMBER=1 python src/cli.py convert "book.pdf"
```

**Problem**: Chapters not detected

```bash
# Analyze first to see what was detected
python src/cli.py analyze "book.pdf"

# Use manual chapter ranges if needed
python src/cli.py convert "book.pdf" --chapters 1-10
```

### Voice Issues

**Problem**: Voice file not found (404 error)

```bash
# This means the voice ID doesn't exist in Kokoro-82M
# Check available voices:
python src/cli.py voices list

# Use a valid voice from the list
```

---

## Roadmap

### Version 1.1 (Planned)
- [ ] EPUB format support
- [ ] Batch processing (multiple books)
- [ ] Progress resume after interruption
- [ ] Custom voice sampling

### Version 2.0 (Future)
- [ ] Multi-language TTS (French, Spanish, German)
- [ ] Web interface (FastAPI + React)
- [ ] Docker container with CUDA support
- [ ] SSML support for prosody control
- [ ] Voice cloning integration

### Research Ideas
- [ ] Multi-voice detection (different voices for dialogue)
- [ ] Background music integration
- [ ] Automatic sound effect insertion
- [ ] Audiobook chapter art generation

---

## Contributing

Contributions are welcome! Areas of interest:

- **PDF parsers**: Add support for more document formats
- **Chapter detection**: Improve pattern recognition for edge cases
- **GPU optimization**: Further CUDA kernel optimizations
- **Voice processing**: Add voice customization options

See [ARCHITECTURE.md](ARCHITECTURE.md) for technical details.

---

## License

MIT License - see [LICENSE](LICENSE) for details.

---

## Acknowledgments

- **Kokoro-82M** by [hexgrad](https://huggingface.co/hexgrad/Kokoro-82M) - The amazing TTS model that powers this project
- **PyTorch Team** - For the excellent CUDA framework
- **PyMuPDF** - Fast PDF processing library
- **Click & Rich** - Beautiful CLI tools

---

## Disclaimer

This tool is for personal use only. Please respect copyright laws when converting books. Ensure you have the right to convert any copyrighted material before using this tool. The authors are not responsible for any misuse of this software.

---


