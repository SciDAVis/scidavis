#include "SvgIcon.h"

#include <QApplication>
#include <QFile>
#include <QIconEngine>
#include <QImage>
#include <QPainter>
#include <QPalette>
#include <QPixmap>
#include <QPixmapCache>
#include <QSvgRenderer>

namespace {
const char *kPrefix = "scidavis-svg:";

class ThemeSvgEngine : public QIconEngine
{
public:
    explicit ThemeSvgEngine(const QString &name, const QByteArray &svg) : d_name(name), d_svg(svg) { }

    QIconEngine *clone() const override { return new ThemeSvgEngine(d_name, d_svg); }
    QString iconName() override { return QString::fromLatin1(kPrefix) + d_name; }
    QString key() const override { return QStringLiteral("scidavis-svg"); }

    QSize actualSize(const QSize &size, QIcon::Mode, QIcon::State) override { return size; }

    void paint(QPainter *painter, const QRect &rect, QIcon::Mode mode, QIcon::State state) override
    {
        const qreal dpr = painter->device() ? painter->device()->devicePixelRatio() : 1.0;
        const QPixmap pm = render(rect.size(), dpr, mode, state);
        painter->drawPixmap(rect, pm);
    }

    QPixmap pixmap(const QSize &size, QIcon::Mode mode, QIcon::State state) override
    {
        return render(size, 1.0, mode, state);
    }

    QPixmap scaledPixmap(const QSize &size, QIcon::Mode mode, QIcon::State state, qreal scale) override
    {
        return render(size, scale, mode, state);
    }

private:
    static QColor ink(QIcon::Mode mode)
    {
        const QPalette &pal = QApplication::palette();
        if (mode == QIcon::Disabled) {
            QColor c = pal.color(QPalette::Disabled, QPalette::ButtonText);
            return c;
        }
        if (mode == QIcon::Selected)
            return pal.color(QPalette::Active, QPalette::HighlightedText); // on the selection colour
        return pal.color(QPalette::Active, QPalette::ButtonText);
    }

    QPixmap render(const QSize &size, qreal dpr, QIcon::Mode mode, QIcon::State) const
    {
        const QColor c = ink(mode);
        const QSize px(qMax(1, qRound(size.width() * dpr)), qMax(1, qRound(size.height() * dpr)));
        const QString key = QString("scisvg/%1/%2x%3/%4/%5")
                                    .arg(d_name).arg(px.width()).arg(px.height())
                                    .arg(c.name(QColor::HexArgb)).arg(int(mode));
        QPixmap pm;
        if (QPixmapCache::find(key, &pm))
            return pm;
        QByteArray svg = d_svg;
        svg.replace("currentColor", c.name(QColor::HexRgb).toLatin1());
        if (mode == QIcon::Selected) {
            // the blue accent of the icons (header band, etc.) disappears on the blue selection: use the text colour
            svg.replace("#3d7fd9", c.name(QColor::HexRgb).toLatin1());
        }
        QSvgRenderer r(svg);
        pm = QPixmap(px);
        pm.fill(Qt::transparent);
        {
            QPainter p(&pm);
            p.setRenderHint(QPainter::Antialiasing);
            p.setRenderHint(QPainter::SmoothPixmapTransform);
            if (mode == QIcon::Disabled)
                p.setOpacity(0.55);
            r.render(&p, QRectF(QPointF(0, 0), QSizeF(px)));
        }
        pm.setDevicePixelRatio(dpr);
        QPixmapCache::insert(key, pm);
        return pm;
    }

    QString d_name;
    QByteArray d_svg;
};

// A raster icon that has no SVG twin (the originals kept on purpose): on the dark theme its dark
// lines are turned light (lightness flipped, hues kept), so it shows on every dark surface - menus,
// dialogs and tool bars alike.
class ThemeRasterEngine : public QIconEngine
{
public:
    explicit ThemeRasterEngine(const QString &name, const QString &file) : d_name(name), d_file(file) { }

    QIconEngine *clone() const override { return new ThemeRasterEngine(d_name, d_file); }
    QString iconName() override { return QString::fromLatin1(kPrefix) + d_name; }
    QString key() const override { return QStringLiteral("scidavis-raster"); }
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
        const bool dark = QApplication::palette().color(QPalette::Base).lightness() < 128;
        const QSize px(qMax(1, qRound(size.width() * scale)), qMax(1, qRound(size.height() * scale)));
        const QString key = QString("scirast/%1/%2x%3/%4/%5").arg(d_name).arg(px.width()).arg(px.height())
                                    .arg(dark).arg(int(mode));
        QPixmap pm;
        if (QPixmapCache::find(key, &pm))
            return pm;
        QPixmap src(d_file);
        if (src.isNull())
            return src;
        QImage img = src.scaled(px, Qt::KeepAspectRatio, Qt::SmoothTransformation)
                             .toImage().convertToFormat(QImage::Format_ARGB32);
        for (int y = 0; y < img.height(); ++y) {
            QRgb *line = reinterpret_cast<QRgb *>(img.scanLine(y));
            for (int x = 0; x < img.width(); ++x) {
                const int a = qAlpha(line[x]);
                if (!a)
                    continue;
                QColor c(line[x]);
                if (dark) {
                    int h, sat, l, al;
                    c.getHsl(&h, &sat, &l, &al);
                    c = QColor::fromHsl(h < 0 ? 0 : h, sat, 255 - l);
                }
                if (mode == QIcon::Disabled)
                    c.setAlpha(a * 55 / 100);
                else
                    c.setAlpha(a);
                line[x] = c.rgba();
            }
        }
        pm = QPixmap::fromImage(img);
        pm.setDevicePixelRatio(scale);
        QPixmapCache::insert(key, pm);
        return pm;
    }

private:
    QString d_name, d_file;
};
} // namespace

QIcon themeIcon(const QString &name, const QString &fallback)
{
    static QHash<QString, QByteArray> cache;
    auto it = cache.find(name);
    if (it == cache.end()) {
        QFile f(name.endsWith(".svg") ? name : ":/svg/" + name + ".svg"); // a file: icon of a plugin
        it = cache.insert(name, f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray());
    }
    if (it.value().isEmpty())
        return fallback.isEmpty() ? QIcon() : QIcon(new ThemeRasterEngine(name, fallback));
    return QIcon(new ThemeSvgEngine(name, it.value()));
}

bool isThemeIcon(const QIcon &icon)
{
    return icon.name().startsWith(QLatin1String(kPrefix));
}
