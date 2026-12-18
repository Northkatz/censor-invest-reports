import argparse
import pathlib
import re
import sys

import pymupdf

PLACEHOLDER = "<Censored>"


def find_pd(doc):
    lines = [line for line in doc[0].get_text().splitlines() if line != ""]

    name = None
    account = None

    for i, line in enumerate(lines):
        if line.casefold() == "клиент":
            name = lines[i + 1]
            break

    for i, line in enumerate(lines):
        if line.casefold() == "счёт":
            for candidate in lines[i + 1:i + 4]:
                match = re.search(r"\d{5,}", candidate)
                if match:
                    account = match.group(0)
                    break
            if account:
                break


    return name, account

def find_targets(page, name, account):
    targets = []

    for rect in page.search_for(name):
        rect = pymupdf.Rect(rect)
        if rect.is_empty or rect.is_infinite:
            continue
        targets.append(rect)

    for word in page.get_text("words"):
        my_word = word[4]
        if my_word.startswith(account):
            rect = pymupdf.Rect(word[:4])
            if rect.is_empty or rect.is_infinite:
                continue
            targets.append(rect)
    return targets


def insert_placeholder(page, rect):
    width_at_one = pymupdf.get_text_length(PLACEHOLDER, fontname="helv", fontsize=1)
    max_by_width = (rect.width / width_at_one)
    max_by_height = rect.height
    fontsize = min(max_by_width, max_by_height)

    print(f"[*] Censored at: page {page.number} (x:{round(rect.x0, 1)}, y:{round(rect.y1, 1)})")

    page.insert_text(
        (rect.x0, rect.y1),
        PLACEHOLDER,
        fontname="helv",
        fontsize=fontsize,
        color=(0, 0, 0),
        overlay=True,
    )


def censor_pdf(input_path, output_path):
    doc = pymupdf.open(input_path)
    if not doc or len(doc) == 0:
        raise ValueError("каво чево")

    name, account = find_pd(doc)
    total = 0

    for page in doc:
        targets = find_targets(page, name, account)
        if not targets:
            continue

        for rect in targets:
            page.add_redact_annot(rect, fill=(1, 1, 1), cross_out=False)

        page.apply_redactions(images=2, graphics=1, text=0)

        for rect in targets:
            insert_placeholder(page, rect)
            total += 1

    metadata = doc.metadata or {}
    for key, value in list(metadata.items()):
        if isinstance(value, str):
            metadata[key] = value.replace(name, PLACEHOLDER).replace(account, PLACEHOLDER)
    doc.set_metadata(metadata)

    doc.save(output_path, garbage=4, deflate=True, clean=True)
    doc.close()


print("Censor Invest Reports")

parser = argparse.ArgumentParser(description="Censor personal data in investment report PDFs.")
parser.add_argument("input", help="Path of input PDF file.")
parser.add_argument("output", help="Path of output PDF file.")
args = parser.parse_args()

input_path = pathlib.Path(args.input)
output_path = pathlib.Path(args.output)

if not input_path.is_file():
    parser.error("Input file does not exist.")
if input_path.resolve() == output_path.resolve():
    parser.error("Input and output files must be different.")

try:
    censor_pdf(input_path, output_path)
except Exception as exc:
    print(f"Error: {exc}", file=sys.stderr)
    raise SystemExit(1)
