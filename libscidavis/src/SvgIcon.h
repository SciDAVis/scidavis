/***************************************************************************
    File                 : SvgIcon.h
    Description          : Icons drawn from SVG in the colours of the theme
 ***************************************************************************/
#ifndef SVGICON_H
#define SVGICON_H

#include <QIcon>
#include <QString>

//! Icon `name` from the resource ":/svg/name.svg": the ink (currentColor) follows the palette of the
//! application (light or dark theme, disabled look), drawn at the real device size (sharp on any
//! screen). When there is no such SVG the picture `fallback` (a resource path) is used.
QIcon themeIcon(const QString &name, const QString &fallback = QString());

//! True for icons made by themeIcon() (they already follow the theme; no lightness trick needed)
bool isThemeIcon(const QIcon &icon);

#endif
