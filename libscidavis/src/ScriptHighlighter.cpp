/***************************************************************************
    File                 : ScriptHighlighter.cpp
    Description          : Syntax highlighting for the script editor (Python / muParser)
 ***************************************************************************/
#include "ScriptHighlighter.h"

#include <QPalette>
#include <QTextDocument>
#include <QPlainTextDocumentLayout>
#include <QGuiApplication>

ScriptHighlighter::ScriptHighlighter(QTextDocument *doc) : QSyntaxHighlighter(doc)
{
    rebuild();
}

void ScriptHighlighter::setLanguage(const QString &lang)
{
    const bool py = (lang.compare("Python", Qt::CaseInsensitive) == 0);
    if (py == d_python && !d_rules.isEmpty())
        return;
    d_python = py;
    rebuild();
    rehighlight();
}

void ScriptHighlighter::refreshTheme()
{
    const bool dark = QGuiApplication::palette().color(QPalette::Base).lightness() < 128;
    if (dark == d_dark && !d_rules.isEmpty())
        return;
    rebuild();
    rehighlight();
}

void ScriptHighlighter::rebuild()
{
    // pick colours for a light or a dark editor background
    const QColor base = QGuiApplication::palette().color(QPalette::Base);
    d_dark = base.lightness() < 128;

    auto fmt = [](const QColor &c, bool bold = false, bool italic = false) {
        QTextCharFormat f;
        f.setForeground(c);
        if (bold)
            f.setFontWeight(QFont::Bold);
        f.setFontItalic(italic);
        return f;
    };
    const QColor kw = d_dark ? QColor(86, 156, 214) : QColor(0, 0, 192);
    const QColor builtin = d_dark ? QColor(78, 201, 176) : QColor(0, 112, 112);
    const QColor num = d_dark ? QColor(181, 206, 168) : QColor(176, 80, 0);
    const QColor deco = d_dark ? QColor(220, 220, 170) : QColor(128, 0, 128);
    const QColor def = d_dark ? QColor(220, 220, 170) : QColor(0, 96, 0);
    d_string_fmt = fmt(d_dark ? QColor(206, 145, 120) : QColor(160, 32, 32));
    d_comment_fmt = fmt(d_dark ? QColor(106, 153, 85) : QColor(100, 120, 100), false, true);

    d_rules.clear();
    auto add = [&](const QString &pattern, const QTextCharFormat &f) {
        d_rules.push_back({ QRegularExpression(pattern), f });
    };
    // numbers (also 1e-5, 0x1F)
    add(R"(\b(?:0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)\b)", fmt(num));
    if (d_python) {
        add(R"(\b(?:and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|None|True|False)\b)",
            fmt(kw, true));
        add(R"(\b(?:print|len|range|int|float|str|list|dict|set|tuple|abs|min|max|sum|open|enumerate|zip|map|filter|sorted|reversed|isinstance|type|round|pow|divmod|any|all|bool|bytes|super|self)\b)",
            fmt(builtin));
        add(R"((?:^|\s)@\w+(?:\.\w+)*)", fmt(deco));
        add(R"((?<=\bdef\s)\w+|(?<=\bclass\s)\w+)", fmt(def, true));
    } else {
        // muParser: function-like names
        add(R"(\b[A-Za-z_]\w*(?=\s*\())", fmt(builtin));
    }
}

bool ScriptHighlighter::isCellMarker(const QString &line)
{
    static const QRegularExpression re(R"(^\s*#\s*%%)");
    return re.match(line).hasMatch();
}

void ScriptHighlighter::highlightBlock(const QString &text)
{
    if (d_python && previousBlockState() <= 0 && isCellMarker(text)) {
        // a cell separator: bold, in the colour of keywords, so the cells stand out in the text
        QTextCharFormat f;
        f.setForeground(d_dark ? QColor(86, 156, 214) : QColor(0, 0, 192));
        f.setFontWeight(QFont::Bold);
        setFormat(0, text.length(), f);
        setCurrentBlockState(0);
        return;
    }
    for (const Rule &r : d_rules) {
        QRegularExpressionMatchIterator it = r.re.globalMatch(text);
        while (it.hasNext()) {
            const QRegularExpressionMatch m = it.next();
            setFormat(m.capturedStart(), m.capturedLength(), r.fmt);
        }
    }

    // strings, triple-quoted strings (state 1/2 across lines) and comments, scanned by hand so a
    // '#' inside a string is not a comment
    setCurrentBlockState(0);
    int i = 0;
    const int n = text.length();
    int state = previousBlockState();
    QChar tripleQuote = (state == 1) ? QLatin1Char('\'') : (state == 2 ? QLatin1Char('"') : QChar());
    int start = 0;
    if (!tripleQuote.isNull()) {
        // continuing a triple-quoted string
        int end = text.indexOf(QString(3, tripleQuote), 0);
        if (end < 0) {
            setFormat(0, n, d_string_fmt);
            setCurrentBlockState(state);
            return;
        }
        setFormat(0, end + 3, d_string_fmt);
        i = end + 3;
    }
    while (i < n) {
        const QChar c = text.at(i);
        if (d_python && c == QLatin1Char('#')) {
            setFormat(i, n - i, d_comment_fmt);
            return;
        }
        if (c == QLatin1Char('"') || c == QLatin1Char('\'')) {
            start = i;
            if (d_python && text.mid(i, 3) == QString(3, c)) {
                int end = text.indexOf(QString(3, c), i + 3);
                if (end < 0) {
                    setFormat(start, n - start, d_string_fmt);
                    setCurrentBlockState(c == QLatin1Char('\'') ? 1 : 2);
                    return;
                }
                setFormat(start, end + 3 - start, d_string_fmt);
                i = end + 3;
                continue;
            }
            ++i;
            while (i < n && text.at(i) != c) {
                if (text.at(i) == QLatin1Char('\\'))
                    ++i;
                ++i;
            }
            setFormat(start, qMin(i + 1, n) - start, d_string_fmt);
            ++i;
            continue;
        }
        ++i;
    }
}
