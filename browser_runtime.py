"""Shared, read-only browser discovery for diagnostics and the E2E launcher."""
import glob
import os


def probe_headless_browser():
    explicit = os.environ.get("PINS_HEADLESS_CHROME", "")
    searched, candidates = [], []

    def record(path, where):
        hit = os.path.isfile(path) and os.access(path, os.X_OK)
        searched.append({"where": where, "path": path, "hit": hit})
        if hit:
            try:
                candidates.append((os.stat(path).st_mtime, path))
            except OSError:
                pass

    if explicit:
        record(explicit, "PINS_HEADLESS_CHROME")
    else:
        for relative in (".cache/puppeteer/chrome-headless-shell",
                         "Library/Caches/ms-playwright", ".cache/pins-headless-chrome"):
            root = os.path.join(os.path.expanduser("~"), relative)
            before = len(candidates)
            for depth in range(4):
                pattern = os.path.join(root, *(["*"] * depth), "chrome-headless-shell")
                for path in sorted(glob.glob(pattern)):
                    record(path, "缓存")
            searched.append({"where": "缓存目录", "path": root,
                             "hit": len(candidates) > before})
    return (max(candidates)[1] if candidates else ""), searched


if __name__ == "__main__":
    print(probe_headless_browser()[0])
