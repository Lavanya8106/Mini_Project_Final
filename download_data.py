"""Step 1: download the dataset from Kaggle automatically (no manual files).
Needs your kaggle.json API token in ~/.kaggle/ (Windows: C:\\Users\\<you>\\.kaggle\\)."""
from kaggle.api.kaggle_api_extended import KaggleApi

DATASET = "uciml/electric-power-consumption-data-set"   # copy from the Kaggle dataset URL if this changes

api = KaggleApi()
api.authenticate()
api.dataset_download_files(DATASET, path="data", unzip=True)
print("Downloaded to the data/ folder")
