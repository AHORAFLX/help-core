#!/usr/bin/env python3
"""
jquery3-scan.py - finds the code of a Flexygo project that changes or breaks when the application
moves from jQuery 2.2.4 to jQuery 3 (Flexygo version 10.1).

Read only. It never writes to the repository nor to the database; the report is a text file and a JSON
file in the output folder.

  Project repository (code, views and the staticdata scripts of the configuration database):
      python jquery3-scan.py repo <repository folder> [--out <folder>]

  Configuration database of an installed application (no project at hand):
      python jquery3-scan.py db --server <server> --database <configuration database>
                                [--user <login>] [--webroot <wwwroot folder>] [--data-database <db>]
                                [--include-origin0] [--out <folder>]
      Windows authentication unless --user is given; the password is read from the SQLCMDPASSWORD
      environment variable, never from the command line. Needs sqlcmd on the PATH.

Categories (what to do with each one is in the jQuery 3 guide of the documentation):
  A  breaks with jQuery 3: fix it before version 10.2 (self-closed tags, before 10.1).
  A2 behaves differently with jQuery 3: check the screen where it runs.
  B  deprecated, still works in jQuery 3 and jQuery Migrate warns about it: change it when convenient.
  C  only for jQuery 4 (not this version): inventory.
  D  jQuery UI 1.12+ (Flexygo 10 ships 1.14).
  E  jquery-validation (own messages are shown as text now).
  F  Bootstrap 3.4.1 sanitizer (popovers and tooltips with html: true).
Exit code: 0 when nothing of category A is found, 1 otherwise, 2 on a usage or connection error.
"""
import argparse, base64, collections, json, os, re, shutil, subprocess, sys

VERSION = '1.0'

# key, regex, category, what Migrate does, how to fix
PATTERNS = [
    ('size()', r'\.size\(\s*\)', 'A', 'restores it and warns', '.length'),
    ('andSelf()', r'\.andSelf\(', 'A', 'restores it and warns', '.addBack()'),
    ('load/unload/error(fn)', r'\.(?:load|unload|error)\(\s*(?:function\b|\(\s*\w*\s*\)\s*=>|\w+\s*\))', 'A', 'restores it and warns', ".on('load'|'unload'|'error', fn)"),
    ('jqXHR success/error/complete', r'\.(?:success|complete)\(\s*(?:function\b|\(|\w+\s*\))', 'A', 'restores it and warns', '.done() / .fail() / .always()'),
    ("on('ready')", r'''\.on\(\s*['"]ready['"]''', 'A', 'warns; fires only if bound before the page is ready', '$(fn)'),
    ('.selector/.context', r'\)\.(?:selector|context)\b(?!\s*\()', 'A', 'nothing', 'pass the selector along yourself'),
    ('$.event.props/fixHooks', r'(?:\$|jQuery)\.event\.(?:props|fixHooks)', 'A', 'warns', 'jQuery.event.addProp'),
    ('$.browser', r'(?:\$|jQuery)\.browser\b', 'A', 'nothing (gone since 1.9)', 'feature detection'),
    ("removeAttr('checked'|'selected')", r'''\.removeAttr\(\s*['"](?:checked|selected)['"]''', 'A', 'restores it and warns', "on an <input>: .prop('checked', false); on flx-check, flx-switch or any other element: .attr('checked', null)"),
    ('<tag/> followed by HTML', None, 'A', 'Flexygo warns (Migrate alone is silent)', '<tag></tag>'),
    ('$(fn) / .ready() now asynchronous', r'(?:\$|jQuery)\(\s*(?:function\b|\(\s*\)\s*=>)|\(\s*document\s*\)\.ready\(', 'A2', 'nothing', 'check code that relied on running at once'),
    ('$.Deferred / $.when (then is asynchronous)', r'(?:\$|jQuery)\.(?:Deferred|when)\(', 'A2', 'nothing', 'check the order of .then callbacks'),
    (':visible / :hidden', None, 'A2', 'nothing', 'elements without layout box count as hidden'),
    ('removeAttr(other boolean)', r'''\.removeAttr\(\s*['"](?:disabled|readonly|required|multiple|hidden|autofocus|open)['"]''', 'B', 'warns; same result', ".prop(name, false) on native inputs"),
    ('bind/unbind/delegate/undelegate', r'''\.(?:bind|unbind)\(\s*(?:['"]|\))|\.(?:delegate|undelegate)\(''', 'B', 'warns', '.on() / .off()'),
    ('hover(fn, fn)', r'(?<![\w.])\$?\([^()]*\)\.hover\(|\.hover\(\s*(?:function\b|\(\s*\w*\s*(?::\s*\w+)?\s*\)\s*(?::\s*\w+\s*)?=>)', 'B', 'warns', ".on('mouseenter', f).on('mouseleave', g)"),
    ('deferred.pipe', r'\.pipe\(', 'B', 'warns', '.then()'),
    ('async: false', r'async\s*:\s*false', 'B', 'nothing (browser warns)', 'async request'),
    ('event shorthand', r'\.(?:click|change|submit|keyup|keydown|keypress|mouseenter|mouseleave|mouseover|mouseout|mousedown|mouseup|dblclick|resize|scroll|focus|blur)\(\s*(?:function\b|\(\s*\w*\s*(?::\s*\w+)?\s*\)\s*(?::\s*\w+\s*)?=>|\w+\s*\))', 'C', 'silenced in Flexygo', ".on('click', fn)"),
    ('$.trim/$.isArray/$.isFunction/$.isNumeric/$.type/...', r'(?:\$|jQuery)\.(?:trim|isArray|isFunction|isNumeric|type|now|isWindow|camelCase|nodeName|unique|parseJSON|proxy|holdReady)\(', 'C', 'silenced in Flexygo', 'native equivalent'),
    ('positional selector :first/:eq...', r'''['"][^'"\n]*:(?:first|last|even|odd)(?![-\w])[^'"\n]*['"]|['"][^'"\n]*:(?:eq|gt|lt)\([^'"\n]*['"]''', 'C', 'nothing', '.first() / .eq(n)'),
    ('jQuery UI dialogClass', r'dialogClass', 'D', 'Flexygo keeps $.uiBackCompat on', "classes: { 'ui-dialog': '...' }"),
    ('jQuery UI .zIndex()', r'\.zIndex\(', 'D', 'gone in 1.12', 'compute it or drop it'),
    ('jQuery UI prototype override', r'(?:\$|jQuery)\.ui\.\w+\.prototype', 'D', 'nothing', 'review against 1.14'),
    ('validation .validate()', r'(?<!this)(?<!me)\.validate\(', 'E', 'nothing', 'messages are text now'),
    ('validation $.validator', r'(?:\$|jQuery)\.validator\b', 'E', 'nothing', 'messages are text now'),
    ('Bootstrap html: true / data-html', r'''\bhtml\s*:\s*true|data-html\s*=\s*\\?["']?true''', 'F', 'nothing', 'sanitize: false only for trusted content'),
    ('Bootstrap data-loading-text', r'''data-loading-text|\.button\(\s*['"]loading''', 'F', 'nothing', 'CVE-2024-6485: set the text yourself'),
]
COMPILED = [(k, re.compile(r) if r else None, c, m, f) for k, r, c, m, f in PATTERNS]
CAT_ORDER = ['A', 'A2', 'B', 'C', 'D', 'E', 'F']

# Columns of the configuration database that hold JavaScript or HTML, by table (lower case).
JS_COLUMNS = {
    'processes': ['Code', 'JSforParams'],
    'modules': ['ScriptText', 'JSAfterLoad', 'HTMLInit', 'HTMLText', 'Header', 'Footer', 'Empty'],
    'pages': ['Script'], 'skins': ['Script'], 'interfaces': ['Script'],
    'objects_templates': ['Body', 'Header', 'Footer', 'Empty'],
    'objects_templates_groups': ['Header', 'Footer'],
    'objects_properties': ['OnChangeJsFunction', 'SearchFunction', 'AllowNewFunction', 'DirectTemplate'],
    'objects_properties_templates': ['OnChangeJsFunction', 'SearchFunction', 'AllowNewFunction', 'DirectTemplate'],
    'processes_params': ['OnChangeJsFunction', 'SearchFunction', 'AllowNewFunction', 'DirectTemplate'],
    'reports_params': ['OnChangeJsFunction', 'SearchFunction', 'AllowNewFunction', 'DirectTemplate'],
    'scheduler': ['OnClickJS', 'OnClickDayJS'],
    'tours_actions': ['EnterCode', 'LeaveCode'], 'notices': ['JavaFunction'],
    'help': ['HTMLText'], 'help_cultures': ['HTMLText'], 'structures_scripts': ['Script'],
    'modules_containers': ['TemplateHtml'], 'layouts': ['LayoutTemplate'],
}
JS_COLUMN_PATTERNS = {  # tables whose JS columns follow a naming rule
    'timelines_settings': r'^(?:On\w*Function|\w*Template)$', 'plannermodecards': r'^(?:On\w*Function|\w*Template)$',
    'plannermodesobjects': r'^\w*Template$', 'kanban_settings': r'^\w*Template$',
}

VOID = r'(?:area|base|br|col|embed|hr|img|input|link|meta|param|source|track|wbr)'
# formatting elements: an open one is reopened by the HTML parser after its parent closes
RAWTEXT = {'iframe', 'textarea', 'title', 'script', 'style', 'xmp', 'noembed', 'noframes', 'noscript'}
FORMATTING = {'a', 'b', 'big', 'code', 'em', 'font', 'i', 'nobr', 's', 'small', 'strike', 'strong', 'tt', 'u'}
SVG_CHILD = r'(?:path|circle|rect|line|polyline|polygon|ellipse|stop|use|image|feBlend|feColorMatrix|feOffset|feGaussianBlur|animate\w*)'
# a tag whose attributes may hold quoted values, closed with /> (an attribute value may not hold < or >)
SELF_CLOSED = re.compile(r'<(?!' + VOID + r'\b)(?!' + SVG_CHILD + r'\b)([a-zA-Z][\w-]*|\$\{[^}<>]+\})(?:\s+[^<>]*?)?\s*/>')
CLOSING = re.compile(r'</[a-zA-Z][\w-]*\s*>')
VISIBLE = re.compile(r':(?:visible|hidden)\b')
NOT_JQUERY_ERROR = re.compile(r'(?:console|msg|toastr|logger|log|notify|lobibox|Lobibox|swal|flexygo|context|this\.props|this|res|response|result|e|err|ex|promise|p)\s*\)?\s*\.?$')
COMMENT_START = ('//', '--', '*', '<!--', '/*', "'''")


def literal_around(text, pos):
    """The string literal (quote, start, end) that contains pos, on the same line, or None."""
    ls = text.rfind('\n', 0, pos) + 1
    le = text.find('\n', pos)
    le = len(text) if le < 0 else le
    line = text[ls:le]
    i = pos - ls
    quote = None
    start = 0
    j = 0
    while j < len(line):
        ch = line[j]
        if quote:
            if ch == '\\':
                j += 2
                continue
            if ch == quote:
                if start <= i < j:
                    return quote, ls + start, ls + j
                quote = None
        elif ch in '\'"`':
            quote, start = ch, j + 1
        j += 1
    if quote and start <= i:
        return quote, ls + start, le
    return None


def self_closed_hits(text):
    """<tag/> followed by more markup or text, also across lines, after a template's closing braces or in
    a string concatenated to it. Not affected: a single tag on its own ($('<div/>')), or one followed only
    by closing tags up to the end of the markup (<td><i/></td>), where the DOM comes out the same."""
    for m in SELF_CLOSED.finditer(text):
        before = text[max(0, m.start() - 400):m.start()].lower()
        if before.rfind('<svg') > before.rfind('</svg>'):
            continue  # inside <svg> the HTML parser honours />
        j = m.end()
        if m.group(1).lower() in RAWTEXT and text[j:].lstrip()[:1] == '<':
            yield m.start()  # <iframe/>, <textarea/>...: what follows becomes their text
            continue
        k = j
        while k < len(text) and text[k] in ' \t\r\n}':
            k += 1
        c = CLOSING.match(text, k)
        if c and m.group(1).lower() not in FORMATTING and c.group(0)[2:-1].strip().lower() != m.group(1).lower():
            continue  # the parent's close closes it too: <flx-code><flx-map/></flx-code> gives the same DOM
        while True:  # blank space, template closers ({{x|bool:<i/>}}) and closing tags
            while j < len(text) and text[j] in ' \t\r\n}':
                j += 1
            c = CLOSING.match(text, j)
            if not c:
                break
            j = c.end()
        nxt = text[j:j + 1]
        if j >= len(text):
            continue  # nothing after it but closing tags
        if nxt in ('"', "'", '`', ')', ';', ','):
            k = j + 1
            while k < len(text) and text[k] in ' \t\r\n':
                k += 1
            if text[k:k + 1] != '+':
                continue  # the literal ends there
        yield m.start()


def visible_hits(text):
    for m in VISIBLE.finditer(text):
        lit = literal_around(text, m.start())
        if not lit:
            continue
        seg = text[lit[1]:m.start()]
        if re.search(r'[{}|;=]', seg) or re.search(r'(?:overflow(?:-[xy])?|visibility|isnull)\s*$', seg, re.I):
            continue  # CSS value or a template filter, not a selector
        yield m.start()


def in_comment(text, pos):
    ls = text.rfind('\n', 0, pos) + 1
    return text[ls:pos].lstrip().startswith(COMMENT_START)


def scan_text(text):
    hits = []
    for key, rx, cat, _, _ in COMPILED:
        if key == '<tag/> followed by HTML':
            found = list(self_closed_hits(text))
        elif key == ':visible / :hidden':
            found = list(visible_hits(text))
        else:
            found = []
            for m in rx.finditer(text):
                pre = text[max(0, m.start() - 30):m.start()]
                if key in ('load/unload/error(fn)', 'jqXHR success/error/complete') and NOT_JQUERY_ERROR.search(pre):
                    continue
                if key == '.selector/.context' and re.search(r'flexygo|any|\.data\([^()]*\)$', pre + text[m.start():m.start() + 1]):
                    continue
                found.append(m.start())
        for pos in found:
            if not in_comment(text, pos):
                hits.append((key, cat, pos))
    return hits


class Report:
    def __init__(self, name):
        self.name = name
        self.hits = []
        self.notes = []
        self.counts = collections.Counter()

    def add(self, where, text, origin=None):
        lines = None
        for key, cat, pos in scan_text(text):
            if lines is None:
                lines = text.split('\n')
            n = text.count('\n', 0, pos)
            self.hits.append({'cat': cat, 'pattern': key, 'where': where, 'line': n + 1,
                              'code': lines[n].strip()[:180], 'origin': origin})

    def write(self, out, snippets=True):
        os.makedirs(out, exist_ok=True)
        base = os.path.join(out, 'jquery3-scan-' + re.sub(r'[^\w.-]+', '_', self.name))
        with open(base + '.json', 'w', encoding='utf-8') as f:
            json.dump({'tool': 'jquery3-scan', 'version': VERSION, 'name': self.name, 'counts': self.counts,
                       'notes': self.notes, 'hits': self.hits if snippets else [dict(h, code='') for h in self.hits]},
                      f, ensure_ascii=False, indent=1)
        by = collections.Counter((h['cat'], h['pattern']) for h in self.hits)
        info = {k: (c, m, f) for k, _, c, m, f in COMPILED}
        with open(base + '.txt', 'w', encoding='utf-8') as f:
            f.write('jQuery 3 scan · %s · jquery3-scan %s\n\n' % (self.name, VERSION))
            for k, v in sorted(self.counts.items()):
                f.write('scanned %-30s %d\n' % (k, v))
            for n in self.notes:
                f.write('note: %s\n' % n)
            f.write('\nSUMMARY (category · pattern · hits · what Migrate does · fix)\n')
            for cat in CAT_ORDER:
                for (c, k), v in sorted(by.items()):
                    if c == cat:
                        f.write('%-3s %-45s %5d   %s · %s\n' % (c, k, v, info[k][1], info[k][2]))
            for cat in CAT_ORDER:
                hs = [h for h in self.hits if h['cat'] == cat]
                if hs:
                    f.write('\n## %s\n' % cat)
                    for h in hs:
                        f.write('%s:%s | %s%s\n' % (h['where'], h['line'], h['pattern'], (' | ' + h['code']) if snippets else ''))
        return base


# ---------------------------------------------------------------- repository
SKIP_DIRS = re.compile(r'[\\/](?:node_modules|bin|obj|\.git|\.vs|\.vscode|docs|\.agent|\.claude|packages|TestResults)[\\/]', re.I)
CORE_COPY = re.compile(r'wwwroot[\\/](?:js[\\/](?:flexygo|plugins|views)|Scripts|mobile|maintenance)[\\/]|wwwroot[\\/]js[\\/]init\.(?:ts|js)$', re.I)
LIB_HINT = re.compile(r'[\\/](?:plugins?|libs?|vendor|thirdparty|third-party)[\\/]', re.I)
TOK = re.compile(r"N?'((?:[^']|'')*)'|NCHAR\((\d+)\)", re.S)


def is_library(path, text):
    if path.endswith('.min.js') or LIB_HINT.search(path):
        return True
    head = text[:600]
    if re.search(r'/\*!|@license|Copyright \(c\)|MIT License|Licensed under', head, re.I) and not re.search(r'ahora|flexygo', head, re.I):
        return True
    return text.count('\n') < 5 and len(text) > 5000


def staticdata_rows(text):
    i = text.find('DECLARE @DATA')
    if i < 0:
        return None
    j = text.find('MERGE INTO', i)
    seg = text[i + len('DECLARE @DATA'):(j if j > 0 else len(text))]
    s = ''.join(m.group(1).replace("''", "'") if m.group(1) is not None else chr(int(m.group(2))) for m in TOK.finditer(seg)).strip()
    k = s.rfind(']')
    try:
        return json.loads(s[:k + 1], strict=False)
    except ValueError:
        return None


def js_columns(table, columns):
    t = table.lower()
    if t.startswith('offline_'):
        return []  # the offline app has its own jQuery
    if t in JS_COLUMNS:
        return [c for c in columns if c in JS_COLUMNS[t]]
    if t in JS_COLUMN_PATTERNS:
        return [c for c in columns if re.match(JS_COLUMN_PATTERNS[t], c)]
    return []


def scan_repo(root, rep, core=False, include_origin0=False, all_columns=False):
    for d, dirs, files in os.walk(root):
        rd = os.sep + os.path.relpath(d, root) + os.sep  # the rules apply below the root, not to where it lives
        if SKIP_DIRS.search(rd) or re.search(r'[\\/]offline[\\/]', rd, re.I):
            continue
        if re.search(r'\.(?:InterfaceTest|UnitTest|Tests?)(?:[\\/]|$)', rd):
            continue
        for fn in files:
            p = os.path.join(d, fn)
            rel = os.path.relpath(p, root).replace('\\', '/')
            low = fn.lower()
            ext = low.rsplit('.', 1)[-1] if '.' in low else ''
            if ext not in ('ts', 'js', 'cshtml', 'razor', 'html', 'htm', 'sql', 'cs', 'vb') or low.endswith('.d.ts'):
                continue
            if not core and CORE_COPY.search(os.sep + rel):
                rep.counts['skipped: copy of the core'] += 1
                continue
            try:
                text = open(p, encoding='utf-8-sig', errors='replace').read()
            except OSError:
                continue
            if ext in ('ts', 'js'):
                if ext == 'js' and os.path.exists(p[:-3] + '.ts'):
                    continue  # compiled from the .ts next to it
                if re.match(r'jquery[-.\d]*(?:\.min)?\.js$', low) or 'jQuery JavaScript Library v' in text[:400]:
                    if not core:
                        rep.notes.append('own copy of jQuery: %s (the project must not ship its own jQuery)' % rel)
                    continue
                if ext == 'js' and is_library('/' + rel, text):
                    rep.counts['skipped: third-party library'] += 1
                    continue
                rep.counts['code files'] += 1
                rep.add(rel, text)
            elif ext in ('cshtml', 'razor', 'html', 'htm'):
                rep.counts['view files'] += 1
                rep.add(rel, text)
            elif ext in ('cs', 'vb'):
                if 'JSCode' in text or '$(' in text:
                    rep.counts['C#/VB files with JavaScript'] += 1
                    rep.add(rel, text)
            elif ext == 'sql':
                rl = rel.lower()
                if '/staticdata/' in '/' + rl or os.path.basename(d).lower() == 'staticdata':
                    rows = staticdata_rows(text)
                    table = low[:-4]
                    if rows is None:
                        # not a generated MERGE script (hand-written changes such as the
                        # *_origin_0_system_customizations.sql): scan the text with its $ put back
                        if ('customization' in low or table in JS_COLUMNS or table in JS_COLUMN_PATTERNS) and re.search(r'\$\(|jQuery\(|NCHAR\(36\)|/>', text):
                            rep.counts['staticdata scripts read as text'] += 1
                            rep.add(rel, text.replace("' + convert(nvarchar(max),NCHAR(36)) + N'", '$'))
                        continue
                    for row in rows:
                        if not isinstance(row, dict):
                            continue
                        origin = row.get('OriginId')
                        if origin == 0 and not include_origin0:
                            rep.counts['staticdata rows of origin 0 (core)'] += 1
                            continue
                        cols = [c for c, v in row.items() if isinstance(v, str)] if all_columns else js_columns(table, list(row.keys()))
                        keys = list(row.keys())[:2]
                        key = '/'.join(str(row.get(k)).strip().split('\n')[0][:60] for k in keys)
                        rep.counts['staticdata rows'] += 1
                        for col in cols:
                            v = row.get(col)
                            if isinstance(v, str) and len(v) > 3:
                                rep.add('%s · %s.%s · %s' % (rel, table, col, key), v, origin)
                elif re.search(r'\$\(|jQuery\(', text):
                    rep.counts['SQL files with $('] += 1
                    rep.add(rel, text)


# ---------------------------------------------------------------- database
def sqlcmd(args, query):
    exe = shutil.which('sqlcmd')
    if not exe:
        raise SystemExit('sqlcmd is not on the PATH')
    cmd = [exe, '-S', args.server, '-d', args.database, '-h', '-1', '-W', '-y', '0', '-s', '|', '-b', '-x', '-Q', 'SET NOCOUNT ON;' + query]
    cmd += ['-U', args.user] if args.user else ['-E']
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        raise SystemExit('sqlcmd failed: ' + (r.stdout + r.stderr).strip()[:400])
    return [l for l in r.stdout.splitlines() if l.strip()]


def b64(expr):
    # nvarchar -> UTF-16LE bytes -> base64: one line per value whatever the value holds
    return "CAST(N'' AS XML).value('xs:base64Binary(sql:column(\"b\"))','varchar(max)') FROM (SELECT CAST(%s AS varbinary(max)) b) x" % expr


def scan_db(args, rep):
    cols = collections.defaultdict(list)
    for line in sqlcmd(args, "SELECT TABLE_NAME + '|' + COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'dbo' ORDER BY TABLE_NAME, ORDINAL_POSITION"):
        t, c = line.split('|', 1)
        cols[t].append(c)
    pks = collections.defaultdict(list)
    for line in sqlcmd(args, "SELECT k.TABLE_NAME + '|' + k.COLUMN_NAME FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE k JOIN INFORMATION_SCHEMA.TABLE_CONSTRAINTS c ON c.CONSTRAINT_NAME = k.CONSTRAINT_NAME AND c.CONSTRAINT_TYPE = 'PRIMARY KEY' WHERE k.TABLE_SCHEMA = 'dbo' ORDER BY k.TABLE_NAME, k.ORDINAL_POSITION"):
        t, c = line.split('|', 1)
        pks[t].append(c)
    for table, columns in sorted(cols.items()):
        jc = js_columns(table, columns)
        if not jc or 'OriginId' not in columns:
            continue
        key = " + '/' + ".join('CONVERT(nvarchar(200), [%s])' % k for k in (pks.get(table) or columns[:1]))
        where = '' if args.include_origin0 else 'WHERE OriginId <> 0'
        for col in jc:
            q = ("SELECT CONVERT(varchar(10), OriginId) + '|' + (SELECT %s) + '|' + ISNULL((SELECT %s), '') FROM [%s] %s%s [%s] IS NOT NULL"
                 % (b64(key), b64('CONVERT(nvarchar(max), [%s])' % col), table, where, ' AND ' if where else 'WHERE ', col))
            for line in sqlcmd(args, q):
                origin, k, v = line.split('|', 2)
                text = base64.b64decode(v).decode('utf-16-le') if v else ''
                rep.counts['rows of %s' % table] += 1
                rep.add('%s.%s · %s' % (table, col, base64.b64decode(k).decode('utf-16-le')), text, int(origin))
    # files registered by the project
    files = sqlcmd(args, "SELECT Path FROM Plugins WHERE OriginId <> 0 AND typeId = 0 UNION SELECT FilePath FROM Interfaces_Types_JS WHERE OriginId <> 0")
    for path in files:
        rep.notes.append('registered JavaScript of the project: %s' % path)
        if args.webroot:
            p = os.path.join(args.webroot, path.lstrip('~').lstrip('/').replace('/', os.sep))
            if os.path.exists(p):
                rep.add(path, open(p, encoding='utf-8-sig', errors='replace').read())
            else:
                rep.notes.append('  not found under the web root: %s' % path)
    if args.webroot:
        custom = os.path.join(args.webroot, 'custom')
        if os.path.isdir(custom):
            sub = Report('custom')
            scan_repo(custom, sub, core=True)
            for h in sub.hits:
                h['where'] = 'custom/' + h['where']
            rep.hits += sub.hits
            rep.notes += sub.notes
    # SQL code that writes jQuery into HTML (views, procedures, functions)
    for dbname in [args.database] + ([args.data_database] if args.data_database else []):
        q = ("SELECT OBJECT_SCHEMA_NAME(object_id) + '.' + OBJECT_NAME(object_id) + '|' + (SELECT %s) FROM [%s].sys.sql_modules WHERE definition LIKE '%%$(%%' OR definition LIKE '%%jQuery(%%'"
             % (b64('CONVERT(nvarchar(max), definition)'), dbname))
        for line in sqlcmd(args, q):
            name, v = line.split('|', 1)
            rep.counts['SQL modules with $('] += 1
            rep.add('%s: %s' % (dbname, name), base64.b64decode(v).decode('utf-16-le'))


def main():
    ap = argparse.ArgumentParser(description='Finds what changes with jQuery 3 in a Flexygo project (read only).')
    sub = ap.add_subparsers(dest='mode', required=True)
    r = sub.add_parser('repo', help='scan a project repository')
    r.add_argument('root')
    r.add_argument('--core', action='store_true', help='also scan the core folders (to check Flexygo itself)')
    r.add_argument('--include-origin0', action='store_true', help='also scan staticdata rows of origin 0')
    r.add_argument('--all-columns', action='store_true', help='scan every text column of the staticdata, not only the JavaScript and HTML ones')
    d = sub.add_parser('db', help='scan the configuration database of an installed application')
    d.add_argument('--server', required=True)
    d.add_argument('--database', required=True)
    d.add_argument('--user')
    d.add_argument('--webroot', help='wwwroot folder: scans the registered files and custom/')
    d.add_argument('--data-database', help='also look for $( in the SQL code of the data database')
    d.add_argument('--include-origin0', action='store_true', help='also scan rows of origin 0 (the core)')
    for p in (r, d):
        p.add_argument('--out', default='.', help='folder for the report (default: current folder)')
        p.add_argument('--no-snippets', action='store_true', help='leave the code lines out of the report')
    args = ap.parse_args()
    if args.mode == 'repo':
        rep = Report(os.path.basename(os.path.abspath(args.root)))
        scan_repo(args.root, rep, core=args.core, include_origin0=args.include_origin0, all_columns=args.all_columns)
    else:
        rep = Report(args.database)
        scan_db(args, rep)
    base = rep.write(args.out, snippets=not args.no_snippets)
    by_cat = collections.Counter(h['cat'] for h in rep.hits)
    print('%s: %s -> %s.txt' % (rep.name, ', '.join('%s %d' % (c, by_cat[c]) for c in CAT_ORDER if by_cat[c]) or 'nothing found', base))
    return 1 if by_cat['A'] else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(2)
        raise
