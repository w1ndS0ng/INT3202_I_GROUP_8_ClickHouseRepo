import os
import re
import html
import zipfile
import docx
import xml.etree.ElementTree as ET

def generate_preview():
    doc_path = 'report/[dbms] final 5.docx'
    out_path = 'report/preview.html'
    
    doc = docx.Document(doc_path)
    body = doc.element.body
    
    # Map image relationships
    with zipfile.ZipFile(doc_path, 'r') as z:
        rels_xml = z.read('word/_rels/document.xml.rels')
        root_rels = ET.fromstring(rels_xml)
        rel_map = {}
        for elem in root_rels:
            rId = elem.attrib.get('Id')
            target = elem.attrib.get('Target')
            if 'media/' in target:
                rel_map[rId] = target.replace('media/', '')
    
    img_filenames = [
        'fig2_1.png', 'fig2_2.png', 'fig2_3.png', 'fig2_4.png',
        'fig2_5.png', 'fig2_6.png', 'fig2_7.png', 'fig2_8.png',
        'fig3_1.png', 'fig3_2.png', 'fig3_3.png',
        'fig5_1.png', 'fig5_2.png', 'fig5_3.png'
    ]
    
    # Build list of body elements in order
    elements = []
    p_idx = 0
    t_idx = 0
    img_counter = 0
    
    for child in body:
        if child.tag.endswith('p'):
            p = doc.paragraphs[p_idx]
            elements.append(('p', p, p_idx))
            p_idx += 1
        elif child.tag.endswith('tbl'):
            t = doc.tables[t_idx]
            elements.append(('tbl', t, t_idx))
            t_idx += 1
            
    print(f'Total elements: {len(elements)}, Paragraphs: {p_idx}, Tables: {t_idx}')
    
    # Identify code tables (tables containing SQL/DDL/queries)
    code_tables = {4, 6, 7, 31, 32}  # Table 5, 7, 8, 32, 33 (0-indexed)
    
    # Process elements into HTML
    html_parts = []
    toc_items = []
    
    # Track current section for ID generation
    current_chapter = 0
    
    for elem_type, elem_obj, elem_id in elements:
        if elem_type == 'p':
            p = elem_obj
            text = p.text.strip()
            
            # Check for images in paragraph
            has_image = 'blip' in p._p.xml
            if has_image:
                if img_counter < len(img_filenames):
                    img_name = img_filenames[img_counter]
                    img_counter += 1
                    html_parts.append(f'''
                    <div class="figure-container">
                        <img src="{img_name}" alt="{img_name}" class="report-img" onclick="openModal(this.src)" />
                    </div>
                    ''')
                continue
                
            if not text:
                continue
                
            # Check for Chapter heading
            if re.match(r'^CHƯƠNG\s+\d+\.', text, re.IGNORECASE):
                current_chapter += 1
                ch_id = f'chuong-{current_chapter}'
                toc_items.append((ch_id, text, 1))
                html_parts.append(f'<div class="page-break"></div>')
                html_parts.append(f'<h1 id="{ch_id}" class="chapter-title">{html.escape(text)}</h1>')
                continue
                
            # Check for Special Headings
            if text in ['TÓM TẮT BÁO CÁO (ABSTRACT)', 'DANH MỤC TỪ VIẾT TẮT', 'MỤC LỤC TỔNG QUAN', 
                         'DANH MỤC HÌNH ẢNH (14 HÌNH)', 'KẾT LUẬN CHUNG', 'TÀI LIỆU THAM KHẢO', 
                         'PHỤ LỤC A. BẢNG GIẢI THÍCH NGUỒN GỐC TỪNG HÌNH ẢNH']:
                s_id = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
                toc_items.append((s_id, text, 1))
                html_parts.append(f'<h1 id="{s_id}" class="chapter-title special-title">{html.escape(text)}</h1>')
                continue
                
            # Section headings: e.g. "1.1. Giới thiệu...", "2.3. Khóa..."
            m_sec = re.match(r'^(\d+\.\d+)\.\s+(.*)', text)
            if m_sec:
                sec_num = m_sec.group(1)
                sec_id = f'sec-{sec_num.replace(".", "-")}'
                toc_items.append((sec_id, text, 2))
                html_parts.append(f'<h2 id="{sec_id}" class="section-title">{html.escape(text)}</h2>')
                continue
                
            # Subsection headings: e.g. "1.3.1. Sáu trụ cột...", "4.4.1. Giải mã..."
            m_subsec = re.match(r'^(\d+\.\d+\.\d+)\.\s+(.*)', text)
            if m_subsec:
                subsec_num = m_subsec.group(1)
                subsec_id = f'subsec-{subsec_num.replace(".", "-")}'
                toc_items.append((subsec_id, text, 3))
                html_parts.append(f'<h3 id="{subsec_id}" class="subsection-title">{html.escape(text)}</h3>')
                continue
                
            # Figure captions
            if re.match(r'^Hình\s+\d+\.\d+\.', text):
                html_parts.append(f'<div class="figure-caption"><strong>{html.escape(text)}</strong></div>')
                continue
                
            # Table captions
            if re.match(r'^Bảng\s+\d+\.\d+\.', text):
                html_parts.append(f'<div class="table-caption"><strong>{html.escape(text)}</strong></div>')
                continue
                
            # Bullet points
            if text.startswith('•  ') or text.startswith('• '):
                bullet_content = format_runs(p)
                # Remove initial bullet mark
                bullet_content = re.sub(r'^[•\-\*]\s*', '', bullet_content).strip()
                html_parts.append(f'<div class="bullet-item"><span class="bullet-dot">•</span><div class="bullet-text">{bullet_content}</div></div>')
                continue
                
            # Numbered items (e.g. "1. Đặt page_id...", "2. Giữ mặc định...")
            m_num = re.match(r'^(\d+)\.\s+(.*)', text)
            if m_num and len(m_num.group(1)) <= 2:
                num_val = m_num.group(1)
                p_formatted = format_runs(p)
                p_formatted = re.sub(r'^\d+\.\s*', '', p_formatted)
                html_parts.append(f'<div class="bullet-item"><span class="bullet-num">{num_val}.</span><div class="bullet-text">{p_formatted}</div></div>')
                continue
                
            # Formula / Math paragraphs
            if 'N_hòa vốn' in text or 'Δ T_prep' in text:
                html_parts.append(f'<div class="math-block">$$\\begin{{aligned}} {html.escape(text)} \\end{{aligned}}$$</div>')
                continue
                
            # Regular paragraph with run formatting
            p_formatted = format_runs(p)
            html_parts.append(f'<p class="report-p">{p_formatted}</p>')
            
        elif elem_type == 'tbl':
            t = elem_obj
            # Check if this table is actually a code block
            if elem_id in code_tables:
                code_text = t.rows[0].cells[0].text.strip()
                html_parts.append(f'''
                <div class="code-container">
                    <div class="code-header">
                        <span class="code-lang">SQL / DDL</span>
                        <button class="copy-btn" onclick="copyCode(this)">Sao chép</button>
                    </div>
                    <pre><code class="language-sql">{html.escape(code_text)}</code></pre>
                </div>
                ''')
                continue
                
            # Academic table rendering
            table_html = ['<div class="table-wrapper"><table class="academic-table">']
            for r_idx, row in enumerate(t.rows):
                if r_idx == 0:
                    table_html.append('<thead><tr>')
                    for cell in row.cells:
                        table_html.append(f'<th>{html.escape(cell.text.strip())}</th>')
                    table_html.append('</tr></thead><tbody>')
                else:
                    table_html.append('<tr>')
                    for c_idx, cell in enumerate(row.cells):
                        cell_txt = cell.text.strip()
                        # Align numbers to the right
                        is_num = bool(re.match(r'^[0-9\.,\s\-\+\%–\(\)\<\>\=xX×÷\$/]+$', cell_txt)) and len(cell_txt) < 30
                        align_cls = ' class="num-cell"' if is_num else ''
                        table_html.append(f'<td{align_cls}>{html.escape(cell_txt)}</td>')
                    table_html.append('</tr>')
            table_html.append('</tbody></table></div>')
            html_parts.append('\n'.join(table_html))

    # Build Sidebar TOC
    sidebar_html = ['<div class="sidebar" id="sidebar">', '<div class="sidebar-header"><h3>MỤC LỤC BÁO CÁO</h3><span class="close-sidebar" onclick="toggleSidebar()">✕</span></div>', '<ul class="toc-list">']
    for s_id, title, level in toc_items:
        cls = f'toc-l{level}'
        # Truncate title for sidebar
        short_title = title
        if len(short_title) > 42:
            short_title = short_title[:40] + '...'
        sidebar_html.append(f'<li class="{cls}"><a href="#{s_id}">{html.escape(short_title)}</a></li>')
    sidebar_html.append('</ul></div>')

    # Full HTML Template
    full_html = f'''<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Báo cáo Nghiên cứu: Kiến trúc Lưu trữ MergeTree trong ClickHouse (INT3202_I)</title>
    <!-- MathJax for rendering LaTeX math formulas -->
    <script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
    <style>
        :root {{
            --primary: #1e3a8a;
            --primary-light: #3b82f6;
            --text-main: #1f2937;
            --text-muted: #4b5563;
            --bg-page: #f8fafc;
            --bg-card: #ffffff;
            --border-color: #e2e8f0;
        }}
        
        * {{
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 13pt;
            line-height: 1.25;
            color: var(--text-main);
            background-color: var(--bg-page);
            margin: 0;
            padding: 0;
            display: flex;
        }}
        
        /* Top Navigation Bar */
        .top-bar {{
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            height: 48px;
            background: #0f172a;
            color: #fff;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0 20px;
            z-index: 1000;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 14px;
        }}
        
        .top-bar-left {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        
        .btn-toggle {{
            background: #334155;
            border: none;
            color: #fff;
            padding: 6px 12px;
            border-radius: 4px;
            cursor: pointer;
            font-weight: 500;
        }}
        .btn-toggle:hover {{ background: #475569; }}
        
        .btn-print {{
            background: #2563eb;
            border: none;
            color: #fff;
            padding: 6px 14px;
            border-radius: 4px;
            cursor: pointer;
            font-weight: 600;
        }}
        .btn-print:hover {{ background: #1d4ed8; }}
        
        /* Sidebar Styling */
        .sidebar {{
            width: 320px;
            position: fixed;
            top: 48px;
            bottom: 0;
            left: 0;
            background: #ffffff;
            border-right: 1px solid var(--border-color);
            overflow-y: auto;
            padding: 16px;
            z-index: 900;
            box-shadow: 2px 0 10px rgba(0,0,0,0.05);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 13px;
            transition: transform 0.3s ease;
        }}
        
        .sidebar.hidden {{
            transform: translateX(-100%);
        }}
        
        .sidebar-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 2px solid var(--primary);
            padding-bottom: 8px;
            margin-bottom: 12px;
        }}
        
        .sidebar-header h3 {{
            margin: 0;
            color: var(--primary);
            font-size: 15px;
            font-weight: 700;
        }}
        
        .close-sidebar {{
            cursor: pointer;
            font-size: 16px;
            color: var(--text-muted);
        }}
        
        .toc-list {{
            list-style: none;
            padding: 0;
            margin: 0;
        }}
        
        .toc-list li {{
            margin-bottom: 6px;
            line-height: 1.3;
        }}
        
        .toc-list a {{
            color: #374151;
            text-decoration: none;
            display: block;
            padding: 4px 6px;
            border-radius: 4px;
        }}
        
        .toc-list a:hover {{
            background: #eff6ff;
            color: var(--primary-light);
        }}
        
        .toc-l1 {{ font-weight: 700; margin-top: 10px; color: var(--primary); }}
        .toc-l2 {{ padding-left: 12px; font-weight: 500; }}
        .toc-l3 {{ padding-left: 24px; color: var(--text-muted); font-size: 12px; }}
        
        /* Main Container Styling */
        .main-content {{
            flex: 1;
            margin-left: 320px;
            margin-top: 48px;
            padding: 30px 20px;
            display: flex;
            flex-direction: column;
            align-items: center;
            transition: margin-left 0.3s ease;
        }}
        
        .main-content.expanded {{
            margin-left: 0;
        }}
        
        .page-sheet {{
            background: var(--bg-card);
            width: 210mm;
            min-height: 297mm;
            padding: 20mm 20mm 20mm 30mm;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
            border-radius: 2px;
            box-sizing: border-box;
            position: relative;
            margin-bottom: 30px;
        }}
        
        /* Cover Page Styling */
        .cover-border {{
            border: 3px double #1e3a8a;
            padding: 25mm 15mm;
            min-height: 257mm;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            align-items: center;
            text-align: center;
        }}
        
        .cover-univ {{
            font-size: 15pt;
            font-weight: bold;
            color: #0f172a;
            margin: 0;
            line-height: 1.3;
        }}
        
        .cover-logo-box {{
            width: 140px;
            height: 140px;
            border-radius: 50%;
            border: 2px solid #1e3a8a;
            background: #eff6ff;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            margin: 20px 0;
            color: #1e3a8a;
            font-weight: bold;
            font-size: 11pt;
        }}
        
        .cover-report-type {{
            font-size: 16pt;
            font-weight: bold;
            color: #1e3a8a;
            margin: 15px 0 5px 0;
        }}
        
        .cover-course {{
            font-size: 18pt;
            font-weight: bold;
            color: #0f172a;
            margin-bottom: 25px;
        }}
        
        .cover-rule {{
            width: 60%;
            height: 1px;
            background: #cbd5e1;
            margin: 10px 0 20px 0;
        }}
        
        .cover-topic-title {{
            font-size: 15pt;
            font-weight: bold;
            color: #0f172a;
            line-height: 1.35;
            text-transform: uppercase;
            padding: 0 10px;
        }}
        
        .cover-info {{
            text-align: left;
            width: 85%;
            margin-top: 40px;
            font-size: 12pt;
            line-height: 1.6;
        }}
        
        .cover-date {{
            font-size: 13pt;
            font-weight: bold;
            color: #334155;
            margin-top: 30px;
        }}
        
        /* Typography */
        .chapter-title {{
            font-size: 16pt;
            font-weight: bold;
            color: #0f172a;
            text-align: center;
            text-transform: uppercase;
            margin: 35px 0 20px 0;
            border-bottom: 2px solid #e2e8f0;
            padding-bottom: 8px;
        }}
        
        .special-title {{
            margin-top: 20px;
        }}
        
        .section-title {{
            font-size: 14pt;
            font-weight: bold;
            color: #1e3a8a;
            margin: 25px 0 12px 0;
        }}
        
        .subsection-title {{
            font-size: 13pt;
            font-weight: bold;
            color: #1f2937;
            margin: 18px 0 8px 0;
        }}
        
        .report-p {{
            text-align: justify;
            text-indent: 0.8cm;
            margin: 0 0 8px 0;
            line-height: 1.25;
        }}
        
        .bullet-item {{
            display: flex;
            align-items: flex-start;
            margin: 4px 0 6px 0;
            text-align: justify;
            line-height: 1.25;
        }}
        
        .bullet-dot {{
            font-weight: bold;
            margin-right: 8px;
            margin-left: 0.5cm;
            color: #1e3a8a;
        }}
        
        .bullet-num {{
            font-weight: bold;
            margin-right: 8px;
            margin-left: 0.5cm;
            min-width: 20px;
            color: #1e3a8a;
        }}
        
        .bullet-text {{
            flex: 1;
        }}
        
        /* Tables */
        .table-wrapper {{
            width: 100%;
            overflow-x: auto;
            margin: 14px 0;
        }}
        
        .academic-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 10.5pt;
            line-height: 1.2;
            margin: 0 auto;
            border-top: 2.5px solid #0f172a;
            border-bottom: 2.5px solid #0f172a;
        }}
        
        .academic-table th {{
            border-bottom: 1.5px solid #0f172a;
            padding: 8px 6px;
            background: #f8fafc;
            text-align: left;
            font-weight: bold;
            color: #0f172a;
        }}
        
        .academic-table td {{
            padding: 6px 6px;
            border-bottom: 0.5px solid #e2e8f0;
            vertical-align: top;
        }}
        
        .academic-table tr:nth-child(even) td {{
            background-color: #fafbfd;
        }}
        
        .num-cell {{
            text-align: right !important;
            font-family: 'Consolas', monospace;
            font-size: 10pt;
        }}
        
        .table-caption {{
            font-size: 11pt;
            font-weight: bold;
            color: #0f172a;
            margin: 16px 0 6px 0;
            text-align: left;
        }}
        
        /* Figures */
        .figure-container {{
            text-align: center;
            margin: 20px 0 8px 0;
        }}
        
        .report-img {{
            max-width: 95%;
            height: auto;
            border: 1px solid #cbd5e1;
            border-radius: 4px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.06);
            cursor: pointer;
            transition: transform 0.2s ease;
        }}
        
        .report-img:hover {{
            transform: scale(1.01);
        }}
        
        .figure-caption {{
            font-size: 11pt;
            font-style: italic;
            text-align: center;
            color: #334155;
            margin-bottom: 20px;
        }}
        
        /* Code Blocks */
        .code-container {{
            background: #0f172a;
            border-radius: 6px;
            margin: 15px 0;
            overflow: hidden;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        }}
        
        .code-header {{
            background: #1e293b;
            padding: 6px 14px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            color: #94a3b8;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            font-size: 12px;
            font-weight: 600;
        }}
        
        .copy-btn {{
            background: #334155;
            border: none;
            color: #e2e8f0;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 11px;
            cursor: pointer;
        }}
        .copy-btn:hover {{ background: #475569; }}
        
        .code-container pre {{
            margin: 0;
            padding: 14px;
            overflow-x: auto;
        }}
        
        .code-container code {{
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 10.5pt;
            color: #e2e8f0;
            line-height: 1.35;
        }}
        
        /* Lightbox modal for images */
        .modal {{
            display: none;
            position: fixed;
            z-index: 2000;
            padding-top: 40px;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0,0,0,0.85);
            text-align: center;
        }}
        
        .modal-content {{
            max-width: 90%;
            max-height: 85vh;
            border-radius: 4px;
            box-shadow: 0 0 25px rgba(255,255,255,0.2);
        }}
        
        .close-modal {{
            position: absolute;
            top: 15px;
            right: 30px;
            color: #f1f1f1;
            font-size: 35px;
            font-weight: bold;
            cursor: pointer;
        }}
        
        /* Math styling */
        .math-block {{
            background: #f8fafc;
            border-left: 3px solid var(--primary);
            padding: 8px 12px;
            margin: 12px 0;
            border-radius: 0 4px 4px 0;
            overflow-x: auto;
        }}

        /* Print media query */
        @media print {{
            .top-bar, .sidebar {{ display: none !important; }}
            .main-content {{ margin: 0 !important; padding: 0 !important; }}
            .page-sheet {{
                box-shadow: none !important;
                margin: 0 !important;
                padding: 15mm 15mm 15mm 20mm !important;
                width: 100% !important;
                min-height: auto !important;
            }}
            .page-break {{ page-break-before: always; }}
            .academic-table {{ font-size: 9pt !important; }}
            .code-container {{ background: #f8fafc !important; border: 1px solid #cbd5e1; }}
            .code-container code {{ color: #0f172a !important; }}
        }}
    </style>
</head>
<body>

    <!-- TOP BAR -->
    <div class="top-bar">
        <div class="top-bar-left">
            <button class="btn-toggle" onclick="toggleSidebar()">☰ Mục lục</button>
            <span><strong>ClickHouse MergeTree Study</strong> | Báo cáo hoàn chỉnh [final 5]</span>
        </div>
        <div>
            <button class="btn-print" onclick="window.print()">🖨️ In / Xuất PDF</button>
        </div>
    </div>

    <!-- SIDEBAR NAVIGATION -->
    {sidebar_html}

    <!-- MAIN CONTENT CONTAINER -->
    <div class="main-content" id="mainContent">
        <div class="page-sheet">
            <!-- TRANG BÌA CHUẨN UET -->
            <div class="cover-border">
                <div>
                    <h2 class="cover-univ">ĐẠI HỌC QUỐC GIA HÀ NỘI<br>TRƯỜNG ĐẠI HỌC CÔNG NGHỆ</h2>
                </div>
                
                <div class="cover-logo-box">
                    <img src="uet_logo.png" alt="UET Logo" style="max-width: 120px; max-height: 120px;" onerror="this.style.display='none'" />
                    <span>LOGO UET</span>
                </div>
                
                <div>
                    <div class="cover-report-type">BÁO CÁO NGHIÊN CỨU HỌC PHẦN</div>
                    <div class="cover-course">HỆ QUẢN TRỊ CƠ SỞ DỮ LIỆU</div>
                    <div class="cover-rule"></div>
                    <div class="cover-topic-title">
                        KIẾN TRÚC LƯU TRỮ MERGETREE TRONG CLICKHOUSE: GIẢI PHẪU CƠ CHẾ, ĐỐI CHỨNG ĐA HỆ QUẢN TRỊ VÀ ỨNG DỤNG PHÂN TÍCH CLICKSTREAM THỜI GIAN THỰC
                    </div>
                </div>
                
                <div class="cover-info">
                    <strong>Lớp học phần:</strong> INT3202_I (Hệ quản trị Cơ sở dữ liệu &mdash; DBMS)<br>
                    <strong>Giảng viên hướng dẫn:</strong> Bộ môn Hệ thống Thông tin<br>
                    <strong>Nhóm thực hiện:</strong> INT3202_I_GROUP_8 (Hà &ndash; Tuấn &ndash; Tài)<br>
                    <strong>Đơn vị:</strong> Khoa Công nghệ Thông tin, Trường Đại học Công nghệ
                </div>
                
                <div class="cover-date">
                    Hà Nội, Tháng 11 / 2026
                </div>
            </div>
            
            <!-- BODY CONTENT -->
            <div style="margin-top: 40px;">
                {''.join(html_parts)}
            </div>
        </div>
    </div>

    <!-- IMAGE LIGHTBOX MODAL -->
    <div id="imageModal" class="modal" onclick="closeModal()">
        <span class="close-modal">&times;</span>
        <img class="modal-content" id="modalImg">
    </div>

    <script>
        function toggleSidebar() {{
            const sb = document.getElementById('sidebar');
            const mc = document.getElementById('mainContent');
            sb.classList.toggle('hidden');
            mc.classList.toggle('expanded');
        }}
        
        function openModal(src) {{
            const modal = document.getElementById('imageModal');
            const modalImg = document.getElementById('modalImg');
            modal.style.display = "block";
            modalImg.src = src;
        }}
        
        function closeModal() {{
            document.getElementById('imageModal').style.display = "none";
        }}
        
        function copyCode(btn) {{
            const container = btn.closest('.code-container');
            const code = container.querySelector('code').innerText;
            navigator.clipboard.writeText(code).then(() => {{
                btn.innerText = "Đã chép!";
                setTimeout(() => {{ btn.innerText = "Sao chép"; }}, 2000);
            }});
        }}
    </script>
</body>
</html>
'''
    
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(full_html)
        
    print(f'Successfully generated {out_path} ({len(full_html)} bytes)')

def format_runs(p):
    runs_html = []
    for r in p.runs:
        t = html.escape(r.text)
        if not t:
            continue
        if r.bold and r.italic:
            t = f'<strong><em>{t}</em></strong>'
        elif r.bold:
            t = f'<strong>{t}</strong>'
        elif r.italic:
            t = f'<em>{t}</em>'
            
        # Code highlights for symbols like `...`
        t = re.sub(r'`([^`]+)`', r'<code style="background:#f1f5f9; color:#0f172a; padding:1px 4px; border-radius:3px; font-family:Consolas,monospace; font-size:11pt;">\1</code>', t)
        runs_html.append(t)
    return ''.join(runs_html)

if __name__ == '__main__':
    generate_preview()
