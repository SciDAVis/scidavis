/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef IMPORTPREVIEWDIALOG_H
#define IMPORTPREVIEWDIALOG_H

#include <QDialog>
#include <QLocale>
#include <QString>
#include <QStringList>

class QCheckBox;
class QComboBox;
class QLabel;
class QSpinBox;
class QTableWidget;

//! How a text file is read into a table
struct TextFormat
{
    QString separator = "\t";
    int ignoredLines = 0;
    bool header = false; //!< the first line has the column names
    bool simplify = false; //!< several spaces count as one
    bool decimalComma = false;
    QLocale locale() const;
    //! guesses the format from the first lines of a file
    static TextFormat guess(const QStringList &lines);
    QStringList split(const QString &line) const;
    //! text without a number: a column name
    bool isNumber(const QString &s) const;
};

//! Shown when text files are dropped on the window: the guessed format, a preview, corrections
class ImportPreviewDialog : public QDialog
{
    Q_OBJECT
public:
    ImportPreviewDialog(const QStringList &files, QWidget *parent = nullptr);
    TextFormat format() const;

private:
    void refresh();
    QStringList d_lines;
    QComboBox *d_sep, *d_dec;
    QSpinBox *d_skip;
    QCheckBox *d_header;
    QTableWidget *d_table;
    QLabel *d_info;
};

#endif
