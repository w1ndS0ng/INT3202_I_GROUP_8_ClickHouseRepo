import os
import re
import html

def extract_braced_arg(text, macro_name, start_idx=0):
    """Extracts the balanced braced argument of a macro, e.g. \\caption{...}."""
    prefix = '\\' + macro_name
    idx = text.find(prefix, start_idx)
    if idx == -1:
        return "", -1, -1
    pos = idx + len(prefix)
    while pos < len(text) and text[pos] in ' \t\n\r':
        pos += 1
    if pos < len(text) and text[pos] == '[':
        opt_depth = 1
        pos += 1
        while pos < len(text) and opt_depth > 0:
            if text[pos] == '[':
                opt_depth += 1
            elif text[pos] == ']':
                opt_depth -= 1
            pos += 1
        while pos < len(text) and text[pos] in ' \t\n\r':
            pos += 1
    if pos >= len(text) or text[pos] != '{':
        return "", -1, -1
    depth = 1
    start = pos + 1
    pos += 1
    while pos < len(text) and depth > 0:
        if text[pos] == '{':
            depth += 1
        elif text[pos] == '}':
            depth -= 1
        pos += 1
    return text[start:pos-1].strip(), idx, pos

def extract_outer_tabular(table_str):
    """Accurately extracts outer tabular/tabularx args and body, tracking depth."""
    m = re.search(r'\\begin\{(tabular|tabularx)\}', table_str)
    if not m:
        return None, None
    env_name = m.group(1)
    pos = m.end()
    
    args = []
    while pos < len(table_str):
        while pos < len(table_str) and table_str[pos] in ' \t\n\r%':
            pos += 1
        if pos < len(table_str) and table_str[pos] == '[':
            close_b = table_str.find(']', pos)
            pos = close_b + 1
            continue
        if pos < len(table_str) and table_str[pos] == '{':
            depth = 1
            start = pos + 1
            pos += 1
            while pos < len(table_str) and depth > 0:
                if table_str[pos] == '{': depth += 1
                elif table_str[pos] == '}': depth -= 1
                pos += 1
            args.append(table_str[start:pos-1])
        else:
            break
            
    body_start = pos
    cur = pos
    depth = 1
    while cur < len(table_str) and depth > 0:
        if table_str[cur:cur+len(r'\begin{' + env_name)] == r'\begin{' + env_name:
            depth += 1
            cur += len(r'\begin{' + env_name)
        elif table_str[cur:cur+len(r'\end{' + env_name + '}')] == r'\end{' + env_name + '}':
            depth -= 1
            if depth == 0:
                break
            cur += len(r'\end{' + env_name + '}')
        else:
            cur += 1
            
    body = table_str[body_start:cur].strip()
    return args, body

def flatten_nested_tabulars(text):
    """Flattens any nested \\begin{tabular} inside table cells into simple text lines."""
    while True:
        m = re.search(r'\\begin\{tabular\}', text)
        if not m:
            break
        pos = m.end()
        if pos < len(text) and text[pos] == '[':
            pos = text.find(']', pos) + 1
        while pos < len(text) and text[pos] in ' \t\n':
            pos += 1
        if pos < len(text) and text[pos] == '{':
            d = 1
            pos += 1
            while pos < len(text) and d > 0:
                if text[pos] == '{': d += 1
                elif text[pos] == '}': d -= 1
                pos += 1
        inner_start = pos
        end_idx = text.find(r'\end{tabular}', inner_start)
        if end_idx == -1:
            break
        inner = text[inner_start:end_idx].strip()
        lines = [x.strip() for x in inner.split(r'\\') if x.strip()]
        rep = ' '.join(lines)
        text = text[:m.start()] + rep + text[end_idx + len(r'\end{tabular}'):]
    return text

def clean_latex_math_tokens(text):
    """Protects math tokens ($...$ and \\[...\\]) before text transformations."""
    math_tokens = []
    
    def save_disp(m):
        math_tokens.append(m.group(0))
        return f"___MATH_DISP_{len(math_tokens)-1}___"
    text = re.sub(r'\\\[(.*?)\\\]', save_disp, text, flags=re.DOTALL)
    
    def save_inline(m):
        math_tokens.append(m.group(0))
        return f"___MATH_INL_{len(math_tokens)-1}___"
    text = re.sub(r'(?<!\\)\$(.*?)\$', save_inline, text)
    
    return text, math_tokens

def restore_latex_math_tokens(text, math_tokens):
    """Restores protected math tokens for MathJax."""
    for i, tok in enumerate(math_tokens):
        disp_key = f"___MATH_DISP_{i}___"
        inl_key = f"___MATH_INL_{i}___"
        if disp_key in text:
            disp_content = tok[2:-2].strip()
            text = text.replace(disp_key, f'<div class="latex-display-math">\\[{disp_content}\\]</div>')
        if inl_key in text:
            text = text.replace(inl_key, tok)
    return text

def _unwrap_texorpdfstring(text):
    """Replaces \\texorpdfstring{tex}{pdf} with tex (supports balanced braces)."""
    while r'\texorpdfstring' in text:
        idx = text.find(r'\texorpdfstring')
        pos = idx + len(r'\texorpdfstring')
        while pos < len(text) and text[pos] in ' \t\n\r':
            pos += 1
        if pos >= len(text) or text[pos] != '{':
            break
        d = 1
        s1 = pos + 1
        pos += 1
        while pos < len(text) and d > 0:
            if text[pos] == '{':
                d += 1
            elif text[pos] == '}':
                d -= 1
            pos += 1
        first_arg = text[s1:pos-1]
        while pos < len(text) and text[pos] in ' \t\n\r':
            pos += 1
        if pos < len(text) and text[pos] == '{':
            d = 1
            pos += 1
            while pos < len(text) and d > 0:
                if text[pos] == '{':
                    d += 1
                elif text[pos] == '}':
                    d -= 1
                pos += 1
        text = text[:idx] + first_arg + text[pos:]
    return text

def format_latex_text(text, label_to_num, bibitems):
    """Transforms LaTeX formatting macros into elegant HTML."""
    if not text:
        return ""
        
    text, math_tokens = clean_latex_math_tokens(text)
    
    # Protect \url{...} before tilde & escape cleanup
    url_tokens = []
    def save_url(m):
        u = m.group(1).strip()
        url_tokens.append(f'<a href="{u}" target="_blank" class="latex-url">{u}</a>')
        return f"___URL_TOK_{len(url_tokens)-1}___"
    text = re.sub(r'\\url\{([^}]+)\}', save_url, text)
    
    # Strip \allowbreak / \allowbreak{} and unwrap \texorpdfstring BEFORE nested styling
    text = re.sub(r'\\allowbreak\s*(?:\{\})?', '', text)
    text = _unwrap_texorpdfstring(text)
    
    # Non-breaking space ~ outside URLs and math
    text = re.sub(r'(?<!\\)~', '&nbsp;', text)
    
    # Process \cite{k1, k2}
    def replace_cite(m):
        keys = [k.strip() for k in m.group(1).split(',')]
        links = []
        for k in keys:
            tag = bibitems.get(k, (k, ''))[0]
            links.append(f'<a href="#cite-{k}" class="latex-cite" title="Xem trích dẫn [{tag}]">[{tag}]</a>')
        return ', '.join(links)
    text = re.sub(r'\\cite\{([^}]+)\}', replace_cite, text)
    
    # Process \ref{label}
    def replace_ref(m):
        lbl = m.group(1).strip()
        num = label_to_num.get(lbl, lbl)
        return f'<a href="#label-{lbl}" class="latex-ref">{num}</a>'
    text = re.sub(r'\\ref\{([^}]+)\}', replace_ref, text)
    
    # Typography escapes before inline code regexes
    text = text.replace('-{}-', '--').replace('---', '&mdash;').replace('--', '&ndash;')
    text = text.replace('``', '&ldquo;').replace("''", '&rdquo;')
    text = text.replace(r'\textasciitilde', '&#126;')
    text = text.replace(r'\$', '$').replace('\\%', '%').replace('\\&', '&amp;').replace('\\_', '_').replace('\\#', '#')
    
    # Process text styling with nesting support
    for _ in range(6):
        text = re.sub(r'\\textbf\{([^{}]+)\}', r'<strong>\1</strong>', text)
        text = re.sub(r'\\textit\{([^{}]+)\}', r'<em>\1</em>', text)
        text = re.sub(r'\\texttt\{([^{}]+)\}', r'<code class="latex-inline-code">\1</code>', text)
        text = re.sub(r'\\textrm\{([^{}]+)\}', r'\1', text)
        text = re.sub(r'\\text\{([^{}]+)\}', r'\1', text)
        text = re.sub(r'\\mbox\{([^{}]+)\}', r'\1', text)
        
    # Symbols outside math mode
    text = text.replace('\\sim', '~').replace('\\times', '&times;').replace('\\rightarrow', '&rarr;')
    text = text.replace('\\Sigma', '&Sigma;').replace('\\approx', '&approx;').replace('\\Delta', '&Delta;')
    text = text.replace('\\beta', '&beta;').replace('\\alpha', '&alpha;').replace('\\cdot', '&middot;')
    text = text.replace('\\ge', '&ge;').replace('\\le', '&le;').replace('\\newline', '<br>')
    
    # Clean unwanted LaTeX structural commands from paragraphs
    text = re.sub(r'\\noindent\s*', '', text)
    text = re.sub(r'\\centering\s*', '', text)
    text = re.sub(r'\\FloatBarrier\s*', '', text)
    text = re.sub(r'\\needspace\{[^}]*\}\s*', '', text)
    text = re.sub(r'\\label\{[^}]*\}\s*', '', text)
    text = re.sub(r'\\vspace\*?\{[^}]*\}', '', text)
    text = re.sub(r'\\hspace\*?\{[^}]*\}', '', text)
    text = re.sub(r'\\rule\{[^}]*\}\{[^}]*\}', '', text)
    text = re.sub(r'\\setlength\{[^}]*\}\{[^}]*\}', '', text)
    text = re.sub(r'\\setstretch\{[^}]*\}', '', text)
    text = re.sub(r'\\phantomsection\s*', '', text)
    text = re.sub(r'\\markboth\{[^}]*\}\{[^}]*\}', '', text)
    text = re.sub(r'\\addcontentsline\{[^}]*\}\{[^}]*\}\{[^}]*\}', '', text)
    text = re.sub(r'\\(Large|large|LARGE|normalsize|small|footnotesize|bfseries|sloppy|clearpage|par|medskip|smallskip|bigskip|normalfont)\b\s*', '', text)
    text = re.sub(r'\\(itemsep|parskip)\s*[^\s\\]+\s*', '', text)
    text = re.sub(r'\\(?:begin|end)\{tcolorbox\}(?:\[[^\]]*\])?\s*', '', text)
    text = re.sub(r'\\(?:begin|end)\{center\}\s*', '', text)
    text = re.sub(r'\\arraybackslash\s*', '', text)
    text = re.sub(r'\\raggedright\s*', '', text)
    text = re.sub(r'\\raggedleft\s*', '', text)
    text = text.replace('\\\\', '<br>')
    
    # Clean redundant braces from font blocks like {<strong>TEXT</strong>}
    text = re.sub(r'\{\s*(<strong>.*?</strong>)\s*\}', r'\1', text)
    text = re.sub(r'\{\s*(<em>.*?</em>)\s*\}', r'\1', text)
    
    for ui, utok in enumerate(url_tokens):
        text = text.replace(f"___URL_TOK_{ui}___", utok)
    text = restore_latex_math_tokens(text, math_tokens)
    return text.strip()

def parse_tabular(tab_str, label_to_num, bibitems):
    """Converts a LaTeX table string into clean, academic Booktabs HTML."""
    tab_str = re.sub(r'\\resizebox\{[^}]*\}\{[^}]*\}\{%\s*', '', tab_str)
    
    args, body = extract_outer_tabular(tab_str)
    if not args or not body:
        return "<div class='latex-table-error'>[Lỗi cấu trúc bảng]</div>"
        
    col_spec = args[-1]
    body = flatten_nested_tabulars(body)
    
    clean_lines = []
    for line in body.split('\n'):
        line_s = line.strip()
        if not line_s or line_s.startswith('%'):
            continue
        clean_lines.append(line_s)
    clean_body = '\n'.join(clean_lines)
    
    clean_cols = re.findall(r'[lcrXp]|>\{[^}]*\}', col_spec)
    aligns = []
    is_bold_col = []
    curr_bold = False
    for token in clean_cols:
        if token.startswith('>'):
            if 'bfseries' in token:
                curr_bold = True
        else:
            aligns.append('left' if token in ['l', 'X', 'p'] else ('right' if token == 'r' else 'center'))
            is_bold_col.append(curr_bold)
            curr_bold = False
            
    raw_rows = clean_body.split(r'\\')
    thead_rows = []
    tbody_rows = []
    is_header = True
    
    for r in raw_rows:
        r = r.strip()
        if not r:
            continue
            
        has_addlinespace = False
        if r.startswith(r'\toprule'):
            r = r[len(r'\toprule'):].strip()
        if r.startswith(r'\midrule'):
            r = r[len(r'\midrule'):].strip()
            is_header = False
        if r.startswith(r'\bottomrule'):
            r = r[len(r'\bottomrule'):].strip()
        if r.startswith(r'\addlinespace'):
            r = r[len(r'\addlinespace'):].strip()
            has_addlinespace = True
        if r.endswith(r'\addlinespace'):
            r = r[:-len(r'\addlinespace')].strip()
            has_addlinespace = True
            
        if not r:
            continue
            
        raw_cells = re.split(r'(?<!\\)&', r)
        cells_html = []
        for idx, cell in enumerate(raw_cells):
            cell_txt = cell.strip()
            cell_fmt = format_latex_text(cell_txt, label_to_num, bibitems)
            align = aligns[idx] if idx < len(aligns) else 'left'
            bold_col = is_bold_col[idx] if idx < len(is_bold_col) else False
            
            tag = 'th' if is_header else 'td'
            classes = []
            if bold_col and not is_header:
                classes.append('latex-col-bold')
            if align != 'left':
                classes.append(f'align-{align}')
                
            class_str = f' class="{" ".join(classes)}"' if classes else ''
            style_str = f' style="text-align: {align};"'
            cells_html.append(f'<{tag}{class_str}{style_str}>{cell_fmt}</{tag}>')
            
        row_class = ' class="addlinespace"' if has_addlinespace else ''
        row_html = f'<tr{row_class}>{"".join(cells_html)}</tr>'
        if is_header:
            thead_rows.append(row_html)
        else:
            tbody_rows.append(row_html)
            
    thead_html = f'<thead>{"".join(thead_rows)}</thead>' if thead_rows else ''
    tbody_html = f'<tbody>{"".join(tbody_rows)}</tbody>'
    
    return f'''
    <div class="latex-booktabs-wrapper">
        <table class="latex-booktabs-table">
            {thead_html}
            {tbody_html}
        </table>
    </div>
    '''

def compile_latex():
    base_dir = os.path.dirname(__file__)
    tex_path = os.path.join(base_dir, 'main.tex')
    out_html = os.path.join(base_dir, 'preview.html')
    
    # Use the typeset PDF for the current report, including TikZ and tabularx.
    # The original parser below remains available for legacy TeX-only exports.
    if os.path.isfile(os.path.join(base_dir, 'main.pdf')):
        viewer = '''<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>MergeTree trong ClickHouse · Nhóm 8</title>
  <style>
    body { margin:0; display:flex; flex-direction:column; height:100vh; height:100dvh; font:1rem/1.5 system-ui,sans-serif; color:#173254 }
    header { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:.75rem; padding:.85rem 1.25rem }
    h1 { margin:0; font-size:1.05rem }
    a { color:#164e82; text-underline-offset:.2em }
    object { width:100%; flex:1; min-height:0; background:#edf1f5 }
    p { margin:1.25rem }
  </style>
</head>
<body>
  <header><h1>MergeTree trong ClickHouse · Nhóm 8</h1><a href="main.pdf">Mở PDF</a></header>
  <object data="main.pdf" type="application/pdf" aria-label="Báo cáo học phần INT3202_I">
    <p>Trình duyệt không hiển thị PDF nhúng. <a href="main.pdf">Tải báo cáo</a>.</p>
  </object>
</body>
</html>
'''
        with open(out_html, 'w', encoding='utf-8', newline='\n') as f:
            f.write(viewer)
        return

    with open(tex_path, 'r', encoding='utf-8') as f:
        tex = f.read()

    doc_match = re.search(r'\\begin\{document\}(.*?)\\end\{document\}', tex, re.DOTALL)
    body = doc_match.group(1)
    
    label_to_num = {}
    toc_items = []
    list_of_tables = []
    list_of_figures = []
    bibitems = {}
    
    # 1.1 Index Bibitems
    for bm in re.finditer(r'\\bibitem(?:\[([^\]]+)\])?\{([^}]+)\}\s*(.*?)(?=\\bibitem|\\end\{thebibliography\}|\\item\[\]|\Z)', body, re.DOTALL):
        k = bm.group(2).strip()
        tag = (bm.group(1) or k).strip()
        b_body = bm.group(3).strip()
        bibitems[k] = (tag, b_body)

    # 1.2 Index Headings, Tables, Figures with extract_braced_arg
    lines = body.split('\n')
    current_chapter = 0
    appendix_letter = None
    current_section = 0
    current_subsection = 0
    table_counts = {}
    fig_counts = {}
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith(r'\chapter{'):
            title, _, _ = extract_braced_arg(line, 'chapter')
            if 'BẢNG GIẢI THÍCH NGUỒN GỐC' in title:
                appendix_letter = 'A'
                chap_str = "PHỤ LỤC A"
                chap_id = "appendix-a"
                table_counts['A'] = 0
                fig_counts['A'] = 0
            elif 'MÃ DDL VÀ KIỂM CHỨNG MỞ RỘNG' in title:
                appendix_letter = 'B'
                chap_str = "PHỤ LỤC B"
                chap_id = "appendix-b"
                label_to_num['app:ch5_ext'] = 'Phụ lục B'
                table_counts['B'] = 0
                fig_counts['B'] = 0
            else:
                appendix_letter = None
                current_chapter += 1
                current_section = 0
                current_subsection = 0
                chap_str = f"CHƯƠNG {current_chapter}"
                chap_id = f"chap-{current_chapter}"
                table_counts[current_chapter] = 0
                fig_counts[current_chapter] = 0
            toc_items.append({'level': 1, 'num': chap_str, 'title': title, 'id': chap_id})
            i += 1
            continue
            
        if line.startswith(r'\section{'):
            title, _, _ = extract_braced_arg(line, 'section')
            current_section += 1
            current_subsection = 0
            sec_num = f"{appendix_letter or current_chapter}.{current_section}"
            sec_id = f"sec-{appendix_letter or current_chapter}-{current_section}"
            toc_items.append({'level': 2, 'num': sec_num, 'title': title, 'id': sec_id})
            i += 1
            continue
            
        if line.startswith(r'\subsection{'):
            title, _, _ = extract_braced_arg(line, 'subsection')
            current_subsection += 1
            subsec_num = f"{appendix_letter or current_chapter}.{current_section}.{current_subsection}"
            subsec_id = f"subsec-{appendix_letter or current_chapter}-{current_section}-{current_subsection}"
            toc_items.append({'level': 3, 'num': subsec_num, 'title': title, 'id': subsec_id})
            i += 1
            continue
            
        if '\\begin{table}' in line:
            t_lines = [line]
            while i + 1 < len(lines) and '\\end{table}' not in lines[i]:
                i += 1
                t_lines.append(lines[i])
            t_block = '\n'.join(t_lines)
            caption, _, _ = extract_braced_arg(t_block, 'caption')
            label, _, _ = extract_braced_arg(t_block, 'label')
            if not label:
                label = f"table-{len(list_of_tables)+1}"
                
            if current_chapter == 0 and appendix_letter is None:
                t_num = "Bảng từ viết tắt"
            elif appendix_letter is not None:
                table_counts[appendix_letter] = table_counts.get(appendix_letter, 0) + 1
                t_num = f"Bảng {appendix_letter}.{table_counts[appendix_letter]}"
            else:
                table_counts[current_chapter] = table_counts.get(current_chapter, 0) + 1
                t_num = f"Bảng {current_chapter}.{table_counts[current_chapter]}"
                
            label_to_num[label] = t_num
            if caption:
                list_of_tables.append({'num': t_num, 'caption': caption, 'label': label})
            i += 1
            continue
            
        if '\\begin{figure}' in line:
            f_lines = [line]
            while i + 1 < len(lines) and '\\end{figure}' not in lines[i]:
                i += 1
                f_lines.append(lines[i])
            f_block = '\n'.join(f_lines)
            caption, _, _ = extract_braced_arg(f_block, 'caption')
            label, _, _ = extract_braced_arg(f_block, 'label')
            if not label:
                label = f"fig-{len(list_of_figures)+1}"
                
            fig_counts[current_chapter] = fig_counts.get(current_chapter, 0) + 1
            f_num = f"Hình {current_chapter}.{fig_counts[current_chapter]}"
            label_to_num[label] = f_num
            if caption:
                list_of_figures.append({'num': f_num, 'caption': caption, 'label': label})
            i += 1
            continue
            
        i += 1

    # Content block parser
    def parse_blocks(block_text):
        res = []
        b_lines = block_text.split('\n')
        idx = 0
        while idx < len(b_lines):
            l = b_lines[idx].strip()
            if not l or l.startswith('%'):
                idx += 1
                continue
                
            # Headings
            if l.startswith(r'\chapter*{'):
                tit, _, _ = extract_braced_arg(l, 'chapter*')
                hid = "sec-intro" if "MỞ ĐẦU" in tit.upper() else "conclusion"
                res.append(f'<h1 class="latex-chapter" id="{hid}">{format_latex_text(tit, label_to_num, bibitems)}</h1>')
                idx += 1
                continue

            if l.startswith(r'\chapter{'):
                tit, _, _ = extract_braced_arg(l, 'chapter')
                if 'BẢNG GIẢI THÍCH NGUỒN GỐC' in tit:
                    res.append(f'<h1 class="latex-chapter" id="appendix-a">PHỤ LỤC A<br><span class="chapter-subtitle">{format_latex_text(tit, label_to_num, bibitems)}</span></h1>')
                elif 'MÃ DDL VÀ KIỂM CHỨNG MỞ RỘNG' in tit:
                    res.append(f'<h1 class="latex-chapter" id="appendix-b"><span id="label-app:ch5_ext"></span>PHỤ LỤC B<br><span class="chapter-subtitle">{format_latex_text(tit, label_to_num, bibitems)}</span></h1>')
                else:
                    c_num = [item['num'] for item in toc_items if item['title'] == tit and item['level'] == 1]
                    c_str = c_num[0] if c_num else "CHƯƠNG"
                    c_id = [item['id'] for item in toc_items if item['title'] == tit and item['level'] == 1]
                    cid = c_id[0] if c_id else "chap"
                    res.append(f'<h1 class="latex-chapter" id="{cid}">{c_str}<br><span class="chapter-subtitle">{format_latex_text(tit, label_to_num, bibitems)}</span></h1>')
                idx += 1
                continue
                
            if l.startswith(r'\section*{'):
                tit, _, _ = extract_braced_arg(l, 'section*')
                res.append(f'<h2 class="latex-section">{format_latex_text(tit, label_to_num, bibitems)}</h2>')
                idx += 1
                continue

            if l.startswith(r'\section{'):
                tit, _, _ = extract_braced_arg(l, 'section')
                s_id = [item['id'] for item in toc_items if item['title'] == tit and item['level'] == 2]
                sid = s_id[0] if s_id else "sec"
                s_num = [item['num'] for item in toc_items if item['title'] == tit and item['level'] == 2]
                snum = s_num[0] if s_num else ""
                res.append(f'<h2 class="latex-section" id="{sid}">{snum}. {format_latex_text(tit, label_to_num, bibitems)}</h2>')
                idx += 1
                continue
                
            if l.startswith(r'\subsection{'):
                tit, _, _ = extract_braced_arg(l, 'subsection')
                ss_id = [item['id'] for item in toc_items if item['title'] == tit and item['level'] == 3]
                ssid = ss_id[0] if ss_id else "subsec"
                ss_num = [item['num'] for item in toc_items if item['title'] == tit and item['level'] == 3]
                ssnum = ss_num[0] if ss_num else ""
                res.append(f'<h3 class="latex-subsection" id="{ssid}">{ssnum}. {format_latex_text(tit, label_to_num, bibitems)}</h3>')
                idx += 1
                continue
                
            # Table block
            if '\\begin{table}' in l:
                t_lines = [l]
                while idx + 1 < len(b_lines) and '\\end{table}' not in b_lines[idx]:
                    idx += 1
                    t_lines.append(b_lines[idx])
                t_str = '\n'.join(t_lines)
                caption, _, _ = extract_braced_arg(t_str, 'caption')
                label, _, _ = extract_braced_arg(t_str, 'label')
                t_num = label_to_num.get(label, "Bảng")
                
                table_inner = parse_tabular(t_str, label_to_num, bibitems)
                cap_fmt = format_latex_text(caption, label_to_num, bibitems)
                cap_header = f'<div class="latex-table-caption"><strong>{t_num}:</strong> {cap_fmt}</div>' if caption else ''
                res.append(f'''
                <div class="latex-table-container" id="label-{label}">
                    {cap_header}
                    {table_inner}
                </div>
                ''')
                idx += 1
                continue
                
            # Figure block
            if '\\begin{figure}' in l:
                f_lines = [l]
                while idx + 1 < len(b_lines) and '\\end{figure}' not in b_lines[idx]:
                    idx += 1
                    f_lines.append(b_lines[idx])
                f_str = '\n'.join(f_lines)
                caption, _, _ = extract_braced_arg(f_str, 'caption')
                label, _, _ = extract_braced_arg(f_str, 'label')
                img_m = re.search(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', f_str)
                
                img_file = img_m.group(1).strip() if img_m else ""
                f_num = label_to_num.get(label, "Hình")
                cap_fmt = format_latex_text(caption, label_to_num, bibitems)
                alt_plain = html.escape(re.sub(r'<[^>]+>', '', cap_fmt), quote=True)
                
                res.append(f'''
                <div class="latex-figure-container" id="label-{label}">
                    <div class="latex-figure-box">
                        <img src="{img_file}" alt="{alt_plain}" class="latex-figure-img" onclick="openLightbox(this.src)" />
                    </div>
                    <div class="latex-figure-caption"><strong>{f_num}.</strong> {cap_fmt}</div>
                </div>
                ''')
                idx += 1
                continue
                
            # Verbatim block
            if '\\begin{verbatim}' in l:
                v_lines = []
                idx += 1
                while idx < len(b_lines) and '\\end{verbatim}' not in b_lines[idx]:
                    v_lines.append(b_lines[idx])
                    idx += 1
                v_code = '\n'.join(v_lines)
                v_escaped = html.escape(v_code)
                res.append(f'''
                <div class="latex-verbatim-container">
                    <div class="latex-verbatim-header">
                        <span class="verbatim-tag">MÃ LỆNH / TRUY VẤN MINH HỌA</span>
                        <button class="btn-copy" onclick="copyVerbatim(this)">Sao chép</button>
                    </div>
                    <pre class="latex-verbatim-pre"><code>{v_escaped}</code></pre>
                </div>
                ''')
                idx += 1
                continue
                
            # Itemize block
            if '\\begin{itemize}' in l:
                item_lines = []
                idx += 1
                while idx < len(b_lines) and '\\end{itemize}' not in b_lines[idx]:
                    item_lines.append(b_lines[idx])
                    idx += 1
                it_str = '\n'.join(item_lines)
                items = re.split(r'\\item\s+', it_str)[1:]
                it_html = []
                for it in items:
                    it_fmt = format_latex_text(it.strip(), label_to_num, bibitems)
                    it_html.append(f'<li>{it_fmt}</li>')
                res.append(f'<ul class="latex-itemize">{"".join(it_html)}</ul>')
                idx += 1
                continue
                
            # Enumerate block
            if '\\begin{enumerate}' in l:
                enum_lines = []
                idx += 1
                while idx < len(b_lines) and '\\end{enumerate}' not in b_lines[idx]:
                    enum_lines.append(b_lines[idx])
                    idx += 1
                en_str = '\n'.join(enum_lines)
                items = re.split(r'\\item\s+', en_str)[1:]
                en_html = []
                for it in items:
                    it_fmt = format_latex_text(it.strip(), label_to_num, bibitems)
                    en_html.append(f'<li>{it_fmt}</li>')
                res.append(f'<ol class="latex-enumerate">{"".join(en_html)}</ol>')
                idx += 1
                continue
                
            # Skip standalone environments or formatting tags
            if any(l.startswith(cmd) for cmd in [
                '\\newpage', '\\clearpage', '\\pagenumbering', '\\pagestyle', '\\fancy', '\\renewcommand',
                '\\tableofcontents', '\\listoftables', '\\listoffigures', '\\sloppy', '\\setstretch',
                '\\setlength', '\\markboth', '\\phantomsection', '\\addcontentsline', '\\appendix',
                '\\titleformat', '\\titlespacing', '\\FloatBarrier', '\\needspace', '\\label{',
                '{\\normalfont', '\\begin{center}', '\\end{center}',
                '\\begin{flushleft}', '\\end{flushleft}', '\\begin{tcolorbox}', '\\end{tcolorbox}'
            ]):
                idx += 1
                continue
                
            # Regular paragraph
            p_lines = [l]
            while idx + 1 < len(b_lines):
                next_l = b_lines[idx+1].strip()
                if not next_l or next_l.startswith('\\begin') or next_l.startswith('\\chapter') or next_l.startswith('\\section') or next_l.startswith('\\subsection') or next_l.startswith('\\newpage') or next_l.startswith('%'):
                    break
                idx += 1
                p_lines.append(next_l)
            p_text = ' '.join(p_lines)
            
            has_noindent = '\\noindent' in p_text
            p_fmt = format_latex_text(p_text, label_to_num, bibitems)
            if p_fmt:
                p_cls = "latex-p no-indent" if has_noindent else "latex-p"
                res.append(f'<p class="{p_cls}">{p_fmt}</p>')
            idx += 1
            
        return '\n'.join(res)

    # 2.1 COVER PAGE (UET THESIS STYLE)
    cover_page_html = '''
    <div class="latex-page cover-page" id="page-cover">
        <div class="cover-tikz-border">
            <div class="cover-inner-border">
                <div class="cover-univ-title">
                    <div class="univ-line1">ĐẠI HỌC QUỐC GIA HÀ NỘI</div>
                    <div class="univ-line2">TRƯỜNG ĐẠI HỌC CÔNG NGHỆ</div>
                </div>
                
                <div class="cover-logo-wrapper">
                    <svg class="uet-crest" viewBox="0 0 160 160" width="130" height="130">
                        <defs>
                            <linearGradient id="crestGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#002b66" />
                                <stop offset="100%" stop-color="#0f52ba" />
                            </linearGradient>
                            <linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#f59e0b" />
                                <stop offset="100%" stop-color="#fbbf24" />
                            </linearGradient>
                        </defs>
                        <circle cx="80" cy="80" r="76" fill="none" stroke="url(#crestGrad)" stroke-width="3" />
                        <circle cx="80" cy="80" r="71" fill="#ffffff" stroke="url(#crestGrad)" stroke-width="1.2" stroke-dasharray="4 2" />
                        <circle cx="80" cy="80" r="58" fill="url(#crestGrad)" />
                        <path d="M48 95 C 62 88, 76 92, 80 97 C 84 92, 98 88, 112 95 L 112 70 C 98 64, 84 67, 80 72 C 76 67, 62 64, 48 70 Z" fill="#ffffff" />
                        <polygon points="80,42 84,54 96,54 86,62 90,74 80,66 70,74 74,62 64,54 76,54" fill="url(#goldGrad)" />
                        <path id="crestTextPath" d="M 22 80 A 58 58 0 1 1 138 80 A 58 58 0 1 1 22 80" fill="none" />
                        <text font-family="'Times New Roman', serif" font-size="8.5" font-weight="bold" fill="#002b66" letter-spacing="1">
                            <textPath href="#crestTextPath" startOffset="50%" text-anchor="middle">
                                ĐẠI HỌC CÔNG NGHỆ • ĐHQGHN
                            </textPath>
                        </text>
                    </svg>
                </div>
                
                <div class="cover-report-type">
                    <div class="report-type-sub">BÁO CÁO CUỐI KỲ HỌC PHẦN</div>
                    <div class="report-type-main">HỆ QUẢN TRỊ CƠ SỞ DỮ LIỆU (INT3202_I)</div>
                </div>
                
                <div class="cover-rule"></div>
                
                <div class="cover-topic-container">
                    <div class="topic-label">ĐỀ TÀI:</div>
                    <div class="topic-title">NGHIÊN CỨU MERGETREE TRONG CLICKHOUSE: ĐÁNH GIÁ TÁC ĐỘNG CỦA SORTING KEYS, INDEX GRANULARITY, BACKGROUND MERGES VÀ SO SÁNH VỚI POSTGRESQL</div>
                </div>
                
                <div class="cover-meta-box">
                    <div class="meta-row"><strong>Lớp học phần:</strong> INT3202_I (Hệ quản trị Cơ sở dữ liệu &mdash; DBMS)</div>
                    <div class="meta-row"><strong>Giảng viên hướng dẫn:</strong> TS. Nguyễn Thị Cẩm Vân</div>
                    <div class="meta-row"><strong>Nhóm 8 (INT3202_I_GROUP_8):</strong> Võ Anh Tài (24020303) &mdash; Võ Hoài Anh Tuấn (24020348) &mdash; Nguyễn Thị Ngọc Hà (24020115)</div>
                </div>
                
                <div class="cover-footer-date">
                    Hà Nội, 2026
                </div>
            </div>
        </div>
    </div>
    '''

    # 2.2 FRONT MATTER
    abs_m = re.search(r'\\addcontentsline\{toc\}\{chapter\}\{Tóm tắt\}\s*\\begin\{center\}\s*\{\\Large\\textbf\{TÓM TẮT\}\}\s*\\end\{center\}(.*?)(?=\\clearpage|\\newpage|\\phantomsection)', body, re.DOTALL)
    abstract_text = abs_m.group(1).strip() if abs_m else ""
    abstract_html = parse_blocks(abstract_text)
    
    acronym_m = re.search(r'\\addcontentsline\{toc\}\{chapter\}\{Danh mục các ký hiệu và chữ viết tắt\}\s*\\begin\{center\}\s*\{\\Large\\textbf\{DANH MỤC CÁC KÝ HIỆU VÀ CHỮ VIẾT TẮT\}\}\s*\\end\{center\}(.*?)(?=\\clearpage|\\newpage|\\listoftables)', body, re.DOTALL)
    acronym_text = acronym_m.group(1).strip() if acronym_m else ""
    acronym_html = parse_blocks(acronym_text)

    intro_start = body.find(r'\chapter*{MỞ ĐẦU}')
    chap1_start = body.find(r'\chapter{TỔNG QUAN VỀ CLICKHOUSE VÀ ĐỊNH VỊ KIẾN TRÚC}')
    intro_text = body[intro_start:chap1_start] if intro_start != -1 and chap1_start != -1 else ""
    intro_html = parse_blocks(intro_text)

    toc_html_items = []
    for item in toc_items:
        lvl = item['level']
        num = item['num']
        tit = format_latex_text(item['title'], label_to_num, bibitems)
        iid = item['id']
        cls = f"toc-item toc-lvl-{lvl}"
        toc_html_items.append(f'''
        <div class="{cls}">
            <a href="#{iid}" class="toc-link">
                <span class="toc-num">{num}</span>
                <span class="toc-text">{tit}</span>
                <span class="toc-leader"></span>
            </a>
        </div>
        ''')
    
    lot_html_items = []
    for t in list_of_tables:
        c_fmt = format_latex_text(t['caption'], label_to_num, bibitems)
        lot_html_items.append(f'''
        <div class="toc-item">
            <a href="#label-{t['label']}" class="toc-link">
                <span class="toc-num">{t['num']}:</span>
                <span class="toc-text">{c_fmt}</span>
                <span class="toc-leader"></span>
            </a>
        </div>
        ''')
        
    lof_html_items = []
    for f in list_of_figures:
        c_fmt = format_latex_text(f['caption'], label_to_num, bibitems)
        lof_html_items.append(f'''
        <div class="toc-item">
            <a href="#label-{f['label']}" class="toc-link">
                <span class="toc-num">{f['num']}:</span>
                <span class="toc-text">{c_fmt}</span>
                <span class="toc-leader"></span>
            </a>
        </div>
        ''')

    # Main Chapters Split by Chapter for Physical Page Simulation
    chapter_markers = [
        (1, r'\chapter{TỔNG QUAN VỀ CLICKHOUSE VÀ ĐỊNH VỊ KIẾN TRÚC}'),
        (2, r'\chapter{MERGETREE: TỔ CHỨC DỮ LIỆU, CHỈ MỤC THƯA VÀ CƠ CHẾ MERGE}'),
        (3, r'\chapter{THỰC NGHIỆM VÀ ĐÁNH GIÁ MERGETREE}'),
        (4, r'\chapter{ĐỐI CHIẾU MERGETREE VỚI POSTGRESQL (HEAP + B-TREE / BRIN)}'),
        (5, r'\chapter{CASE STUDY NÂNG CAO: XỬ LÝ CLICKSTREAM THỜI GIAN THỰC BẰNG MERGETREE}')
    ]
    
    chapter_html_pages = []
    bib_idx = body.find(r'\begin{thebibliography}')
    app_idx = body.find(r'\appendix')
    if app_idx == -1:
        app_idx = body.find(r'\chapter{BẢNG GIẢI THÍCH NGUỒN GỐC TỪNG HÌNH ẢNH}')
    
    for c_idx in range(len(chapter_markers)):
        c_num, c_cmd = chapter_markers[c_idx]
        start_pos = body.find(c_cmd)
        if c_idx + 1 < len(chapter_markers):
            end_pos = body.find(chapter_markers[c_idx+1][1])
        else:
            end_pos = app_idx if app_idx != -1 else bib_idx
        chap_raw = body[start_pos:end_pos]
        chap_body_html = parse_blocks(chap_raw)
        
        chapter_html_pages.append(f'''
        <!-- CHAPTER {c_num} PAGE -->
        <div class="latex-page body-page" id="chap-{c_num}">
            <div class="latex-page-header">
                <span class="header-left">Báo cáo nghiên cứu: Hệ quản trị cơ sở dữ liệu (INT3202)</span>
                <span class="header-right">Nhóm 8 (Hà &mdash; Tuấn &mdash; Tài) - 2026</span>
            </div>
            
            <div class="latex-page-content">
                {chap_body_html}
            </div>
            
            <div class="latex-page-footer">
                <span class="page-number-arabic">{c_num}</span>
            </div>
        </div>
        ''')

    # Bibliography
    bib_m = re.search(r'\\begin\{thebibliography\}\{99\}(.*?)\\end\{thebibliography\}', body, re.DOTALL)
    bib_body = bib_m.group(1).strip() if bib_m else ""
    bib_items_html = []
    raw_bib_lines = bib_body.split('\n')
    for bl in raw_bib_lines:
        bl_s = bl.strip()
        if not bl_s:
            continue
        if r'\item[]' in bl_s:
            cat_tit = re.sub(r'\\item\[\]\s*\\hspace\{[^}]*\}', '', bl_s)
            cat_fmt = format_latex_text(cat_tit, label_to_num, bibitems)
            bib_items_html.append(f'<div class="bib-category-header">{cat_fmt}</div>')
        elif bl_s.startswith(r'\bibitem'):
            bm = re.match(r'\\bibitem(?:\[([^\]]+)\])?\{([^}]+)\}\s*(.*)', bl_s)
            if bm:
                k = bm.group(2).strip()
                tag = (bm.group(1) or k).strip()
                b_rest = bm.group(3).strip()
                b_fmt = format_latex_text(b_rest, label_to_num, bibitems)
                bib_items_html.append(f'<div class="bib-item" id="cite-{k}"><span class="bib-key">[{tag}]</span> <span class="bib-body">{b_fmt}</span></div>')
                
    # Appendices A & B (stop before bibliography)
    app_text = body[app_idx:bib_idx] if app_idx != -1 and bib_idx != -1 else ""
    app_html = parse_blocks(app_text)

    # Document assembly
    pages_html = f'''
    {cover_page_html}
    
    <!-- PAGE 2: ABSTRACT & ACRONYMS -->
    <div class="latex-page" id="page-abstract">
        <div class="latex-page-header">
            <span class="header-left">Báo cáo nghiên cứu: Hệ quản trị cơ sở dữ liệu (INT3202)</span>
            <span class="header-right">Nhóm 8 (Hà &mdash; Tuấn &mdash; Tài) - 2026</span>
        </div>
        
        <h1 class="latex-front-title" id="sec-abstract">TÓM TẮT BÁO CÁO (ABSTRACT)</h1>
        <div class="latex-page-content">
            {abstract_html}
        </div>
        
        <div class="latex-divider-front"></div>
        
        <h1 class="latex-front-title" id="sec-acronyms">DANH MỤC TỪ VIẾT TẮT</h1>
        <div class="latex-page-content">
            {acronym_html}
        </div>
        
        <div class="latex-page-footer">
            <span class="page-number-roman">ii</span>
        </div>
    </div>
    
    <!-- PAGE 3: TABLE OF CONTENTS -->
    <div class="latex-page" id="page-toc">
        <div class="latex-page-header">
            <span class="header-left">Báo cáo nghiên cứu: Hệ quản trị cơ sở dữ liệu (INT3202)</span>
            <span class="header-right">Nhóm 8 (Hà &mdash; Tuấn &mdash; Tài) - 2026</span>
        </div>
        
        <h1 class="latex-front-title" id="sec-toc">MỤC LỤC</h1>
        <div class="latex-toc-container">
            {''.join(toc_html_items)}
        </div>
        
        <div class="latex-divider-front"></div>
        
        <h1 class="latex-front-title" id="sec-lot">DANH MỤC BẢNG</h1>
        <div class="latex-toc-container">
            {''.join(lot_html_items)}
        </div>
        
        <div class="latex-divider-front"></div>
        
        <h1 class="latex-front-title" id="sec-lof">DANH MỤC HÌNH</h1>
        <div class="latex-toc-container">
            {''.join(lof_html_items)}
        </div>
        
        <div class="latex-page-footer">
            <span class="page-number-roman">iii</span>
        </div>
    </div>
    
    <!-- CHAPTERS 1 TO 5 -->
    <div class="latex-page body-page" id="page-intro">
        <div class="latex-page-header">
            <span class="header-left">Báo cáo nghiên cứu: Hệ quản trị cơ sở dữ liệu (INT3202)</span>
            <span class="header-right">Nhóm 8 (Hà &mdash; Tuấn &mdash; Tài) - 2026</span>
        </div>
        <div class="latex-page-content">
            {intro_html}
        </div>
        <div class="latex-page-footer">
            <span class="page-number-arabic">Mở đầu</span>
        </div>
    </div>

    {''.join(chapter_html_pages)}
    
    <!-- REFERENCES & APPENDIX -->
    <div class="latex-page body-page" id="page-references">
        <div class="latex-page-header">
            <span class="header-left">Báo cáo nghiên cứu: Hệ quản trị cơ sở dữ liệu (INT3202)</span>
            <span class="header-right">Nhóm 8 (Hà &mdash; Tuấn &mdash; Tài) - 2026</span>
        </div>
        
        <div class="latex-page-content">
            <h1 class="latex-chapter" id="references">TÀI LIỆU THAM KHẢO</h1>
            <div class="latex-bib-container">
                {''.join(bib_items_html)}
            </div>
            
            <div class="latex-page-break"></div>
            {app_html}
        </div>
        
        <div class="latex-page-footer">
            <span class="page-number-arabic">Cuối tài liệu</span>
        </div>
    </div>
    '''

    full_html = f'''<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Báo cáo Nghiên cứu: Kiến trúc Lưu trữ MergeTree trong ClickHouse (INT3202_I)</title>
    
    <!-- MathJax 3 Configuration for pure LaTeX Math -->
    <script>
    window.MathJax = {{
      tex: {{
        inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
        displayMath: [['\\\\[', '\\\\]'], ['$$', '$$']],
        processEscapes: true
      }},
      chtml: {{
        scale: 1.05
      }}
    }};
    </script>
    <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
    
    <style>
        :root {{
            --primary-navy: #002b66;
            --accent-blue: #1e40af;
            --text-dark: #111827;
            --text-muted: #4b5563;
            --bg-viewer: #525659;
            --bg-paper: #ffffff;
            --border-rule: #000000;
        }}
        
        * {{
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Times New Roman', Times, 'Nimbus Roman No9 L', serif;
            font-size: 13pt;
            line-height: 1.25;
            color: var(--text-dark);
            background-color: var(--bg-viewer);
            margin: 0;
            padding: 0;
            -webkit-font-smoothing: antialiased;
        }}
        
        /* Top Navigation Toolbar */
        .pdf-toolbar {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            height: 44px;
            background: #2b2e31;
            color: #f3f4f6;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 16px;
            z-index: 2000;
            box-shadow: 0 2px 8px rgba(0,0,0,0.4);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 13px;
        }}
        
        .toolbar-group {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .btn-tool {{
            background: #3e4246;
            border: 1px solid #555b62;
            color: #f3f4f6;
            padding: 5px 11px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12.5px;
            font-weight: 500;
            display: flex;
            align-items: center;
            gap: 5px;
            transition: all 0.15s;
        }}
        .btn-tool:hover {{
            background: #4f545a;
            border-color: #6c737c;
        }}
        .btn-tool.active {{
            background: #1d4ed8;
            border-color: #3b82f6;
            color: #fff;
        }}
        
        .toolbar-title {{
            font-weight: 600;
            color: #e5e7eb;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            max-width: 420px;
        }}
        
        /* Sidebar */
        .pdf-sidebar {{
            width: 330px;
            position: fixed;
            top: 44px;
            bottom: 0;
            left: 0;
            background: #ffffff;
            border-right: 1px solid #d1d5db;
            overflow-y: auto;
            padding: 16px;
            z-index: 1500;
            box-shadow: 2px 0 12px rgba(0,0,0,0.15);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 12.5px;
            transform: translateX(0);
            transition: transform 0.25s ease;
        }}
        .pdf-sidebar.collapsed {{
            transform: translateX(-100%);
        }}
        
        .sidebar-title {{
            font-size: 14px;
            font-weight: bold;
            color: var(--primary-navy);
            margin-bottom: 12px;
            padding-bottom: 6px;
            border-bottom: 2px solid var(--primary-navy);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .sidebar-toc-tree {{
            display: flex;
            flex-direction: column;
            gap: 3px;
        }}
        .sidebar-node {{
            text-decoration: none;
            color: #374151;
            padding: 4px 6px;
            border-radius: 4px;
            display: block;
            line-height: 1.35;
            transition: background 0.1s;
        }}
        .sidebar-node:hover {{
            background: #eff6ff;
            color: #1d4ed8;
        }}
        .sidebar-node.lvl-1 {{
            font-weight: bold;
            color: var(--primary-navy);
            margin-top: 6px;
            border-left: 2px solid var(--primary-navy);
            padding-left: 6px;
        }}
        .sidebar-node.lvl-2 {{
            padding-left: 14px;
            font-weight: 500;
        }}
        .sidebar-node.lvl-3 {{
            padding-left: 24px;
            color: #6b7280;
            font-size: 11.5px;
        }}
        
        /* Viewport & Pages */
        .document-viewport {{
            margin-top: 44px;
            padding: 24px 0 60px 0;
            min-height: calc(100vh - 44px);
            display: flex;
            flex-direction: column;
            align-items: center;
            transition: margin-left 0.25s ease;
        }}
        .document-viewport.with-sidebar {{
            margin-left: 330px;
        }}
        
        .latex-page {{
            width: 210mm;
            min-height: 297mm;
            padding: 20mm 20mm 20mm 30mm;
            background: var(--bg-paper);
            box-shadow: 0 4px 25px rgba(0,0,0,0.3), 0 0 0 1px rgba(0,0,0,0.1);
            margin-bottom: 24px;
            position: relative;
            box-sizing: border-box;
        }}
        
        body.continuous-mode .latex-page {{
            box-shadow: 0 2px 15px rgba(0,0,0,0.25);
            margin-bottom: 0;
            min-height: auto;
        }}
        body.continuous-mode .latex-page-break {{
            height: 35px;
            border-bottom: 1px dashed #cbd5e1;
            margin-bottom: 30px;
        }}
        
        .latex-page-header {{
            display: flex;
            justify-content: space-between;
            font-size: 9pt;
            font-style: italic;
            color: #374151;
            border-bottom: 0.5pt solid var(--border-rule);
            padding-bottom: 4px;
            margin-bottom: 24pt;
        }}
        
        .latex-page-footer {{
            display: flex;
            justify-content: center;
            font-size: 10pt;
            color: #374151;
            margin-top: 28pt;
            padding-top: 8pt;
        }}
        
        /* Cover Page (UET) */
        .cover-page {{
            padding: 12mm 15mm 15mm 20mm !important;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }}
        
        .cover-tikz-border {{
            border: 2.2pt solid var(--primary-navy);
            padding: 3.5px;
            height: 100%;
            display: flex;
            flex-direction: column;
            box-sizing: border-box;
        }}
        
        .cover-inner-border {{
            border: 0.8pt solid var(--primary-navy);
            padding: 30px 25px 25px 25px;
            height: 100%;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: space-between;
            text-align: center;
            box-sizing: border-box;
        }}
        
        .cover-univ-title .univ-line1 {{
            font-size: 13pt;
            font-weight: bold;
            color: #111;
            letter-spacing: 0.5px;
        }}
        .cover-univ-title .univ-line2 {{
            font-size: 13.5pt;
            font-weight: bold;
            color: #111;
            margin-top: 4px;
            letter-spacing: 0.5px;
        }}
        
        .cover-logo-wrapper {{
            margin: 16px 0;
        }}
        
        .cover-report-type .report-type-sub {{
            font-size: 14pt;
            font-weight: bold;
            color: #111;
            margin-bottom: 4px;
        }}
        .cover-report-type .report-type-main {{
            font-size: 17pt;
            font-weight: bold;
            color: var(--primary-navy);
        }}
        
        .cover-rule {{
            width: 8cm;
            height: 0.5pt;
            background: #000;
            margin: 16px auto;
        }}
        
        .cover-topic-container {{
            margin: 10px 0;
            max-width: 90%;
        }}
        .topic-label {{
            font-size: 13pt;
            font-weight: bold;
            margin-bottom: 6px;
        }}
        .topic-title {{
            font-size: 14pt;
            font-weight: bold;
            line-height: 1.35;
            color: var(--primary-navy);
            text-transform: uppercase;
        }}
        
        .cover-meta-box {{
            width: 85%;
            margin: 20px auto 10px auto;
            text-align: left;
            font-size: 12pt;
            line-height: 1.6;
            padding-left: 20px;
        }}
        .meta-row {{
            margin-bottom: 4px;
        }}
        
        .cover-footer-date {{
            font-size: 12.5pt;
            font-weight: bold;
            color: #111;
            margin-top: 15px;
        }}
        
        /* Typography */
        .latex-chapter {{
            text-align: center;
            font-size: 15.5pt;
            font-weight: bold;
            margin-top: 24pt;
            margin-bottom: 18pt;
            text-transform: uppercase;
            color: #000;
            line-height: 1.35;
        }}
        .chapter-subtitle {{
            font-size: 14.5pt;
            display: inline-block;
            margin-top: 4px;
        }}
        
        .latex-section {{
            font-size: 13pt;
            font-weight: bold;
            margin-top: 18pt;
            margin-bottom: 8pt;
            color: #000;
            line-height: 1.3;
        }}
        
        .latex-subsection {{
            font-size: 11.5pt;
            font-weight: bold;
            margin-top: 13pt;
            margin-bottom: 6pt;
            color: #111;
            line-height: 1.3;
        }}
        
        .latex-front-title {{
            text-align: center;
            font-size: 14.5pt;
            font-weight: bold;
            margin: 20pt 0 14pt 0;
            text-transform: uppercase;
        }}
        
        .latex-p {{
            text-align: justify;
            text-justify: inter-word;
            text-indent: 0.8cm;
            margin-top: 0;
            margin-bottom: 3.5pt;
            line-height: 1.25;
        }}
        .latex-p.no-indent {{
            text-indent: 0 !important;
        }}
        
        .latex-section + .latex-p,
        .latex-subsection + .latex-p,
        .latex-chapter + .latex-p {{
            text-indent: 0;
        }}
        
        .latex-inline-code {{
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 11pt;
            color: #0f172a;
            background: #f1f5f9;
            padding: 1px 4px;
            border-radius: 2px;
            border: 1px solid #e2e8f0;
        }}
        
        .latex-cite, .latex-ref {{
            color: #003399;
            text-decoration: none;
            font-weight: normal;
            transition: all 0.15s;
        }}
        .latex-cite:hover, .latex-ref:hover {{
            color: #2563eb;
            text-decoration: underline;
        }}
        
        .latex-url {{
            color: #003399;
            word-break: break-all;
        }}
        
        /* Booktabs Tables */
        .latex-table-container {{
            margin: 16pt 0;
            width: 100%;
        }}
        
        .latex-table-caption {{
            font-size: 10pt;
            margin-bottom: 6pt;
            text-align: left;
            line-height: 1.35;
        }}
        .latex-table-caption strong {{
            font-weight: bold;
        }}
        
        .latex-booktabs-wrapper {{
            width: 100%;
            overflow-x: auto;
        }}
        
        .latex-booktabs-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 10pt;
            line-height: 1.25;
            border-top: 1.5pt solid #000000;
            border-bottom: 1.5pt solid #000000;
        }}
        
        .latex-booktabs-table th {{
            border-bottom: 0.75pt solid #000000;
            padding: 4.5pt 5.5pt;
            font-weight: bold;
            background: transparent;
            vertical-align: bottom;
        }}
        
        .latex-booktabs-table td {{
            padding: 4pt 5.5pt;
            border: none;
            vertical-align: top;
        }}
        
        .latex-booktabs-table tr.addlinespace td {{
            padding-top: 8pt;
        }}
        
        .latex-col-bold {{
            font-weight: bold;
        }}
        
        .align-right {{ text-align: right; }}
        .align-center {{ text-align: center; }}
        .align-left {{ text-align: left; }}
        
        /* Figures */
        .latex-figure-container {{
            margin: 18pt 0;
            text-align: center;
        }}
        
        .latex-figure-box {{
            display: inline-block;
            max-width: 100%;
            background: #fff;
            padding: 4px;
            border: 1px solid #e5e7eb;
            border-radius: 2px;
            box-shadow: 0 1px 4px rgba(0,0,0,0.08);
        }}
        
        .latex-figure-img {{
            max-width: 100%;
            height: auto;
            display: block;
            cursor: pointer;
            transition: transform 0.2s;
        }}
        .latex-figure-img:hover {{
            opacity: 0.95;
        }}
        
        .latex-figure-caption {{
            font-size: 10pt;
            margin-top: 7pt;
            text-align: center;
            color: #111;
            line-height: 1.35;
        }}
        
        /* Verbatim */
        .latex-verbatim-container {{
            background: #f8fafc;
            border: 1px solid #cbd5e1;
            border-left: 3.5pt solid var(--primary-navy);
            margin: 14pt 0;
            border-radius: 2px;
        }}
        
        .latex-verbatim-header {{
            background: #f1f5f9;
            border-bottom: 1px solid #e2e8f0;
            padding: 4px 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 11px;
            color: #475569;
            font-weight: 600;
        }}
        
        .btn-copy {{
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 3px;
            padding: 2px 7px;
            font-size: 11px;
            cursor: pointer;
            color: #334155;
        }}
        .btn-copy:hover {{
            background: #e2e8f0;
        }}
        
        .latex-verbatim-pre {{
            margin: 0;
            padding: 10pt 12pt;
            overflow-x: auto;
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 9.5pt;
            line-height: 1.35;
            color: #0f172a;
        }}
        
        /* Lists */
        .latex-itemize, .latex-enumerate {{
            margin: 4pt 0 8pt 0;
            padding-left: 1.2cm;
            line-height: 1.28;
        }}
        .latex-itemize li, .latex-enumerate li {{
            margin-bottom: 3pt;
            text-align: justify;
        }}
        
        /* TOC */
        .latex-toc-container {{
            margin: 12pt 0;
            font-size: 11pt;
            line-height: 1.45;
        }}
        .toc-item {{
            margin-bottom: 2pt;
        }}
        .toc-link {{
            display: flex;
            align-items: baseline;
            text-decoration: none;
            color: #111;
        }}
        .toc-link:hover {{
            color: var(--accent-blue);
        }}
        .toc-num {{
            font-weight: bold;
            margin-right: 8px;
            min-width: 60px;
        }}
        .toc-text {{
            flex-shrink: 1;
        }}
        .toc-leader {{
            flex-grow: 1;
            border-bottom: 1px dotted #9ca3af;
            margin: 0 6px;
        }}
        .toc-lvl-1 {{
            font-weight: bold;
            margin-top: 8pt;
        }}
        .toc-lvl-2 {{
            padding-left: 20px;
        }}
        .toc-lvl-3 {{
            padding-left: 40px;
            font-size: 10pt;
            color: #4b5563;
        }}
        
        .latex-divider-front {{
            height: 25px;
            border-bottom: 0.5pt solid #d1d5db;
            margin-bottom: 20px;
        }}
        
        /* Bibliography */
        .latex-bib-container {{
            margin-top: 14pt;
        }}
        .bib-category-header {{
            font-weight: bold;
            font-style: italic;
            margin-top: 16pt;
            margin-bottom: 6pt;
            color: var(--primary-navy);
            font-size: 12pt;
            border-bottom: 0.5pt solid #cbd5e1;
            padding-bottom: 3pt;
        }}
        .bib-item {{
            display: flex;
            gap: 8px;
            margin-bottom: 7pt;
            text-align: justify;
            font-size: 10.5pt;
            line-height: 1.35;
        }}
        .bib-key {{
            font-weight: bold;
            color: var(--primary-navy);
            min-width: 44px;
        }}
        .bib-body {{
            flex-grow: 1;
        }}
        .bib-item:target {{
            background: #fef08a;
            padding: 2px 4px;
            border-radius: 2px;
            transition: background 0.5s;
        }}
        
        /* Lightbox */
        .modal {{
            display: none;
            position: fixed;
            z-index: 3000;
            padding-top: 50px;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            overflow: auto;
            background-color: rgba(0,0,0,0.85);
        }}
        .modal-content {{
            margin: auto;
            display: block;
            max-width: 92%;
            max-height: 90vh;
            border-radius: 4px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.5);
        }}
        .close-modal {{
            position: absolute;
            top: 15px;
            right: 35px;
            color: #f1f1f1;
            font-size: 35px;
            font-weight: bold;
            cursor: pointer;
        }}
        
        /* Print */
        @media print {{
            @page {{
                size: A4;
                margin: 20mm 20mm 20mm 30mm;
            }}
            body {{
                background: #ffffff !important;
                font-size: 12pt;
            }}
            .pdf-toolbar, .pdf-sidebar, .btn-copy {{
                display: none !important;
            }}
            .document-viewport {{
                margin: 0 !important;
                padding: 0 !important;
            }}
            .latex-page {{
                width: 100% !important;
                min-height: auto !important;
                padding: 0 !important;
                box-shadow: none !important;
                margin-bottom: 0 !important;
                page-break-after: always;
            }}
            .latex-page-break {{
                page-break-before: always;
            }}
            .latex-table-container, .latex-figure-container {{
                page-break-inside: avoid;
            }}
        }}
    </style>
</head>
<body>

    <!-- TOP TOOLBAR -->
    <div class="pdf-toolbar">
        <div class="toolbar-group">
            <button class="btn-tool" onclick="toggleSidebar()" title="Bật/Tắt Mục Lục (Sidebar)">
                <span>☰</span> <strong>Mục lục</strong>
            </button>
            <div class="toolbar-title">Báo cáo: Kiến trúc MergeTree ClickHouse (INT3202_I)</div>
        </div>
        
        <div class="toolbar-group">
            <button class="btn-tool active" id="btnPageMode" onclick="setViewMode('paged')">📄 Khổ A4 (Trang in)</button>
            <button class="btn-tool" id="btnContinuousMode" onclick="setViewMode('continuous')">📜 Cuộn liên tục</button>
            <button class="btn-tool" onclick="zoomDoc(-0.1)" title="Thu nhỏ">🔍-</button>
            <button class="btn-tool" onclick="zoomDoc(0.1)" title="Phóng to">🔍+</button>
            <button class="btn-tool" onclick="resetZoom()" title="Đặt lại kích thước">100%</button>
            <button class="btn-tool" style="background:#1e40af; border-color:#3b82f6;" onclick="window.print()" title="In ra giấy hoặc lưu PDF">🖨️ In / Xuất PDF</button>
        </div>
    </div>

    <!-- SIDEBAR -->
    <div class="pdf-sidebar" id="pdfSidebar">
        <div class="sidebar-title">
            <span>MỤC LỤC BÁO CÁO</span>
            <span style="cursor:pointer;" onclick="toggleSidebar()">&times;</span>
        </div>
        <div class="sidebar-toc-tree">
            <a href="#page-cover" class="sidebar-node lvl-1">Trang bìa báo cáo (UET)</a>
            <a href="#sec-abstract" class="sidebar-node lvl-1">Tóm tắt báo cáo (Abstract)</a>
            <a href="#sec-acronyms" class="sidebar-node lvl-1">Danh mục từ viết tắt</a>
            <a href="#sec-toc" class="sidebar-node lvl-1">Mục lục tổng quan</a>
            <a href="#sec-lot" class="sidebar-node lvl-1">Danh mục bảng ({len(list_of_tables)} bảng)</a>
            <a href="#sec-lof" class="sidebar-node lvl-1">Danh mục hình ({len(list_of_figures)} hình)</a>
            <a href="#sec-intro" class="sidebar-node lvl-1">Mở đầu</a>
            
            {''.join([f'<a href="#{item["id"]}" class="sidebar-node lvl-{item["level"]}">{item["num"]} {format_latex_text(item["title"], label_to_num, bibitems)}</a>' for item in toc_items])}
            
            <a href="#references" class="sidebar-node lvl-1">Tài liệu tham khảo ({len(bibitems)} mục)</a>
        </div>
    </div>

    <!-- MAIN VIEWPORT -->
    <div class="document-viewport with-sidebar" id="docViewport">
        <div id="zoomWrapper" style="transform-origin: top center; transition: transform 0.15s ease;">
            {pages_html}
        </div>
    </div>

    <!-- IMAGE LIGHTBOX MODAL -->
    <div id="imageModal" class="modal" onclick="closeLightbox()">
        <span class="close-modal">&times;</span>
        <img class="modal-content" id="modalImg">
    </div>

    <script>
        let currentZoom = 1.0;
        
        function toggleSidebar() {{
            const sb = document.getElementById('pdfSidebar');
            const vp = document.getElementById('docViewport');
            sb.classList.toggle('collapsed');
            vp.classList.toggle('with-sidebar');
        }}
        
        function setViewMode(mode) {{
            const btnPage = document.getElementById('btnPageMode');
            const btnCont = document.getElementById('btnContinuousMode');
            if (mode === 'continuous') {{
                document.body.classList.add('continuous-mode');
                btnCont.classList.add('active');
                btnPage.classList.remove('active');
            }} else {{
                document.body.classList.remove('continuous-mode');
                btnPage.classList.add('active');
                btnCont.classList.remove('active');
            }}
        }}
        
        function zoomDoc(delta) {{
            currentZoom = Math.max(0.6, Math.min(2.0, currentZoom + delta));
            document.getElementById('zoomWrapper').style.transform = `scale(${{currentZoom}})`;
        }}
        
        function resetZoom() {{
            currentZoom = 1.0;
            document.getElementById('zoomWrapper').style.transform = `scale(1.0)`;
        }}
        
        function openLightbox(src) {{
            const modal = document.getElementById('imageModal');
            const modalImg = document.getElementById('modalImg');
            modal.style.display = "block";
            modalImg.src = src;
        }}
        
        function closeLightbox() {{
            document.getElementById('imageModal').style.display = "none";
        }}
        
        function copyVerbatim(btn) {{
            const container = btn.closest('.latex-verbatim-container');
            const code = container.querySelector('code').innerText;
            navigator.clipboard.writeText(code).then(() => {{
                btn.innerText = "Đã chép!";
                setTimeout(() => {{ btn.innerText = "Sao chép"; }}, 2000);
            }});
        }}
    </script>
</body>
</html>'''

    with open(out_html, 'w', encoding='utf-8') as f:
        f.write(full_html)
        
    print(f"Compilation finished! Successfully generated {out_html} ({len(full_html)} bytes).")

if __name__ == '__main__':
    compile_latex()
