"""Assemble the independently deployable static sW1TE site from the public allowlist."""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
import shutil
import sys
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from open_service_agents.public_site_preview import ROOT, ROUTES


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for attr in ("href", "src"):
            url = values.get(attr)
            if not url:
                continue
            parsed = urlsplit(url)
            if parsed.scheme not in ("", "https", "mailto") or (not parsed.scheme and parsed.netloc):
                raise ValueError(f"Unsupported link scheme on {tag}")
            if not parsed.scheme and parsed.path:
                self.paths.add(unquote(parsed.path))


def build(output):
    output = output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use a new or empty release directory.")
    names = set(ROUTES.values()) | {"_headers"}
    if output == ROOT or ROOT in output.parents:
        raise ValueError("Keep the release directory outside the public source.")
    for name in names:
        source = ROOT / name
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Missing or linked release asset: {name}")
        if source.suffix == ".html":
            parser = Links()
            parser.feed(source.read_text(encoding="utf-8-sig"))
            for path in parser.paths:
                if path not in ROUTES:
                    raise ValueError(f"Broken public link in {name}: {path}")
    headers = []
    for line in (ROOT / "_headers").read_text(encoding="utf-8").splitlines()[1:]:
        key, value = line.strip().split(":", 1)
        headers.append({"key": key, "value": value.strip()})
    required = {"Content-Security-Policy", "X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy"}
    if not required <= {entry["key"] for entry in headers}:
        raise ValueError("Required security header missing.")
    config = {
        "framework": None,
        "cleanUrls": True,
        "installCommand": "",
        "buildCommand": "",
        "outputDirectory": ".",
        "headers": [{"source": "/(.*)", "headers": headers}],
    }
    output.mkdir(parents=True, exist_ok=True)
    for name in sorted(names):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    (output / "vercel.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return len(names)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    count = build(parser.parse_args().output)
    print(f"Production package ready: {count} static files and Vercel configuration.")

