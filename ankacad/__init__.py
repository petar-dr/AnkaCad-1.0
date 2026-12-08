import os

MOD_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
DATA_DIR = os.path.join(MOD_DIR, "data")
CACHE_PATH = os.path.join(DATA_DIR, "materijali.json")
THUMB_DIR = os.path.join(DATA_DIR, "thumbs")
