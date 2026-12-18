# -*- coding: utf-8 -*-
"""
AI 调测助手 — 聊天框文件附件工具 (修复166续2)

双向文件能力的「文件层」:
  - 收: 用户上传的各种格式文件存沙箱 uploads/, extract_preview 按扩展名提取
    可控长度的文本预览 (喂给 LLM), 图片标记 image=True 走视觉模型直读,
    PDF/DOCX/XLSX 分别靠 PyMuPDF/python-docx/openpyxl 惰性解析, 缺库优雅降级。
  - 出: save_output 把 AI 产出的结果文件 (md/html/csv/docx/xlsx/json 等)
    写入沙箱 outputs/, 扩展名白名单 + 大小上限, 防任意路径写入。

安全边界: 一切文件读写都锁定在 <repo>/outputs/agent_sandbox/ 内
(自动建目录, gitignored), 外部仓库只读、不碰任何工程文件。
纯标准库 + 惰性第三方 import, 不依赖 Flask, 可单测。
"""

import os
import re

UPLOAD_MAX_BYTES = 20 * 1024 * 1024   # 单文件上传上限
OUTPUT_MAX_BYTES = 2 * 1024 * 1024    # 单文件产出上限
TEXT_PREVIEW_CHARS = 8000             # 提取给 LLM 的文本预览上限
ATTACH_VISION_CHARS = 1500            # 图片视觉判读注入上限

# 文本类扩展名 (直接抽文本)
TEXT_EXTS = frozenset({
    'txt', 'md', 'markdown', 'json', 'yaml', 'yml', 'log', 'csv', 'html', 'htm',
    'py', 'js', 'mjs', 'ts', 'vue', 'c', 'h', 'cpp', 'hpp', 'sh', 'bat', 'ps1',
    'ini', 'cfg', 'conf', 'toml', 'xml',
})
# 图片扩展名 (标记 image=True 走视觉)
IMAGE_EXTS = frozenset({'png', 'jpg', 'jpeg', 'bmp', 'gif', 'webp', 'tif', 'tiff', 'svg'})
# 产出文件扩展名白名单 (save_output / save_file / make_report)
OUTPUT_EXTS = frozenset({'md', 'html', 'csv', 'txt', 'docx', 'xlsx', 'json'})

# 文件名: 去掉路径与控制字符, 禁 .., 防穿越
_INVALID_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def _base_dir():
    here = os.path.dirname(os.path.abspath(__file__))  # src/core
    return os.path.dirname(os.path.dirname(here))      # 工程根


def sandbox_dir():
    from src.runtime_paths import data_path
    return data_path('outputs', 'agent_sandbox', legacy=os.path.join(_base_dir(), 'outputs', 'agent_sandbox'))


def uploads_dir():
    return os.path.join(sandbox_dir(), 'uploads')


def outputs_dir():
    return os.path.join(sandbox_dir(), 'outputs')


def ensure_dirs():
    for d in (uploads_dir(), outputs_dir()):
        os.makedirs(d, exist_ok=True)


def sanitize_filename(name):
    """去路径/控制字符, 保扩展名, 返回安全文件名; 非法/隐藏文件名返回 None。"""
    if not name or not isinstance(name, str):
        return None
    # Browser uploads may carry either Windows or POSIX paths, regardless of
    # the operating system running the backend.
    base = _INVALID_RE.sub('_', str(name).strip().replace('\\', '/').rsplit('/', 1)[-1].strip())
    if not base or base in ('.', '..') or base.startswith('.') or '..' in base.split(os.sep):
        return None
    return base[:120]


def ext_of(name):
    ext = os.path.splitext(str(name))[1].lstrip('.').lower()
    return ext


def kind_of(ext):
    if ext in TEXT_EXTS:
        return 'text'
    if ext in IMAGE_EXTS:
        return 'image'
    if ext == 'pdf':
        return 'pdf'
    if ext == 'docx':
        return 'docx'
    if ext == 'xlsx':
        return 'xlsx'
    return 'other'


def _cap_text(text, n=TEXT_PREVIEW_CHARS):
    if not text:
        return ''
    text = str(text).strip()
    return text if len(text) <= n else text[:n] + '\n…(截断)'


def _read_plain(path, n=TEXT_PREVIEW_CHARS):
    """多编码容错读文本文件 (UTF-8 优先, GBK/latin-1 兜底)。"""
    for enc in ('utf-8', 'gbk', 'latin-1'):
        try:
            with open(path, 'r', encoding=enc, errors='replace') as f:
                return _cap_text(f.read(n + 2000), n)
        except (UnicodeDecodeError, OSError):
            continue
    return ''


def _extract_pdf(path):
    """PyMuPDF 抽文本; 缺库时标记降级。"""
    try:
        import fitz  # type: ignore
    except ImportError:
        return '', 'PDF 已上传但本机未装 PyMuPDF, 未能提取文本'
    try:
        parts = []
        with fitz.open(path) as doc:
            for page in doc:
                parts.append(page.get_text())
        text = _cap_text('\n'.join(parts))
        return text, None
    except Exception as e:
        return '', 'PDF 解析失败: %s' % str(e)[:120]


def _extract_docx(path):
    try:
        import docx  # type: ignore
    except ImportError:
        return '', 'DOCX 已上传但本机未装 python-docx, 未能提取文本'
    try:
        d = docx.Document(path)
        parts = [p.text for p in d.paragraphs if p.text.strip()]
        for table in d.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(' | '.join(cells))
        return _cap_text('\n'.join(parts)), None
    except Exception as e:
        return '', 'DOCX 解析失败: %s' % str(e)[:120]


def _extract_xlsx(path):
    try:
        import openpyxl  # type: ignore
    except ImportError:
        return '', 'XLSX 已上传但本机未装 openpyxl, 未能提取文本'
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        parts = []
        for ws in wb.worksheets[:5]:              # 只取前 5 张工作表
            parts.append('## 工作表: %s' % (ws.title or 'sheet'))
            for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if i > 200:                        # 每表最多 200 行
                    parts.append('…(行数过多截断)')
                    break
                vals = ['' if v is None else str(v) for v in row]
                if any(vals):
                    parts.append(','.join(vals))
        wb.close()
        return _cap_text('\n'.join(parts)), None
    except Exception as e:
        return '', 'XLSX 解析失败: %s' % str(e)[:120]


def extract_preview(path):
    """按扩展名提取附件预览。返回 {kind, text, image, error}。

    text: 给 LLM 的文本预览 (已截断); image: 是否走视觉; error: 未提取说明。
    """
    ext = ext_of(os.path.basename(path))
    kind = kind_of(ext)
    if kind == 'text':
        return {'kind': 'text', 'text': _read_plain(path), 'image': False, 'error': None}
    if kind == 'image':
        return {'kind': 'image', 'text': '', 'image': True, 'error': None}
    if kind == 'pdf':
        text, err = _extract_pdf(path)
        return {'kind': 'pdf', 'text': text, 'image': False, 'error': err}
    if kind == 'docx':
        text, err = _extract_docx(path)
        return {'kind': 'docx', 'text': text, 'image': False, 'error': err}
    if kind == 'xlsx':
        text, err = _extract_xlsx(path)
        return {'kind': 'xlsx', 'text': text, 'image': False, 'error': err}
    return {'kind': 'other', 'text': '', 'image': False,
            'error': '暂不支持解析该格式 (%s), 已上传仅供你参考' % ext}


def save_output(name, data):
    """把 AI 产出文件写入沙箱 outputs/。返回绝对路径; 校验失败抛 ValueError。

    name: 文件名 (扩展名必须在白名单); data: bytes|str, 大小受 OUTPUT_MAX_BYTES 限制。
    """
    safe = sanitize_filename(name)
    if not safe:
        raise ValueError('文件名非法')
    ext = ext_of(safe)
    if ext not in OUTPUT_EXTS:
        raise ValueError('产出格式不支持: .%s (可选: %s)' % (ext, '、'.join(sorted(OUTPUT_EXTS))))
    if isinstance(data, str):
        data = data.encode('utf-8')
    if len(data) > OUTPUT_MAX_BYTES:
        raise ValueError('产出文件过大 (%d > %d 字节)' % (len(data), OUTPUT_MAX_BYTES))
    ensure_dirs()
    path = os.path.join(outputs_dir(), safe)
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)
    return path


def resolve_in_sandbox(sub_dir, filename):
    """把 (子目录, 文件名) 解析为沙箱内绝对路径; 越界返回 None。"""
    safe = sanitize_filename(filename)
    if not safe:
        return None
    d = os.path.join(sandbox_dir(), sub_dir)
    path = os.path.realpath(os.path.join(d, safe))
    root = os.path.realpath(sandbox_dir())
    if not path.startswith(root + os.sep):
        return None
    return path
