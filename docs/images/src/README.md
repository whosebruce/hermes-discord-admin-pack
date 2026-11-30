# README pictures

The before/after pictures in the main README are drawn pages with made-up names, not
screenshots. `build.py` writes one HTML page per picture and `render.sh` screenshots each
one with headless Chrome and trims it.

```bash
bash docs/images/src/render.sh   # needs Google Chrome and a Python with Pillow
```

Edit the words in `build.py`, run the script, and commit the new PNG files in `docs/images/`.
The generated `.html` pages are not committed.
