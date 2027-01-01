/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef JOURNAL_H
#define JOURNAL_H

#include <QObject>
#include <QString>

//! Record of the steps of the user as Python code (note "Journal" of the project). The places that
//! import data, apply formulas and make fits call record(); nothing happens while it is switched off.
class Journal : public QObject
{
    Q_OBJECT
public:
    static Journal &instance();
    static void record(const QString &pythonCode);
    //! 'text' as a Python string literal in one line: a line break is written as \n, also that of Windows
    //! (the \r is left out); a tab stays as it is, which Python allows
    static QString quoted(const QString &text);
    bool enabled = false;

Q_SIGNALS:
    void step(const QString &pythonCode);
};

#endif
