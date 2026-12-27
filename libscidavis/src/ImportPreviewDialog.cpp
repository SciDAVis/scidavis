/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "ImportPreviewDialog.h"

#include <QCheckBox>
#include <QComboBox>
#include <QDialogButtonBox>
#include <QFile>
#include <QFileInfo>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QPushButton>
#include <QRegularExpression>
#include <QSpinBox>
#include <QTableWidget>
#include <QTextStream>
#include <QVBoxLayout>

QLocale TextFormat::locale() const
{
    QLocale l = decimalComma ? QLocale(QLocale::German) : QLocale::c();
    l.setNumberOptions(QLocale::OmitGroupSeparator | QLocale::RejectGroupSeparator);
    return l;
}

bool TextFormat::isNumber(const QString &s) const
{
    bool ok = false;
    locale().toDouble(s.trimmed(), &ok);
    return ok;
}

QStringList TextFormat::split(const QString &line) const
{
    return (simplify ? line.simplified() : line).split(separator);
}

TextFormat TextFormat::guess(const QStringList &all)
{
    TextFormat best;
    double bestScore = -1;
    const QStringList lines = all.mid(0, 60);
    struct C
    {
        const char *sep;
        bool simplify, comma;
    };
    // earlier candidates win a tie: a tab file is also a "space" file
    static const C candidates[] = { { "\t", false, false }, { "\t", false, true }, { ";", false, false },
                                    { ";", false, true },   { ",", false, false }, { " ", true, false },
                                    { " ", true, true } };
    for (const C &c : candidates) {
        TextFormat f;
        f.separator = c.sep;
        f.simplify = c.simplify;
        f.decimalComma = c.comma;
        // the longest run of lines that are all numbers with the same number of columns
        int runStart = -1, runLen = 0, runCols = 0, start = -1, cols = 0;
        for (int i = 0; i <= lines.size(); ++i) {
            int n = 0;
            if (i < lines.size() && !lines[i].trimmed().isEmpty()) {
                const QStringList parts = f.split(lines[i]);
                int numbers = 0, empty = 0;
                for (const QString &p : parts) {
                    if (p.trimmed().isEmpty())
                        ++empty;
                    else if (f.isNumber(p))
                        ++numbers;
                }
                if (numbers > 0 && numbers + empty >= (parts.size() + 1) / 2)
                    n = parts.size();
            }
            if (start >= 0 && (n == 0 || n != cols)) {
                if (i - start > runLen) {
                    runLen = i - start;
                    runStart = start;
                    runCols = cols;
                }
                start = -1;
            }
            if (n && start < 0) {
                start = i;
                cols = n;
            }
        }
        if (runLen == 0)
            continue;
        const double score = runLen * (runCols > 1 ? 10.0 : 1.0);
        if (score > bestScore) {
            bestScore = score;
            // the line before the numbers with as many texts: the names of the columns
            f.header = runStart > 0 && f.split(lines[runStart - 1]).size() == runCols
                    && !lines[runStart - 1].trimmed().startsWith('#') && !lines[runStart - 1].trimmed().isEmpty();
            f.ignoredLines = f.header ? runStart - 1 : runStart;
            best = f;
        }
    }
    return best;
}

ImportPreviewDialog::ImportPreviewDialog(const QStringList &files, QWidget *parent) : QDialog(parent)
{
    setObjectName("ImportPreviewDialog");
    setWindowTitle(tr("Import text data"));
    resize(720, 480);
    QFile f(files.value(0));
    if (f.open(QIODevice::ReadOnly | QIODevice::Text)) {
        QTextStream s(&f);
        while (!s.atEnd() && d_lines.size() < 200)
            d_lines << s.readLine(4000);
    }
    const TextFormat g = TextFormat::guess(d_lines);

    auto *what = new QLabel(files.size() == 1
                                    ? QFileInfo(files[0]).fileName()
                                    : tr("%1 and %n more file(s): the same format is used for all", nullptr,
                                         files.size() - 1)
                                              .arg(QFileInfo(files.value(0)).fileName()),
                            this);
    d_sep = new QComboBox(this);
    d_sep->setObjectName("separator");
    d_sep->addItem(tr("Tab"), "\t");
    d_sep->addItem(tr("Semicolon ;"), ";");
    d_sep->addItem(tr("Comma ,"), ",");
    d_sep->addItem(tr("Space(s)"), " ");
    d_sep->setCurrentIndex(qMax(0, d_sep->findData(g.separator)));
    d_dec = new QComboBox(this);
    d_dec->setObjectName("decimal");
    d_dec->addItem(tr("Point: 1.5"), false);
    d_dec->addItem(tr("Comma: 1,5"), true);
    d_dec->setCurrentIndex(g.decimalComma ? 1 : 0);
    d_skip = new QSpinBox(this);
    d_skip->setObjectName("skip");
    d_skip->setRange(0, 100000);
    d_skip->setValue(g.ignoredLines);
    d_header = new QCheckBox(tr("The first line has the names of the columns"), this);
    d_header->setObjectName("header");
    d_header->setChecked(g.header);
    d_table = new QTableWidget(this);
    d_table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    d_table->setAlternatingRowColors(true);
    d_info = new QLabel(this);
    d_info->setWordWrap(true);

    auto *left = new QFormLayout();
    left->addRow(tr("Columns are separated by"), d_sep);
    left->addRow(tr("Decimal separator"), d_dec);
    auto *right = new QFormLayout();
    right->addRow(tr("Skip lines at the top"), d_skip);
    right->addRow(d_header);
    auto *top = new QHBoxLayout();
    top->addLayout(left);
    top->addLayout(right);
    auto *box = new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel, this);
    box->button(QDialogButtonBox::Ok)->setText(tr("&Import"));
    auto *l = new QVBoxLayout(this);
    l->addWidget(what);
    l->addLayout(top);
    l->addWidget(d_table, 1);
    l->addWidget(d_info);
    l->addWidget(box);
    connect(box, &QDialogButtonBox::accepted, this, &QDialog::accept);
    connect(box, &QDialogButtonBox::rejected, this, &QDialog::reject);
    connect(d_sep, &QComboBox::currentIndexChanged, this, &ImportPreviewDialog::refresh);
    connect(d_dec, &QComboBox::currentIndexChanged, this, &ImportPreviewDialog::refresh);
    connect(d_skip, &QSpinBox::valueChanged, this, &ImportPreviewDialog::refresh);
    connect(d_header, &QCheckBox::toggled, this, &ImportPreviewDialog::refresh);
    refresh();
}

TextFormat ImportPreviewDialog::format() const
{
    TextFormat f;
    f.separator = d_sep->currentData().toString();
    f.simplify = f.separator == " ";
    f.decimalComma = d_dec->currentData().toBool();
    f.ignoredLines = d_skip->value();
    f.header = d_header->isChecked();
    return f;
}

void ImportPreviewDialog::refresh()
{
    const TextFormat f = format();
    QStringList rows = d_lines.mid(f.ignoredLines, 21);
    QStringList names;
    if (f.header && !rows.isEmpty())
        names = f.split(rows.takeFirst());
    int cols = names.size();
    for (const QString &r : std::as_const(rows))
        cols = qMax(cols, int(f.split(r).size()));
    d_table->clear();
    d_table->setRowCount(rows.size());
    d_table->setColumnCount(cols);
    for (int c = 0; c < cols; ++c)
        d_table->setHorizontalHeaderItem(
                c, new QTableWidgetItem(c < names.size() ? names[c].trimmed() : QString::number(c + 1)));
    int bad = 0;
    for (int r = 0; r < rows.size(); ++r) {
        const QStringList parts = f.split(rows[r]);
        for (int c = 0; c < parts.size(); ++c) {
            auto *it = new QTableWidgetItem(parts[c].trimmed());
            if (!parts[c].trimmed().isEmpty() && !f.isNumber(parts[c])) {
                it->setForeground(QColor(0xc0, 0x39, 0x2b));
                ++bad;
            } else
                it->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
            d_table->setItem(r, c, it);
        }
    }
    d_info->setText(d_lines.isEmpty() ? tr("The file is empty or cannot be read.")
                            : bad     ? tr("Red cells are not numbers in this format and will be empty.")
                                      : tr("Columns: %1. All cells shown are numbers.").arg(cols));
}
