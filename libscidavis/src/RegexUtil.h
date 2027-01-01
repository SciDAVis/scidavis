/***************************************************************************
    File                 : RegexUtil.h
    Description          : small helper for the old "search from a position" style of regular
                           expression use on top of QRegularExpression (Qt 6)
 ***************************************************************************/
#ifndef REGEXUTIL_H
#define REGEXUTIL_H

#include <QRegularExpression>
#include <QRegularExpressionMatch>
#include <QString>

// Position of the first match at or after `from`, or -1. The match is kept in `m`
// (captured(n), capturedLength() work as cap(n), matchedLength() did).
inline int reIndexIn(const QRegularExpression &re, const QString &s, QRegularExpressionMatch &m,
                     int from = 0)
{
    m = re.match(s, from);
    return m.hasMatch() ? int(m.capturedStart()) : -1;
}

#endif
