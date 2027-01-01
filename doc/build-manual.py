#!/usr/bin/env python3
"""Build the SciDAVis handbook as one HTML page (index.html) plus its pictures.

    python doc/build-manual.py <output folder>      (dist.sh calls it for dist/manual)

The sources in this folder are partly LaTeX (introduction, using) and partly DocBook XML
(everything else, with the entities of commands.tex). No external tools are needed, only
Python; the result is what Help > Manual opens.
"""
import html
import html.entities
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "manual"))

CHAPTERS = [("introduction", "latex"), ("using", "latex"), ("analysis", "docbook"),
            ("scripting", "docbook"), ("reference", "docbook"), ("toolbars", "docbook"),
            ("dialogs", "docbook"), ("appendix", "docbook"), ("faq", "docbook")]


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- DocBook entities

ENT = {"appname": "SciDAVis", "kappname": "SciDAVis", "version": read("version.tex").strip(),
       "kappdownload": "https://sourceforge.net/projects/scidavis/",
       "kappsourcedev": "https://github.com/highperformancecoder/scidavis",
       "homepage": "https://sourceforge.net/projects/scidavis/",
       "gitpage": "https://github.com/highperformancecoder/scidavis",
       "pic-dir": "pics/", "file-ext": "sciprj", "python-rc": "scidavisrc.py",
       "python-pref": "sci", "ion": "Ion Vasilief", "roger": "Roger Gadiou",
       "tilman": "Tilman Hoener zu Siederdissen", "knut": "Knut Franke",
       "fellype": "Fellype do Nascimento", "russell": "Russell Standish",
       "dimitry": "Dmitriy Pozitron", "arun": "Arun Narayanankutty", "gbm": "Miquel Garriga",
       "alxpl": "Alexander Ploumistos",
       "ymin": "<emphasis>Y<subscript>min</subscript></emphasis>",
       "ymax": "<emphasis>Y<subscript>max</subscript></emphasis>",
       "ymean": "<emphasis>Y<subscript>mean</subscript></emphasis>",
       "xmin": "<emphasis>X<subscript>min</subscript></emphasis>",
       "xmax": "<emphasis>X<subscript>max</subscript></emphasis>",
       "xmean": "<emphasis>X<subscript>mean</subscript></emphasis>",
       "xml": "<acronym>XML</acronym>", "xslt": "<acronym>XSLT</acronym>",
       "html": "<acronym>HTML</acronym>", "css": "<acronym>CSS</acronym>"}
for m in re.finditer(r"<!ENTITY\s+([\w.-]+)\s+(\"[^\"]*\"|'[^']*')\s*>", read("commands.tex")):
    ENT[m.group(1)] = m.group(2)[1:-1]
for m in re.finditer(r"%\s*<!ENTITY\s+([\w.-]+)\s+(\"[^\"]*\"|'[^']*')\s*>", read("scidavis.tex")):
    ENT.setdefault(m.group(1), m.group(2)[1:-1])
KEEP = {"lt", "gt", "amp", "quot", "apos"}


def expand_entities(s):
    for _ in range(6):
        def one(m):
            n = m.group(1)
            if n in KEEP or n.startswith("#"):
                return m.group(0)
            if n in ENT:
                return ENT[n]
            if n in html.entities.name2codepoint:
                return chr(html.entities.name2codepoint[n])
            return ""
        t = re.sub(r"&([\w.#-]+);", one, s)
        if t == s:
            break
        s = t
    return s


# ---------------------------------------------------------------- DocBook -> HTML

INLINE = {"command": "b", "literal": "code", "code": "code", "filename": "code", "varname": "code",
          "function": "code", "classname": "code", "keyword": "code", "userinput": "code",
          "computeroutput": "code", "keycap": "kbd", "keycode": "kbd", "emphasis": "em",
          "subscript": "sub", "superscript": "sup", "acronym": "abbr", "lineannotation": "i"}
BLOCK = {"para": "p", "itemizedlist": "ul", "orderedlist": "ol", "variablelist": "dl",
         "programlisting": "pre", "screen": "pre", "qandaset": "div", "qandaentry": "div",
         "question": "div", "answer": "div", "sidebar": "div", "informalexample": "div",
         "example": "div", "equation": "div", "informalequation": "div", "inlineequation": "span",
         "table": "table", "informaltable": "table", "thead": "thead", "tbody": "tbody",
         "row": "tr", "entry": "td", "tgroup": "", "colspec": ""}
TITLES = {}      # id -> title text, for xref
IDS = set()


def text_of(e):
    return "".join(e.itertext()).strip()


def collect_titles(root):
    for e in root.iter():
        i = e.get("id")
        if i:
            IDS.add(i)
            t = e.find("title")
            if t is not None:
                TITLES[i] = text_of(t)


def esc(s):
    return html.escape(s or "", quote=False)


def conv_children(e, ctx):
    out = [esc(e.text)]
    for c in e:
        out.append(conv(c, ctx))
        out.append(esc(c.tail))
    return "".join(out)


def img(ref, alt="", cls=""):
    ref = ref.strip()
    if not os.path.splitext(ref)[1]:
        ref += ".png"
    return '<img src="%s" alt="%s"%s onerror="this.style.display=\'none\'">' % (
        html.escape(ref), html.escape(alt), ' class="%s"' % cls if cls else "")


def conv(e, ctx):
    t = e.tag
    a = ' id="%s"' % e.get("id") if e.get("id") else ""
    if t in ("indexterm", "titleabbrev", "keywordset", "textobject", "primary", "secondary", "tertiary"):
        return ""
    if t == "title":
        return ""                      # written by the section itself
    if t in ("chapter", "sect1", "sect2", "sect3", "sect4", "section", "appendix"):
        level = {"chapter": 2, "appendix": 2, "sect1": 3, "section": 3, "sect2": 4, "sect3": 5,
                 "sect4": 6}[t]
        ti = e.find("title")
        h = "<h%d%s>%s</h%d>" % (level, a, conv_children(ti, ctx) if ti is not None else "", level)
        return "<div class=\"%s\">%s%s</div>" % (t, h, conv_children(e, ctx))
    if t == "listitem" and ctx.get("parent") == "variablelist":
        return "<dd>%s</dd>" % conv_children(e, ctx)
    if t == "listitem":
        return "<li%s>%s</li>" % (a, conv_children(e, ctx))
    if t == "varlistentry":
        c2 = dict(ctx, parent="variablelist")
        return "".join(conv(c, c2) for c in e)
    if t == "term":
        return "<dt%s>%s</dt>" % (a, conv_children(e, ctx))
    if t in ("itemizedlist", "orderedlist", "variablelist"):
        c2 = dict(ctx, parent=t)
        tag = BLOCK[t]
        return "<%s%s>%s</%s>" % (tag, a, "".join(conv(c, c2) + esc(c.tail) for c in e), tag)
    if t in ("programlisting", "screen"):
        return "<pre%s>%s</pre>" % (a, esc("".join(e.itertext())))
    if t == "link":
        return '<a href="#%s">%s</a>' % (e.get("linkend", ""), conv_children(e, ctx))
    if t == "ulink":
        return '<a href="%s">%s</a>' % (html.escape(e.get("url", "")), conv_children(e, ctx))
    if t == "email":
        return '<a href="mailto:%s">%s</a>' % (text_of(e), esc(text_of(e)))
    if t == "xref":
        i = e.get("linkend", "")
        return '<a href="#%s">%s</a>' % (i, esc(TITLES.get(i, i)))
    if t == "imagedata":
        return img(e.get("fileref", ""))
    if t == "graphic":
        return img(e.get("fileref", ""))
    if t in ("imageobject",):
        return conv_children(e, ctx)
    if t == "inlinemediaobject":
        return '<span class="icon">%s</span>' % conv_children(e, ctx)
    if t in ("mediaobject",):
        cap = ""
        for c in e.iter("caption"):
            cap = "<figcaption>%s</figcaption>" % conv_children(c, ctx)
        return "<figure%s>%s%s</figure>" % (a, conv_children(e, ctx), cap)
    if t in ("figure", "informalfigure"):
        ti = e.find("title")
        cap = "<figcaption>%s</figcaption>" % conv_children(ti, ctx) if ti is not None else ""
        return "<figure%s>%s%s</figure>" % (a, conv_children(e, ctx), cap)
    if t == "caption":
        return ""
    if t in ("table", "informaltable"):
        ti = e.find("title")
        cap = "<caption>%s</caption>" % conv_children(ti, ctx) if ti is not None else ""
        return "<table%s>%s%s</table>" % (a, cap, conv_children(e, ctx))
    if t == "tgroup":
        return conv_children(e, ctx)
    if t == "colspec":
        return ""
    if t == "thead":
        rows = conv_children(e, ctx).replace("<td", "<th").replace("</td>", "</th>")
        return "<thead>%s</thead>" % rows
    if t in ("tbody", "row"):
        return "<%s>%s</%s>" % (BLOCK[t], conv_children(e, ctx), BLOCK[t])
    if t == "entry":
        span = ' colspan="%s"' % e.get("spanname") if False else ""
        return "<td%s>%s</td>" % (span, conv_children(e, ctx))
    if t in INLINE:
        tag = INLINE[t]
        return "<%s%s>%s</%s>" % (tag, a, conv_children(e, ctx), tag)
    if t in ("question", "answer", "qandaentry", "qandaset", "sidebar", "informalexample", "example",
             "equation", "informalequation"):
        return '<div class="%s"%s>%s</div>' % (t, a, conv_children(e, ctx))
    if t == "para":
        return "<p%s>%s</p>" % (a, conv_children(e, ctx))
    return conv_children(e, ctx)          # unknown: keep the content


def docbook_chapter(name):
    src = expand_entities(read(name + ".tex"))
    src = re.sub(r"<\?[^>]*\?>", "", src)
    root = ET.fromstring("<chapter id=\"%s\">%s</chapter>" % ("ch-" + name, src))
    collect_titles(root)
    return root


# ---------------------------------------------------------------- LaTeX -> HTML

def tex_inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\\htmlref\{((?:[^{}]|\{[^{}]*\})*)\}\{([^{}]*)\}", lambda m: '<a href="#%s">%s</a>' % (m.group(2), m.group(1)), s)
    s = re.sub(r"\\htmladdnormallink\{((?:[^{}]|\{[^{}]*\})*)\}\{([^{}]*)\}", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\\htmref\{((?:[^{}]|\{[^{}]*\})*)\}\{([^{}]*)\}", lambda m: '<a href="#%s">%s</a>' % (m.group(2), m.group(1)), s)
    s = re.sub(r"\\icon\{([^{}]*)\}", lambda m: '<span class="icon">%s</span>' % img("icons/" + m.group(1)), s)
    s = re.sub(r"\\label\{([^{}]*)\}", r'<a id="\1"></a>', s)
    s = re.sub(r"\\(?:ref|index)\{[^{}]*\}", "", s)
    s = re.sub(r"\\verb(.)(.*?)\1", lambda m: "<code>%s</code>" % m.group(2), s)
    for _ in range(3):
        s = re.sub(r"\{\\(?:em|it)\s+([^{}]*)\}", r"<em>\1</em>", s)
        s = re.sub(r"\{\\bf\s+([^{}]*)\}", r"<b>\1</b>", s)
        s = re.sub(r"\{\\tt\s+([^{}]*)\}", r"<code>\1</code>", s)
        s = re.sub(r"\\(?:emph|textit)\{([^{}]*)\}", r"<em>\1</em>", s)
        s = re.sub(r"\\textbf\{([^{}]*)\}", r"<b>\1</b>", s)
        s = re.sub(r"\\(?:texttt)\{([^{}]*)\}", r"<code>\1</code>", s)
    s = re.sub(r"\\SciD[aA][vV]is\s*(\{\})?", "SciDAVis", s)
    s = s.replace("\\rightarrow", "&rarr;").replace("\\ldots", "...").replace("\\times", "&times;")
    s = s.replace("\\theta", "&theta;").replace("\\cos", "cos").replace("\\sin", "sin")
    s = s.replace("``", "&ldquo;").replace("''", "&rdquo;").replace("---", "&mdash;").replace("--", "&ndash;")
    s = re.sub(r"\$([^$]*)\$", r"<i>\1</i>", s)
    s = re.sub(r"\\[%&_#]", lambda m: m.group(0)[1], s)
    s = re.sub(r"\\(?:\\|,|;|!| )", " ", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(\{[^{}]*\})?", "", s)
    return s.replace("{", "").replace("}", "")


def latex_chapter(name):
    t = read(name + ".tex")
    t = re.sub(r"(?m)(?<!\\)%.*$", "", t)
    out, cid = [], "ch-" + name
    lines = t.split("\n")
    buf, verb, pending = [], False, []

    def flush():
        if buf:
            txt = " ".join(buf).strip()
            if txt:
                out.append("<p>%s</p>" % tex_inline(txt))
            buf.clear()

    stack = []   # open list tags
    fig = None
    for ln in lines:
        s = ln.strip()
        if verb:
            if s.startswith("\\end{verbatim}"):
                out.append("<pre>%s</pre>" % html.escape("\n".join(pending)))
                pending, verb = [], False
            else:
                pending.append(ln)
            continue
        if s.startswith("\\begin{verbatim}"):
            flush(); verb = True; continue
        m = re.match(r"\\(chapter|section|subsection|subsubsection)\*?\{(.*)\}\s*(\\label\{([^{}]*)\})?", s)
        if m:
            flush()
            lvl = {"chapter": 2, "section": 3, "subsection": 4, "subsubsection": 5}[m.group(1)]
            ident = ' id="%s"' % m.group(4) if m.group(4) else ""
            if m.group(1) == "chapter":
                ident = ' id="%s"' % cid
            out.append("<h%d%s>%s</h%d>" % (lvl, ident, tex_inline(m.group(2)), lvl))
            continue
        m = re.match(r"\\begin\{(itemize|enumerate|description)\}", s)
        if m:
            flush()
            tag = {"itemize": "ul", "enumerate": "ol", "description": "dl"}[m.group(1)]
            stack.append(tag); out.append("<%s>" % tag); continue
        m = re.match(r"\\end\{(itemize|enumerate|description)\}", s)
        if m:
            flush()
            if stack:
                tag = stack.pop()
                out.append("</li></%s>" % tag if tag != "dl" else "</dd></%s>" % tag)
            continue
        if s.startswith("\\item") and stack:
            flush()
            if stack[-1] == "dl":
                if any(o.startswith("<dt>") for o in out[-1:]) or (out and out[-1].endswith("<dd>")):
                    pass
                elif "<dd>" in "".join(out[-3:]):
                    out.append("</dd>")
                mm = re.match(r"\\item\[(.*?)\]\s*(.*)", s)
                out.append("<dt>%s</dt><dd>" % tex_inline(mm.group(1) if mm else ""))
                buf.append(mm.group(2) if mm else s[5:])
            else:
                if out and not out[-1].endswith("<%s>" % stack[-1]):
                    out.append("</li>")
                out.append("<li>")
                buf.append(s[5:])
            continue
        if s.startswith("\\begin{figure}"):
            flush(); fig = {"img": "", "cap": "", "id": ""}; continue
        if fig is not None:
            m = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{([^{}]*)\}", s)
            if m:
                fig["img"] = m.group(1)
            m = re.search(r"\\caption\{(.*)\}", s)
            if m:
                fig["cap"] = m.group(1)
            m = re.search(r"\\label\{([^{}]*)\}", s)
            if m:
                fig["id"] = m.group(1)
            if s.startswith("\\end{figure}"):
                out.append('<figure%s>%s<figcaption>%s</figcaption></figure>' % (
                    ' id="%s"' % fig["id"] if fig["id"] else "", img(fig["img"]) if fig["img"] else "",
                    tex_inline(fig["cap"])))
                fig = None
            continue
        if re.match(r"\\(begin|end)\{(quote|center|document)\}", s) or s.startswith(("\\index", "\\documentclass", "\\usepackage")):
            flush(); continue
        if not s:
            if not stack:
                flush()
            continue
        buf.append(s)
    flush()
    while stack:
        out.append("</li></%s>" % stack.pop())
    return "<div class=\"chapter\">%s</div>" % "\n".join(out)


# ---------------------------------------------------------------- the whole book

CSS = """
body{font-family:'Segoe UI',Arial,sans-serif;line-height:1.5;margin:0;color:#222;background:#fff}
#toc{position:fixed;top:0;left:0;bottom:0;width:20em;overflow:auto;background:#f3f4f6;
 border-right:1px solid #ccc;padding:1em;font-size:.9em}
#toc ul{list-style:none;padding-left:1em;margin:.2em 0}#toc a{text-decoration:none;color:#124}
main{margin-left:22em;max-width:62em;padding:1em 2em 4em}
h1,h2,h3,h4,h5{color:#123;line-height:1.25}h2{border-bottom:2px solid #9ab;margin-top:2.2em}
pre{background:#f6f8fa;border:1px solid #dde;padding:.6em .8em;overflow:auto;font-size:.92em}
code,kbd{font-family:Consolas,'Courier New',monospace;background:#f1f3f5;padding:0 .2em}
kbd{border:1px solid #bbb;border-radius:3px;background:#fafafa}
figure{margin:1em 0;text-align:center}figure img{max-width:100%}figcaption{font-size:.9em;color:#555}
span.icon img{height:1.3em;vertical-align:middle}
table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:.2em .5em;vertical-align:top}
dt{font-weight:bold;margin-top:.6em}dd{margin-left:1.6em}
@media (prefers-color-scheme:dark){body{background:#1e1f22;color:#ddd}#toc{background:#26282c;border-color:#444}
 #toc a,h1,h2,h3,h4,h5{color:#9cc3ee}pre{background:#2b2d31;border-color:#444}code,kbd{background:#2b2d31}
 a{color:#7db3f0}td,th{border-color:#555}}
@media (max-width:900px){#toc{position:static;width:auto;border:0}main{margin-left:0}}
"""


def build():
    parts, toc = [], []
    docs = []
    for name, kind in CHAPTERS:
        if kind == "docbook":
            root = docbook_chapter(name)
            docs.append((name, root))
    for name, kind in CHAPTERS:
        if kind == "latex":
            parts.append(latex_chapter(name))
        else:
            root = dict(docs)[name]
            parts.append(conv(root, {}))
    body = "\n".join(parts)
    # links to targets that do not exist in the sources stay as plain text
    ids = set(re.findall(r'\bid="([^"]+)"', body))
    body = re.sub(r'<a href="#([^"]*)">(.*?)</a>',
                  lambda m: m.group(0) if m.group(1) in ids else m.group(2), body, flags=re.S)
    # table of contents from the headings h2/h3
    def numbered(m):
        return m.group(0)
    n = [0]

    def add_ids(m):
        lvl, attrs, inner = m.group(1), m.group(2), m.group(3)
        if "id=" not in attrs:
            n[0] += 1
            attrs += ' id="h%d"' % n[0]
        idm = re.search(r'id="([^"]*)"', attrs).group(1)
        if lvl in "23":
            toc.append((int(lvl), idm, re.sub(r"<[^>]+>", "", inner)))
        return "<h%s%s>%s</h%s>" % (lvl, attrs, inner, lvl)
    body = re.sub(r"<h([2-6])([^>]*)>(.*?)</h\1>", add_ids, body, flags=re.S)
    tocs = ["<ul>"]
    for lvl, i, t in toc:
        tocs.append('<li style="margin-left:%dem"><a href="#%s">%s</a></li>' % ((lvl - 2) * 1, i, html.escape(t.strip())))
    tocs.append("</ul>")
    page = ("<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>The SciDAVis Handbook</title>"
            "<style>%s</style></head><body><nav id=\"toc\"><b>SciDAVis %s</b>%s</nav><main>"
            "<h1>The SciDAVis Handbook</h1>%s</main></body></html>") % (CSS, ENT["version"], "".join(tocs), body)
    return page


def copy_pictures():
    for d in ("pics", "icons", "tutorial"):
        src = os.path.join(HERE, d)
        if os.path.isdir(src):
            dst = os.path.join(OUT, d)
            os.makedirs(dst, exist_ok=True)
            for f in os.listdir(src):
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico")):
                    shutil.copy2(os.path.join(src, f), os.path.join(dst, f))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    page = build()
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    copy_pictures()
    print("manual: %s (%d KB)" % (os.path.join(OUT, "index.html"), len(page) // 1024))
