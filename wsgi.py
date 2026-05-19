import sys
import os

# Add INMAT.py folder to sys.path so KAUFUMBWE can be imported
current_dir = os.path.dirname(os.path.abspath(__file__))
inmat_dir = os.path.join(current_dir, 'INMAT.py')
sys.path.insert(0, inmat_dir)

from KAUFUMBWE import app, init_db  # type: ignore

# Initialize or migrate database on server startup
init_db()
