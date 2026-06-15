from app import create_app, db
from app.models import MenuItem, Category

app = create_app()

with app.app_context():
    print("Categories:", Category.query.count())
    print("MenuItems:", MenuItem.query.count())
    for item in MenuItem.query.all():
        print(f"- {item.name} (${item.price}) [Cat: {item.category_id}]")
