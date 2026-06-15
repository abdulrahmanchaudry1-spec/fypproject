"""Run Flask POS"""
import os
import sys

# Ensure POSRESTURANT models can be imported
project_root = os.path.dirname(os.path.abspath(__file__))
pos_src = os.path.join(project_root, '..', 'POSRESTURANT', 'src')
pos_src = os.path.abspath(pos_src)
if pos_src not in sys.path:
    sys.path.insert(0, pos_src)

# Set DATABASE_URL to match POS system if not set
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss')

from app import create_app
app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
