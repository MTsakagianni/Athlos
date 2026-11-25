# ATHLOS

A Django sports nutrition and training equipment shop, built for Internet Programming coursework.

## Current implementation

- Catalogue by category and subcategory, searched by product name or brand and filtered by brand and price.
- Colour, size, flavour, flavour/weight and pack-size variants, with SKU-specific prices, stock and photos.
- For Her and For Him collection banners with gold accents.
- Session-based favourites and cart, including asynchronous updates and removal/undo.
- Django administration for products, categories, brands, variants and images.

This is work in progress. Registration/profile/dashboard, member-owned persistent wishlists, reviews, recommendations, checkout/orders, in-site administration and administrator analytics remain to be implemented. Django admin does not replace the assignment's in-site administration requirement. Deployment and Lighthouse checks remain separate milestones.

## Run locally

Use the project's Python virtual environment in the VS Code terminal.

```text
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8001
```

Set the `DJANGO_SECRET_KEY` environment variable first. `.env.example` documents the variable; the application does not automatically load a `.env` file. Never commit a real secret key, local database or virtual environment.

## Check changes

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

The regression tests cover catalogue scope, brand/price filtering, variant prices, unavailable selections, saved navigation, favourites, cart stock limits, undo, CSRF and POST requirements. Keyboard interactions also need browser checks: Tab to a category, Enter/Space to toggle, arrows to move, Escape to close and restore focus, and click outside to dismiss.

## Catalogue data

`shop/fixtures/catalogue.json` stores catalogue records only, without users, passwords, sessions or orders. It contains the current 40 products, 67 variants and 17 categories.

For a **new empty development database**, after migration:

```text
python manage.py loaddata catalogue
python manage.py createsuperuser
```

Do not reload the fixture over an existing catalogue you have edited: matching primary keys would be overwritten. Uploaded product photos live under `media/` and must be copied separately from the existing project or restored from its media backup; a fixture stores image paths, not image bytes.

## Interaction details

Category order is Sports Nutrition, Training Equipment, ATHLOS Originals. A category name opens its submenu; the first submenu link opens all products in that category. Enter/Space, Escape, outside-click and arrow navigation are handled in `static/js/navigation.js`; Bootstrap manages the main header menu.

Search stays inside the selected category by default. The search field explains this. **Search all products** submits the current text and other filters while removing the category restriction. Normal filtering and this explicit global action work without JavaScript.

## Images and dependencies

Python dependencies are pinned in `requirements.txt`. The templates load Bootstrap 5.3.9 (with integrity hashes), Inter and Barlow Condensed. JavaScript is external and deferred; templates share navigation/footer/includes.

For Her uses a Gold's Gym campaign image from [Steiner Creative](https://www.steiner-creative.com/recent-project/built-by-gods), with an AI-extended background. For Him uses an AI image found in [this Midjourney article](https://medium.com/@libelune/best-canon-eos-for-sports-photography-in-midjourney-v7-prompts-4a43c727bb9c), also extended for the banner. Product photos belong to their respective brands. Usage permission for third-party photographs has not been verified. Record these sources and the AI assistance in the final coursework acknowledgements.
