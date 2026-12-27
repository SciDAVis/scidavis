/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "Journal.h"

Journal &Journal::instance()
{
    static Journal j;
    return j;
}

void Journal::record(const QString &pythonCode)
{
    if (instance().enabled)
        emit instance().step(pythonCode);
}

QString Journal::quoted(const QString &text)
{
    QString s = text;
    s.replace('\\', "\\\\").replace('\'', "\\'").replace('\r', "").replace('\n', "\\n");
    return "'" + s + "'";
}
