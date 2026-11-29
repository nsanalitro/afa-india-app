"""Los tests importan los módulos de la app (carpeta padre)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
