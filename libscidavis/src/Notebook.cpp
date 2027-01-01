/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "Notebook.h"

#include <QCoreApplication>
#include <QCryptographicHash>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>
#include <QSet>
#include <QStringList>

namespace {
struct Cell
{
    QString type, source, title;
};

QString joined(const QJsonValue &v)
{
    if (v.isString())
        return v.toString();
    QString s;
    for (const QJsonValue &line : v.toArray())
        s += line.toString();
    return s;
}

QJsonArray cellsOf(const QJsonObject &nb)
{
    if (nb.value("cells").isArray())
        return nb.value("cells").toArray();
    QJsonArray all; // format 3 and older
    for (const QJsonValue &sheet : nb.value("worksheets").toArray())
        for (const QJsonValue &c : sheet.toObject().value("cells").toArray())
            all.append(c);
    return all;
}

QString sourceOf(const QJsonObject &cell)
{
    return joined(cell.contains("source") ? cell.value("source") : cell.value("input"));
}

//! Commands of IPython ("%matplotlib inline", "!pip ...") are comments in a script, or it would not run.
QString toggleMagics(const QString &code, bool comment)
{
    static const QRegularExpression magic(R"(^(%[A-Za-z]|![A-Za-z./~]))"), commented(R"(^# (%[A-Za-z]|![A-Za-z./~]))");
    QStringList lines = code.split('\n');
    if (!lines.isEmpty() && lines.first().startsWith("%%"))
        return code; // the whole cell belongs to the command, often it is not Python
    QString open; // the quotes of a text that goes over several lines
    for (QString &line : lines) {
        if (open.isEmpty()) {
            if (comment && magic.match(line).hasMatch())
                line.prepend("# ");
            else if (!comment && commented.match(line).hasMatch())
                line.remove(0, 2);
        }
        for (int i = 0; i + 2 < line.size(); ++i) {
            const QString q = line.mid(i, 3);
            if (open.isEmpty() && line.at(i) == '#')
                break;
            if (open.isEmpty() ? (q == "\"\"\"" || q == "'''") : q == open) {
                open = open.isEmpty() ? q : QString();
                i += 2;
            }
        }
    }
    return lines.join('\n');
}

QString trimmedLines(QString s)
{
    static const QRegularExpression head("^([ \t]*\n)+"), tail("\\s+$");
    return s.remove(head).remove(tail);
}

QList<Cell> split(const QString &text)
{
    // "# %%time" is code, "# %%", "# %% [markdown]" and "# %% title" start a cell
    static const QRegularExpression marker(R"(^#\s*%%(?:\s+(.*))?$)"), kind(R"(\s*\[(markdown|md|raw)\]\s*)");
    QList<Cell> cells { { "code", QString(), QString() } };
    for (const QString &line : QString(text).replace("\r\n", "\n").split('\n')) {
        const auto m = marker.match(line);
        if (!m.hasMatch()) {
            cells.last().source += line + '\n';
            continue;
        }
        QString title = m.captured(1);
        const auto k = kind.match(title);
        const QString type = !k.hasMatch() ? "code" : k.captured(1) == "raw" ? "raw" : "markdown";
        cells.append({ type, QString(), title.remove(kind).trimmed() });
    }
    if (cells.first().source.trimmed().isEmpty())
        cells.removeFirst();
    for (Cell &c : cells) {
        c.source = trimmedLines(c.source);
        if (c.type == "code") {
            c.source = toggleMagics(c.source, false);
            continue;
        }
        QStringList lines = c.source.split('\n');
        for (QString &line : lines)
            if (line.startsWith('#'))
                line.remove(0, line.startsWith("# ") ? 2 : 1);
        c.source = lines.join('\n');
    }
    return cells;
}

QJsonArray asLines(const QString &source)
{
    QJsonArray a;
    if (source.isEmpty())
        return a;
    const QStringList lines = source.split('\n');
    for (int i = 0; i < lines.size(); ++i)
        a.append(i + 1 < lines.size() ? lines[i] + '\n' : lines[i]);
    return a;
}
} // namespace

QString Notebook::toNote(const QByteArray &json, bool markdownNote, QString *error)
{
    const QJsonObject nb = QJsonDocument::fromJson(json).object();
    if (!nb.contains("cells") && !nb.contains("worksheets")) {
        *error = QCoreApplication::translate("Notebook", "This file is not a Jupyter notebook, or it is damaged.");
        return QString();
    }
    QStringList parts;
    for (const QJsonValue &v : cellsOf(nb)) {
        const QJsonObject c = v.toObject();
        const QString type = c.value("cell_type").toString(), source = trimmedLines(sourceOf(c));
        const QString title = c.value("metadata").toObject().value("title").toString().simplified();
        if (type == "code") {
            if (markdownNote)
                parts << "```python\n" + source + "\n```";
            else
                parts << "# %%" + (title.isEmpty() ? QString() : " " + title) + "\n" + toggleMagics(source, true);
            continue;
        }
        const QString text = type == "heading" ? QString(qBound(1, c.value("level").toInt(1), 6), '#') + " " + source
                                               : source;
        if (markdownNote) {
            parts << text;
            continue;
        }
        QStringList lines = text.split('\n');
        for (QString &line : lines)
            line = line.isEmpty() ? QString("#") : "# " + line;
        parts << "# %%" + (title.isEmpty() ? QString() : " " + title) + (type == "raw" ? " [raw]\n" : " [markdown]\n")
                        + lines.join('\n');
    }
    return parts.join("\n\n") + "\n";
}

QByteArray Notebook::fromNote(const QString &text, bool markdownNote, const QByteArray &old)
{
    const QJsonObject before = QJsonDocument::fromJson(old).object();
    QJsonArray known = before.value("nbformat").toInt() == 4 ? before.value("cells").toArray() : QJsonArray();
    const QList<Cell> cells = markdownNote ? QList<Cell> { { "markdown", trimmedLines(text), QString() } } : split(text);
    QJsonArray out;
    QSet<QString> ids;
    for (const Cell &c : cells) {
        QJsonObject o;
        for (int i = 0; i < known.size(); ++i) {
            const QJsonObject k = known[i].toObject();
            if (k.value("cell_type").toString() == c.type && trimmedLines(sourceOf(k)) == c.source) {
                o = k; // unchanged: its results, attached pictures and tags stay
                known.removeAt(i);
                break;
            }
        }
        if (o.isEmpty()) {
            o["cell_type"] = c.type;
            o["source"] = asLines(c.source);
            QJsonObject meta;
            if (!c.title.isEmpty())
                meta["title"] = c.title;
            o["metadata"] = meta;
            if (c.type == "code") {
                o["outputs"] = QJsonArray();
                o["execution_count"] = QJsonValue::Null;
            }
        }
        QString id = o.value("id").toString();
        for (int n = 0; id.isEmpty() || ids.contains(id); ++n)
            id = QString::fromLatin1(QCryptographicHash::hash((c.source + QString::number(out.size() + 1000 * n)).toUtf8(),
                                                              QCryptographicHash::Sha1).toHex().left(8));
        ids.insert(id);
        o["id"] = id;
        out.append(o);
    }
    QJsonObject nb, meta = before.value("metadata").toObject();
    if (meta.isEmpty()) {
        meta["kernelspec"] = QJsonObject { { "display_name", "Python 3" }, { "language", "python" }, { "name", "python3" } };
        meta["language_info"] = QJsonObject { { "name", "python" }, { "file_extension", ".py" } };
    }
    nb["cells"] = out;
    nb["metadata"] = meta;
    nb["nbformat"] = 4;
    nb["nbformat_minor"] = 5;
    return QJsonDocument(nb).toJson();
}
