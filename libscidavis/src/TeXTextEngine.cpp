/***************************************************************************
    File                 : TeXTextEngine.cpp
    Description          : Qwt text engine: LaTeX formulas ($...$) in plot labels (via MicroTeX)
 ***************************************************************************/
#include "TeXTextEngine.h"

#include <qwt_text.h>

#include <QCoreApplication>
#include <qmath.h>
#include <QDir>
#include <QFile>
#include <QFont>
#include <QFontInfo>
#include <QFontMetricsF>
#include <QHash>
#include <QList>
#include <QPainter>
#include <memory>

#include "latex.h"
#include "render.h"
#include "platform/qt/graphic_qt.h"

namespace {

bool g_ready = false;

struct Seg
{
    bool math;
    QString s;
};

// Splits "Time $t$ (s)" into text / math pieces. "\$" is a literal dollar sign.
// Returns false when the dollar signs are not balanced (then the text is not treated as TeX).
bool split(const QString &text, QList<Seg> &out)
{
    QString cur;
    bool inMath = false;
    for (int i = 0; i < text.size(); ++i) {
        const QChar c = text[i];
        if (c == '\\' && i + 1 < text.size() && text[i + 1] == '$' && !inMath) {
            cur += '$';
            ++i;
        } else if (c == '$') {
            if (!cur.isEmpty() || inMath)
                out.append({ inMath, cur });
            cur.clear();
            inMath = !inMath;
        } else {
            cur += c;
        }
    }
    if (inMath)
        return false;
    if (!cur.isEmpty())
        out.append({ false, cur });
    return true;
}

struct Item
{
    bool math = false;
    QString text;
    std::shared_ptr<tex::TeXRender> render;
    qreal w = 0, asc = 0, desc = 0;
};

struct Layout
{
    QList<Item> items;
    qreal w = 0, asc = 0, desc = 0;
    QFont font;
};

std::shared_ptr<tex::TeXRender> mathRender(const QString &formula, float px)
{
    static QHash<QString, std::shared_ptr<tex::TeXRender>> cache;
    const QString key = QString::number(px, 'f', 2) + QLatin1Char('|') + formula;
    auto it = cache.constFind(key);
    if (it != cache.constEnd())
        return it.value();
    if (cache.size() > 256)
        cache.clear(); // active Layouts keep shared_ptr references alive until draw() finishes
    std::shared_ptr<tex::TeXRender> r;
    try {
        r.reset(tex::LaTeX::parse(formula.toStdWString(), 100000, px, px / 3.f, 0xff000000));
    } catch (...) {
        r.reset(); // bad TeX: fall back to showing the source text
    }
    cache.insert(key, r);
    return r;
}

Layout makeLayout(const QFont &font, const QString &text, const QPaintDevice *dev)
{
    Layout L;
    L.font = dev ? QFont(font, const_cast<QPaintDevice *>(dev)) : font;
    const float px = qMax(1, QFontInfo(L.font).pixelSize());
    const QFontMetricsF fm(L.font);

    QList<Seg> segs;
    if (!split(text, segs))
        segs.append({ false, text });

    for (const Seg &sg : segs) {
        Item it;
        if (sg.math) {
            it.render = mathRender(sg.s, px);
            if (it.render) {
                it.math = true;
                it.w = it.render->getWidth();
                const qreal h = it.render->getHeight(), d = it.render->getDepth();
                it.asc = h - d;
                it.desc = d;
            } else { // unparsable: show it literally
                it.text = QLatin1Char('$') + sg.s + QLatin1Char('$');
            }
        } else {
            it.text = sg.s;
        }
        if (!it.math) {
            it.w = fm.horizontalAdvance(it.text);
            it.asc = fm.ascent();
            it.desc = fm.descent();
        }
        L.w += it.w;
        L.asc = qMax(L.asc, it.asc);
        L.desc = qMax(L.desc, it.desc);
        L.items.append(it);
    }
    return L;
}

} // namespace

void TeXTextEngine::install()
{
    const QString res = QDir(QCoreApplication::applicationDirPath()).filePath("res");
    if (!QFile::exists(res + "/fonts"))
        return; // no MicroTeX resources: labels stay plain text
    try {
        tex::LaTeX::init(res.toStdString());
    } catch (...) {
        return;
    }
    g_ready = true;
    QwtText::setTextEngine(QwtText::TeXText, new TeXTextEngine);
}

bool TeXTextEngine::mightRender(const QString &text) const
{
    if (!g_ready || !text.contains('$'))
        return false;
    QList<Seg> segs;
    if (!split(text, segs))
        return false;
    for (const Seg &s : segs)
        if (s.math)
            return true;
    return false;
}

QSizeF TeXTextEngine::textSize(const QFont &font, int, const QString &text) const
{
    const Layout L = makeLayout(font, text, nullptr);
    return QSizeF(qCeil(L.w), qCeil(L.asc + L.desc));
}

double TeXTextEngine::heightForWidth(const QFont &font, int flags, const QString &text,
                                     double) const
{
    return textSize(font, flags, text).height();
}

void TeXTextEngine::textMargins(const QFont &, const QString &, double &left, double &right,
                                double &top, double &bottom) const
{
    left = right = top = bottom = 0;
}

void TeXTextEngine::draw(QPainter *painter, const QRectF &rect, int flags,
                         const QString &text) const
{
    const Layout L = makeLayout(painter->font(), text, painter->device());
    const qreal total = L.asc + L.desc;

    qreal x = rect.left();
    if (flags & Qt::AlignRight)
        x = rect.right() - L.w;
    else if (flags & Qt::AlignHCenter)
        x = rect.left() + (rect.width() - L.w) / 2;

    qreal y = rect.top();
    if (flags & Qt::AlignBottom)
        y = rect.bottom() - total;
    else if (flags & Qt::AlignVCenter)
        y = rect.top() + (rect.height() - total) / 2;
    const qreal baseline = y + L.asc;

    painter->save();
    painter->setRenderHint(QPainter::Antialiasing, true);
    painter->setFont(L.font);
    const QColor c = painter->pen().color();
    const tex::color argb = (tex::color(c.alpha()) << 24) | (tex::color(c.red()) << 16)
            | (tex::color(c.green()) << 8) | tex::color(c.blue());
    for (const Item &it : L.items) {
        if (it.math) {
            it.render->setForeground(argb);
            painter->save(); // the MicroTeX backend leaves font/transform/pen modified
            {
                tex::Graphics2D_qt g2(painter);
                it.render->draw(g2, qRound(x), qRound(baseline - it.asc));
            }
            painter->restore();
        } else {
            painter->drawText(QPointF(x, baseline), it.text);
        }
        x += it.w;
    }
    painter->restore();
}
