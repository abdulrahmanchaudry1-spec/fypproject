from app import create_app, db
from app.models import MenuItem

app = create_app()

with app.app_context():
    items = MenuItem.query.all()
    for item in items:
        print(f"ID: {item.id} | Name: {item.name} | Image: '{item.image}'")
