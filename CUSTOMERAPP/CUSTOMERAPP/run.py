import os
from app import create_app

app = create_app()

if __name__ == '__main__':
    # Port 5500 — matches POS `sync_utils` / `sync_config.json` default for menu sync
    port = int(os.environ.get('PORT', '5500'))
    app.run(host='0.0.0.0', port=port, debug=True)
