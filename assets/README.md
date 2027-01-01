# Optional wordmark

No wordmark is shown by default.

To add one, provide your own transparent PNG, SVG, or WebP with `--wordmark /path/to/logo.png`,
or set `brand.wordmark` in the configuration. Use a light-colored image so it is visible on the
black background. It appears as a small persistent bottom-right overlay for the whole video at
about 0.8 opacity, clear of the progress bar and cards.

`wordmark-placeholder.svg` is only a placeholder for testing; do not show it in a finished video.
For a text wordmark, set `brand.wordmark_text` instead.
