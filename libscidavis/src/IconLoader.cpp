/***************************************************************************
    File                 : iconloader.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2016 by Arun Narayanankutty
    Email                : n.arun.lifescience@gmail.com
    Description          : Load icons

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

/* TODO:
   1) use diffrent size icons 16x16, 22x22, 32x32 etc..(up to 64x64)
   2) use only svg icons insted of xpm
   3) use freedesktop icon naming when possible */

#include "IconLoader.h"

#include <QApplication>
#include <QFile>
#include <QIconEngine>
#include <QPainter>
#include <QPalette>
#include <QPixmap>
#include <QPixmapCache>
#include <QSvgRenderer>
#include <QtDebug>

namespace {
class DynamicIconLoaderEngine : public QIconEngine
{
public:
    DynamicIconLoaderEngine(const QString &name, const QList<int> &sizes,
                            const QList<QString> &paths)
        : d_name(name), d_sizes(sizes), d_paths(paths)
    {
    }

    QIconEngine *clone() const override
    {
        return new DynamicIconLoaderEngine(d_name, d_sizes, d_paths);
    }
    // Prefix matches SvgIcon's kPrefix so isThemeIcon() recognizes it and LightIconStyle does not
    // double-invert already-themed dark/light SVG icons.
    QString iconName() override { return QStringLiteral("scidavis-svg:iconloader:") + d_name; }
    QString key() const override { return QStringLiteral("scidavis-iconloader"); }
    QSize actualSize(const QSize &size, QIcon::Mode, QIcon::State) override { return size; }

    void paint(QPainter *painter, const QRect &rect, QIcon::Mode mode, QIcon::State state) override
    {
        const qreal dpr = painter->device() ? painter->device()->devicePixelRatioF() : 1.0;
        painter->drawPixmap(rect, scaledPixmap(rect.size(), mode, state, dpr));
    }

    QPixmap pixmap(const QSize &size, QIcon::Mode mode, QIcon::State state) override
    {
        return scaledPixmap(size, mode, state, 1.0);
    }

    QPixmap scaledPixmap(const QSize &size, QIcon::Mode mode, QIcon::State, qreal scale) override
    {
        const bool dark = QApplication::palette().color(QPalette::Window).lightness() < 128;
        const QSize px(qMax(1, qRound(size.width() * scale)),
                       qMax(1, qRound(size.height() * scale)));
        const QString cacheKey = QStringLiteral("sciload/%1/%2x%3/%4/%5")
                                         .arg(d_name)
                                         .arg(px.width())
                                         .arg(px.height())
                                         .arg(dark)
                                         .arg(int(mode));
        QPixmap pm;
        if (QPixmapCache::find(cacheKey, &pm))
            return pm;

        const QString &dir = dark ? d_paths.at(0) : d_paths.at(1);
        const int target = qMax(size.width(), size.height());
        QString bestPath;
        for (int s : d_sizes) {
            const QString candidate = QStringLiteral("%1/%2/%3.svg").arg(dir).arg(s).arg(d_name);
            if (QFile::exists(candidate)) {
                bestPath = candidate;
                if (s >= target)
                    break;
            }
        }
        if (bestPath.isEmpty()) {
            const QString &altDir = dark ? d_paths.at(1) : d_paths.at(0);
            for (int s : d_sizes) {
                const QString candidate =
                        QStringLiteral("%1/%2/%3.svg").arg(altDir).arg(s).arg(d_name);
                if (QFile::exists(candidate)) {
                    bestPath = candidate;
                    if (s >= target)
                        break;
                }
            }
        }
        if (bestPath.isEmpty())
            return QPixmap();

        QSvgRenderer r(bestPath);
        pm = QPixmap(px);
        pm.fill(Qt::transparent);
        {
            QPainter p(&pm);
            p.setRenderHint(QPainter::Antialiasing);
            p.setRenderHint(QPainter::SmoothPixmapTransform);
            if (mode == QIcon::Disabled)
                p.setOpacity(0.45);
            r.render(&p, QRectF(QPointF(0, 0), QSizeF(px)));
        }
        pm.setDevicePixelRatio(scale);
        QPixmapCache::insert(cacheKey, pm);
        return pm;
    }

private:
    QString d_name;
    QList<int> d_sizes;
    QList<QString> d_paths;
};
} // namespace

int IconLoader::lumen_;
QList<int> IconLoader::sizes_;
QList<QString> IconLoader::icon_path_;

void IconLoader::init()
{
    sizes_.clear();
    sizes_ << 16 << 22 << 24;
    icon_path_.clear();
    icon_path_ << ":icons/dark"
               << ":icons/light";
}

QIcon IconLoader::load(const QString &name)
{
    if (name.isEmpty()) {
        qDebug() << "Icon name is null";
        return QIcon();
    }

    if (icon_path_.size() < 2)
        init();

    bool found = false;
    for (const QString &base : icon_path_) {
        for (int s : sizes_) {
            if (QFile::exists(QStringLiteral("%1/%2/%3.svg").arg(base).arg(s).arg(name))) {
                found = true;
                break;
            }
        }
        if (found)
            break;
    }

    if (!found) {
        qDebug() << "Couldn't load icon" << name;
        return QIcon();
    }
    return QIcon(new DynamicIconLoaderEngine(name, sizes_, icon_path_));
}
