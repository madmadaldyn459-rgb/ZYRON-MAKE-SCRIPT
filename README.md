# ZYRON

Independent Flask app for the ZYRON script-making tools.

## Render
- Runtime: Python 3
- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --workers 1 --threads 4 --timeout 180`
- Environment: `SITE_PASSWORD`, `SECRET_KEY`

The data-map wall penetration tool accepts a ZIP archive, selects its largest non-directory member, applies the same recursive `false` to `true` MeshCollider modification used by the original UABE tool, serializes the Unity file with mandatory LZMA packing, and returns a ZIP with the modified member in its original location.
