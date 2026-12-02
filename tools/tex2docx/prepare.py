# tools/tex2docx/prepare.py
"""Turn a thesis-library LaTeX document into plain LaTeX that pandoc can read.

Usage: prepare.py doc.tex doc.aux workdir

Writes into workdir:
  body.tex   the chapters, simplified for pandoc
  meta.json  cover page details read from the \\newcommand definitions
  img/*.png  every included graphic, rendered at 200 dpi
"""
import json, os, re, subprocess, sys

tex_path, aux_path, work = sys.argv[1:4]
src_dir = os.path.dirname(os.path.abspath(tex_path))
t = open(tex_path, encoding='utf8').read()
# drop comments, but not inside code listings where % is literal text
t = ''.join(p if p.startswith(r'\begin{') else re.sub(r'(?<!\\)%.*', '', p)
            for p in re.split(r'(\\begin\{(?:lstlisting|verbatim)\}.*?\\end\{(?:lstlisting|verbatim)\})', t, flags=re.S))


def group(s, i):
    """Return (content, end) of the brace group that starts at s[i] == '{'."""
    assert s[i] == '{', s[i:i + 30]
    depth = 0
    for j in range(i, len(s)):
        if s[j] == '\\':
            continue
        if s[j] == '{' and s[j - 1] != '\\':
            depth += 1
        elif s[j] == '}' and s[j - 1] != '\\':
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
    raise ValueError('unbalanced braces')


def macro(name, text=t):
    m = re.search(r'\\newcommand\{\\' + name + r'\}', text)
    return group(text, m.end())[0] if m else ''


def plain(s):
    """LaTeX fragment -> list of plain-text lines (split at \\\\)."""
    s = re.sub(r'\\begin\{tabular\}\{[^}]*\}|\\end\{tabular\}', '', s)
    s = re.sub(r'\\\\(\[[^\]]*\])?', '\n', s)
    s = re.sub(r'\\(large|Large|LARGE|huge|Huge|small|normalsize|bfseries|centering)\b\s*', '', s)
    s = re.sub(r'\\(textbf|textit|emph|texttt)\{([^{}]*)\}', r'\2', s)
    s = s.replace(r'\&', '&').replace('~', ' ').replace('{', '').replace('}', '')
    return [l.strip() for l in s.split('\n') if l.strip()]


# ---- cover page --------------------------------------------------------
title = plain(macro('thesisTitle'))
logo = ''
for f in [tex_path] + [os.path.join(src_dir, f) for f in os.listdir(src_dir) if f.endswith('.cls')]:
    m = re.search(r'\\newcommand\{\\universitylogo\}\{\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}', open(f, encoding='utf8').read())
    if m and os.path.exists(os.path.join(src_dir, m[1])):
        logo = os.path.join(src_dir, m[1])
        break
authors = plain(macro('studentName'))
meta = {
    'title': title[:1], 'subtitle': title[1:],
    'byLabel': plain(macro('byLabel')), 'authors': authors,
    'supervisorLabel': plain(macro('supervisorLabel')), 'supervisor': plain(macro('supervisorName')),
    'degreeLine': plain(macro('degreeLineALabel')),
    'university': plain(macro('universityName')), 'faculty': plain(macro('deanshipName')),
    'region': plain(macro('regionName')),
    'date': [' '.join(plain(macro('degreemonthName')) + plain(macro('degreeyearName')))],
    'author': ' '.join(plain(macro('byLabel'))).rstrip(':'),
    'logo': logo,
}
meta['date'] = [d for d in meta['date'] if d]

# ---- body --------------------------------------------------------------
start = min(i for i in (t.find(r'\printchaptertitle'), t.find(r'\chapter{')) if i >= 0)
b = t[start:t.index(r'\end{document}')]

# cross-references: use the numbers LaTeX worked out
labels = dict(re.findall(r'\\newlabel\{([^}]+)\}\{\{([^}]*)\}', open(aux_path, encoding='utf8').read()))
b = re.sub(r'\\(?:auto|c|C)?ref\{([^}]+)\}', lambda m: labels.get(m[1], '??'), b).replace('~', ' ')
b = re.sub(r'\\label\{[^}]*\}', '', b)
b = re.sub(r'\\printchaptertitle\{(.*?)\}', r'\\chapter{\1}', b)

# layout-only commands pandoc does not need
for s in [r'\begin{minipage}{\textwidth}', r'\end{minipage}', r'\medskip', r'\bigskip', r'\smallskip',
          r'\centering', r'\noindent', r'\newpage', r'\clearpage', r'\tablefont']:
    b = b.replace(s, '')

# custom column types such as \newcolumntype{L}[1]{>{\raggedright}p{#1}} -> p{}
for letter in re.findall(r'\\newcolumntype\{(\w)\}\[1\]\{[^\n]*p\{#1\}', t):
    b = re.sub(letter + r'\{([^}]*)\}', r'p{\1}', b)

# Simplify every tabular column spec.
TEXTWIDTH_CM = 15.9  # A4 with 2.54 cm margins
UNIT_CM = {'cm': 1, 'mm': 0.1, 'in': 2.54, 'pt': 2.54 / 72.27}


def simple_spec(spec):
    spec = re.sub(r'[<>]\{(?:[^{}]|\{[^{}]*\})*\}', '', spec)
    spec = re.sub(r'([pmb])\{\s*([\d.]+)\s*(cm|mm|in|pt)\s*\}',
                  lambda m: 'p{%.3f\\linewidth}' % (float(m[2]) * UNIT_CM[m[3]] / TEXTWIDTH_CM), spec)
    spec = re.sub(r'([pmb])\{\s*([\d.]*)\s*\\(?:linewidth|textwidth|columnwidth)\s*\}',
                  lambda m: 'p{%s\\linewidth}' % (m[2] or '1'), spec)
    return spec


out, pos = [], 0
for m in re.finditer(r'\\begin\{tabular\}', b):
    spec, end = group(b, m.end())
    out.append(b[pos:m.end()] + '{' + simple_spec(spec) + '}')
    pos = end
b = ''.join(out) + b[pos:]

# graphics: render TikZ \input files and regular images to PNG
os.makedirs(os.path.join(work, 'img'), exist_ok=True)
tikz_libs = '\n'.join(re.findall(r'\\usetikzlibrary\{[^}]*\}', t))


def resolve_inputs(text, base_dir):
    def repl(m):
        rel = m[1]
        cand = os.path.join(base_dir, rel if rel.endswith('.tex') else rel + '.tex')
        if not os.path.exists(cand):
            return m[0]
        content = open(cand, encoding='utf8').read()
        if r'\begin{tikzpicture}' in content:
            stem = re.sub(r'\W', '_', os.path.splitext(os.path.basename(cand))[0])
            tikz_tex = os.path.join(work, stem + '_tikz.tex')
            standalone = (
                '\\documentclass[border=4pt]{standalone}\n'
                '\\usepackage{graphicx,xcolor,tikz,amsmath,amssymb}\n'
                '\\setlength{\\textwidth}{15.9cm}\n'
                '\\renewcommand{\\ttdefault}{lmtt}\n'
                + tikz_libs + '\n\\begin{document}\n' + content + '\n\\end{document}\n'
            )
            open(tikz_tex, 'w', encoding='utf8').write(standalone)
            res = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error',
                                  '-output-directory=' + work, tikz_tex],
                                 capture_output=True, text=True)
            if res.returncode != 0:
                err = '\n'.join(l for l in res.stdout.splitlines() if l.startswith('!') or 'Error' in l)
                sys.exit(f'TikZ compile failed for {cand}:\n{err}')
            subprocess.run(['pdftoppm', '-r', '200', '-png', '-singlefile',
                            os.path.join(work, stem + '_tikz.pdf'), os.path.join(work, 'img', stem)], check=True)
            return r'\includegraphics{' + stem + '.png}'
        return resolve_inputs(content, os.path.dirname(cand))
    return re.sub(r'\\input\{([^}]+)\}', repl, text)


b = resolve_inputs(b, src_dir)


def render(path):
    if os.path.exists(os.path.join(work, 'img', path)):
        return path
    stem = re.sub(r'\W', '_', os.path.splitext(path)[0])
    full = os.path.join(src_dir, path)
    if not os.path.exists(full):
        for ext in ('.pdf', '.png', '.jpg'):
            if os.path.exists(full + ext):
                full += ext
                break
    out = os.path.join(work, 'img', stem)
    if full.lower().endswith('.pdf'):
        subprocess.run(['pdftoppm', '-r', '200', '-png', '-singlefile', full, out], check=True)
    else:
        subprocess.run(['python3', '-c', 'import shutil,sys;shutil.copy(sys.argv[1],sys.argv[2])', full, out + '.png'], check=True)
    return stem + '.png'


cap = r'(?:\\captionof\{figure\}|\\caption)\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}'
b = re.sub(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}\s*' + cap,
           lambda m: '\\begin{figure}\n\\includegraphics{%s}\n\\caption{%s}\n\\end{figure}' % (render(m[1]), m[2]), b)
b = re.sub(r'\\begin\{figure\}(\[[^\]]*\])?\s*(\\begin\{figure\})', r'\2', b)
b = re.sub(r'(\\end\{figure\})\s*\\end\{figure\}', r'\1', b)
done = set(os.listdir(os.path.join(work, 'img')))
left = [p for p in re.findall(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', b) if p not in done]
if left:
    sys.exit('figures without a caption: ' + ', '.join(left))

# pandoc's table reader drops a number that opens a cell, so guard it
b = re.sub(r'(?<=& )(?=\d)', '{}', b)
b = re.sub(r'(?m)^(?=\s*\d+ &)', '{}', b)

open(os.path.join(work, 'body.tex'), 'w', encoding='utf8').write(
    '\\documentclass{report}\n\\begin{document}\n' + b + '\\end{document}\n')
json.dump(meta, open(os.path.join(work, 'meta.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print('prepared %d figures' % b.count(r'\begin{figure}'))