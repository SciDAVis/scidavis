/***************************************************************************
    File                 : AsciiTableImportFilter.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2008-2009 Knut Franke
    Email (use @ for *)  : Knut.Franke*gmx.net
    Description          : Import an ASCII file as Table.

 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *  This program is free software; you can redistribute it and/or modify   *
 *  it under the terms of the GNU General Public License as published by   *
 *  the Free Software Foundation; either version 2 of the License, or      *
 *  (at your option) any later version.                                    *
 *                                                                         *
 *  This program is distributed in the hope that it will be useful,        *
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of         *
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the          *
 *  GNU General Public License for more details.                           *
 *                                                                         *
 *   You should have received a copy of the GNU General Public License     *
 *   along with this program; if not, write to the Free Software           *
 *   Foundation, Inc., 51 Franklin Street, Fifth Floor,                    *
 *   Boston, MA  02110-1301  USA                                           *
 *                                                                         *
 ***************************************************************************/

#include "table/AsciiTableImportFilter.h"
#include "table/future_Table.h"
#include "lib/IntervalAttribute.h"
#include "core/column/Column.h"
#include "core/datatypes/String2DoubleFilter.h"

#include <QTextStream>
#include <QStringConverter>
#include <QStringList>
#include <QLocale>

#include <vector>
#include <iostream>
using namespace std;

QStringList AsciiTableImportFilter::fileExtensions() const
{
    return QStringList() << "txt"
                         << "csv"
                         << "dat";
}

namespace {
// Buffered line reader supporting '\n', '\r\n', and standalone '\r' terminators
struct SciDaVisTextStream
{
    QIODevice &input;
    bool good;
    operator bool() const { return good; }
    enum { none, simplify, trim } whiteSpaceTreatment;
    QString separator;
    bool first = true;
    QByteArray buf;
    qsizetype bufPos = 0;
    QStringDecoder utf8Decoder { QStringConverter::Utf8, QStringConverter::Flag::Stateless };

    SciDaVisTextStream(QIODevice &inp, const QString &sep)
        : input(inp), good(true), whiteSpaceTreatment(none), separator(sep)
    {
    }

    bool nextChar(char &out)
    {
        if (!peekChar(out)) {
            good = false;
            return false;
        }
        ++bufPos;
        return true;
    }

    bool peekChar(char &out)
    {
        if (bufPos >= buf.size()) {
            buf = input.read(65536);
            bufPos = 0;
            if (buf.isEmpty())
                return false;
        }
        out = buf.at(bufPos);
        return true;
    }

    // comment lines (# ..., % ..., // ...) are skipped while skipComments is set; the last one seen
    // is kept: gnuplot/matlab style files often put the column names there
    bool skipComments = false;
    QString lastComment;
    bool seenData = false;
    static bool isComment(const QString &line)
    {
        const QString t = line.trimmed();
        return t.startsWith('#') || t.startsWith('%') || t.startsWith(QLatin1String("//"));
    }

    // column names from the header comment, or an empty list if it does not fit n columns
    QStringList commentNames(int n) const
    {
        QString h = lastComment.trimmed();
        while (!h.isEmpty() && (h[0] == '#' || h[0] == '%' || h[0] == '/'))
            h.remove(0, 1);
        h = h.trimmed();
        QStringList names = h.split(separator);
        if (names.size() != n)
            names = h.simplified().split(' ');
        if (names.size() != n)
            return QStringList();
        for (QString &s : names)
            s = s.trimmed();
        return names;
    }

    void skipLine()
    {
        QString dummy;
        bool eof = false;
        readRawRow(dummy, eof);
    }

    QStringList readRow(bool *eofOut = nullptr)
    {
        for (;;) {
            bool eof = false;
            QString raw;
            QStringList row = readRawRow(raw, eof);
            if (skipComments && !eof && isComment(raw)) {
                if (!seenData)
                    lastComment = raw;
                continue;
            }
            if (!eof)
                seenData = true;
            if (eofOut)
                *eofOut = eof;
            return row;
        }
    }

    QStringList readRawRow(QString &raw, bool &eof)
    {
        QByteArray bytes;
        bytes.reserve(128);
        bool anyRead = false;
        char c;
        while (nextChar(c)) {
            anyRead = true;
            if (c == '\r') {
                char nextC;
                if (peekChar(nextC) && nextC == '\n')
                    ++bufPos; // eat \n following \r
                break;
            }
            if (c == '\n')
                break;
            bytes.append(c);
        }

        // UTF-8 (with or without BOM) is read as UTF-8; a file that is not valid UTF-8 falls back
        // to the system 8-bit code page (old cp1251 / latin1 data files)
        if (first) {
            first = false;
            if (bytes.startsWith("\xEF\xBB\xBF"))
                bytes.remove(0, 3);
        }
        utf8Decoder.resetState();
        QString r = utf8Decoder.decode(bytes);
        if (utf8Decoder.hasError())
            r = QString::fromLocal8Bit(bytes);
        raw = r;
        eof = !anyRead && bytes.isEmpty();
        switch (whiteSpaceTreatment) {
        case none:
            return r.split(separator);
        case simplify:
            return r.simplified().split(separator);
        case trim:
            return r.trimmed().split(separator);
        default:
            return QStringList();
        }
    }
};

// Number parsing for import. With the default "C" locale the DOT is the decimal separator no
// matter what the system locale is. A comma is an error: 1,000 may be one or a thousand, and a guess
// by the digits read 0,25 as 0.25, but 0,125 in the next row as 125.
// An explicitly chosen locale (German, French, system) is used as is.
static double parseWithDot(const QString &text, bool *okOut = nullptr)
{
    static const QLocale dot = [] {
        QLocale l = QLocale::c();
        l.setNumberOptions(l.numberOptions() | QLocale::RejectGroupSeparator);
        return l;
    }();
    bool ok = false;
    double v = dot.toDouble(text, &ok);
    if (!ok) {
        QString t = text.trimmed();
        t.replace(QChar(0x2212), QLatin1Char('-')); // typographic minus
        t.remove(QChar(0x00A0));                    // no-break space used as thousands separator
        v = dot.toDouble(t, &ok);
    }
    if (okOut)
        *okOut = ok;
    return ok ? v : 0.0;
}

// a number, if only the commas had a meaning
static bool isNumberWithComma(const QString &text)
{
    if (!text.contains(QLatin1Char(',')))
        return false;
    bool ok = false;
    parseWithDot(QString(text).remove(QLatin1Char(',')), &ok);
    return ok;
}

template<class C>
C conv(const QString &x, const QLocale &loc, bool isC, bool *okOut = nullptr);
template<>
QString conv<QString>(const QString &x, const QLocale &, bool, bool *okOut)
{
    if (okOut)
        *okOut = true;
    return x;
}
template<>
qreal conv<qreal>(const QString &x, const QLocale &loc, bool isC, bool *okOut)
{
    if (isC)
        return (qreal)parseWithDot(x, okOut);
    bool ok = false;
    double v = loc.toDouble(x, &ok);
    if (okOut)
        *okOut = ok;
    return ok ? (qreal)v : 0.0;
}

template<class T>
struct AP : public std::unique_ptr<T>
{
    AP() : std::unique_ptr<T>(new T) { }
    AP(const AP &x) : std::unique_ptr<T>(new T(*x)) { }
};

template<class C>
void readCols(QList<Column *> &cols, SciDaVisTextStream &stream, bool readColNames,
              const QLocale &loc, QStringList &refused)
{
    const bool isC = loc.language() == QLocale::C; // whatever its number options are
    QStringList row, column_names;
    int i;
    bool eof = false;

    // read first row
    row = stream.readRow(&eof);
    if (eof)
        return;

    int dataSize = row.size();
    vector<AP<C>> data(dataSize);
    vector<IntervalAttribute<bool>> invalid_cells(row.size());

    auto appendCell = [&](int colIdx, const QString &txt) {
        bool ok = true;
        auto val = conv<typename C::value_type>(txt, loc, isC, &ok);
        if (!ok) {
            invalid_cells[colIdx].setValue(data[colIdx]->size(), true);
            if (isC && isNumberWithComma(txt))
                refused << txt.trimmed();
        }
        *data[colIdx] << val;
    };

    // a "# x y" header comment in front of the data names the columns, so the first row is data
    if (readColNames && !stream.lastComment.isEmpty()
        && !stream.commentNames(row.size()).isEmpty()) {
        column_names = stream.commentNames(row.size());
        readColNames = false;
        for (i = 0; i < row.size(); ++i)
            appendCell(i, row[i]);
    } else if (readColNames)
        column_names = row;
    else
        for (i = 0; i < row.size(); ++i) {
            column_names << QString::number(i + 1);
            appendCell(i, row[i]);
        }

    // read rest of data
    while (stream) {
        bool rowEof = false;
        row = stream.readRow(&rowEof);
        if (!rowEof && (stream || (row != QStringList("")))) {
            for (i = 0; i < row.size() && i < dataSize; ++i)
                appendCell(i, row[i]);
            // some rows might have too few columns (re-use value of i from above loop)
            for (; i < dataSize; ++i) {
                invalid_cells[i].setValue(data[i]->size(), true);
                *data[i] << conv<typename C::value_type>(QString(), loc, isC);
            }
        }
    }

    for (i = 0; i < dataSize; ++i) {
        cols << new Column(std::move(column_names[i]), unique_ptr<C>(std::move(data[i])),
                           std::move(invalid_cells[i]));
        if (i == 0)
            cols.back()->setPlotDesignation(SciDAVis::X);
        else
            cols.back()->setPlotDesignation(SciDAVis::Y);
    }
}

}

AbstractAspect *AsciiTableImportFilter::importAspect(QIODevice &input)
{
    SciDaVisTextStream stream(input, d_separator);
    if (d_simplify_whitespace)
        stream.whiteSpaceTreatment = SciDaVisTextStream::simplify;
    else if (d_trim_whitespace)
        stream.whiteSpaceTreatment = SciDaVisTextStream::trim;

    // skip ignored lines without setting seenData (so header comments after ignored lines still work)
    for (int i = 0; i < d_ignored_lines; i++)
        stream.skipLine();
    stream.skipComments = true;

    // build a Table from the gathered data
    QList<Column *> cols;
    d_refused_numbers.clear();
    if (d_convert_to_numeric)
        readCols<QVector<qreal>>(cols, stream, d_first_row_names_columns, d_numeric_locale, d_refused_numbers);
    else
        readCols<QStringList>(cols, stream, d_first_row_names_columns, d_numeric_locale, d_refused_numbers);

    // "# x  y  err" header comment: use it for the column names when the first row is data
    if (!d_first_row_names_columns && !stream.lastComment.isEmpty()) {
        QString h = stream.lastComment.trimmed();
        while (!h.isEmpty() && (h[0] == '#' || h[0] == '%' || h[0] == '/'))
            h.remove(0, 1);
        h = h.trimmed();
        QStringList names = h.split(d_separator);
        if (names.size() != cols.size())
            names = h.simplified().split(' ');
        if (names.size() == cols.size())
            for (int i = 0; i < cols.size(); ++i)
                if (!names[i].trimmed().isEmpty())
                    cols[i]->setName(names[i].trimmed());
    }

    // renaming will be done by the kernel
    future::Table *result = new future::Table(0, 0, tr("Table"));
    result->appendColumns(cols);
    return result;
}
