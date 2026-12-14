#!/usr/bin/env python3
"""Fix placeholder AWS_CLOUDFRONT_URL in .env and broken image URLs in DB."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ENV = Path("/srv/amakund/amakund-backend/.env")
REAL_CF = "https://d2rf3h0ky83brx.cloudfront.net"
FAKE = "dxxxxxxxxxxxxx.cloudfront.net"
REAL = "d2rf3h0ky83brx.cloudfront.net"

if ENV.exists():
    text = ENV.read_text()
    new = re.sub(r"^AWS_CLOUDFRONT_URL=.*$", f"AWS_CLOUDFRONT_URL={REAL_CF}", text, flags=re.M)
    if new != text:
        ENV.write_text(new)
        print("Updated .env AWS_CLOUDFRONT_URL")

sql = f"""
UPDATE banner_slides SET image_url = replace(image_url, '{FAKE}', '{REAL}') WHERE image_url LIKE '%{FAKE}%';
UPDATE categories SET image_url = replace(image_url, '{FAKE}', '{REAL}') WHERE image_url LIKE '%{FAKE}%';
UPDATE product_images SET url = replace(url, '{FAKE}', '{REAL}') WHERE url LIKE '%{FAKE}%';
UPDATE product_variant_options SET image_url = replace(image_url, '{FAKE}', '{REAL}') WHERE image_url LIKE '%{FAKE}%';
"""
subprocess.run(
    ["sudo", "-u", "postgres", "psql", "-d", "amakund", "-v", "ON_ERROR_STOP=1", "-c", sql],
    check=True,
)
print("DB URLs patched")