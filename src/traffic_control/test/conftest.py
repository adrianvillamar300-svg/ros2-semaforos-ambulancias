"""Agrega tools/ al path para que las pruebas importen make_demo_video."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
