#!/usr/bin/env bash
# Converts a thesis-library LaTeX document (Phase 1, Phase 2, ...) into a Word file.
#
# Usage:   tools/tex2docx/tex2docx.sh path/to/Document.tex [output.docx]
# Example: tools/tex2docx/tex2docx.sh docs/Phase2/Phase2.tex docs/Phase2/Phase2_Group102.docx
#
# Needs: pdflatex (TeX Live), pdftoppm (poppler), pandoc, node + npm, python3.
# The first run installs the "docx" npm package into ~/.cache/tex2docx.
# After opening the result in Word, accept "update fields" (or press Ctrl+A, F9)
# to fill in the table of contents and the lists of tables and figures.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  sed -n '2,10p' "$0"; exit 1
fi

abspath() { python3 -c 'import os,sys;print(os.path.abspath(sys.argv[1]))' "$1"; }
HERE=$(cd "$(dirname "$0")" && pwd)
TEX=$(abspath "$1")
DIR=$(dirname "$TEX")
NAME=$(basename "$TEX" .tex)
OUT=$(abspath "${2:-$DIR/$NAME.docx}")

for tool in pdflatex pdftoppm pandoc node npm python3; do
  command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done

CACHE=${TEX2DOCX_CACHE:-$HOME/.cache/tex2docx}
if [[ ! -d "$CACHE/node_modules/docx" ]]; then
  echo "Installing the docx npm package into $CACHE ..."
  mkdir -p "$CACHE"
  npm --prefix "$CACHE" install docx@9 --no-audit --no-fund >/dev/null
fi

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

echo "Compiling $NAME.tex ..."
for pass in 1 2; do
  (cd "$DIR" && pdflatex -interaction=nonstopmode -halt-on-error -output-directory="$W" "$NAME.tex" >/dev/null) || {
    echo "pdflatex failed; last errors:" >&2; grep -A3 '^!' "$W/$NAME.log" >&2 | head -20; exit 1; }
done

python3 "$HERE/prepare.py" "$TEX" "$W/$NAME.aux" "$W"
pandoc "$W/body.tex" -f latex -t json --top-level-division=chapter -o "$W/doc.json"
NODE_PATH="$CACHE/node_modules" node "$HERE/build.js" "$W/doc.json" "$W/meta.json" "$W/img" "$OUT"

# On macOS with Word installed, let Word fill in the contents and lists.
if [[ "$(uname)" == Darwin && -d "/Applications/Microsoft Word.app" ]]; then
  C=~/Library/Containers/com.microsoft.Word/Data/Documents/tex2docx
  mkdir -p "$C"; cp -f "$OUT" "$C/in.docx"; rm -f "$C/out.docx"
  osascript <<A && cp -f "$C/out.docx" "$OUT" && echo "Fields updated by Word."
tell application "Microsoft Word"
  set d to open file name "$C/in.docx"
  update fields (text object of d)
  update fields (text object of d)
  save as d file name "$C/out.docx" file format format document
  close active document saving no
end tell
A
fi
