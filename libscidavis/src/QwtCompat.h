/***************************************************************************
    File                 : QwtCompat.h
    Description          : includes and small helpers shared by all code that talks to Qwt 6.3
 ***************************************************************************/
#ifndef QWTCOMPAT_H
#define QWTCOMPAT_H

#include <QPalette>
#include <qwt_global.h>
#include <qwt_math.h>
#include <qwt_text.h>
#include <qwt_interval.h>
#include <qwt_scale_div.h>
#include <qwt_scale_map.h>
#include <qwt_scale_draw.h>
#include <qwt_scale_engine.h>
#include <qwt_scale_widget.h>
#include <qwt_symbol.h>
#include <qwt_painter.h>
#include <qwt_plot.h>
#include <qwt_plot_item.h>
#include <qwt_plot_curve.h>
#include <qwt_plot_canvas.h>
#include <qwt_plot_layout.h>
#include <qwt_plot_marker.h>
#include <qwt_plot_renderer.h>
#include <qwt_series_data.h>
#include <qwt_transform.h>
#include <qwt_color_map.h>
#include <QSharedPointer>
#include <QPen>
#include <QBrush>
#include <QFont>
#include <QPainter>
#include <QPointF>
#include <QRectF>
#include <QVector>

//! A copyable value wrapper around QwtLinearColorMap (which is not copyable in Qwt 6).
//! Copies are deep and independent; clone() gives Qwt an object it may own.
class LinearColorMap
{
public:
    LinearColorMap() : d(new QwtLinearColorMap()) {}
    LinearColorMap(const QColor &c1, const QColor &c2, QwtColorMap::Format f = QwtColorMap::RGB)
        : d(new QwtLinearColorMap(c1, c2, f))
    {
    }
    LinearColorMap(const LinearColorMap &o) : d(o.clone()) {}
    LinearColorMap &operator=(const LinearColorMap &o)
    {
        if (this != &o)
            d.reset(o.clone());
        return *this;
    }

    QColor color1() const { return d->color1(); }
    QColor color2() const { return d->color2(); }
    QwtLinearColorMap::Mode mode() const { return d->mode(); }
    void setMode(QwtLinearColorMap::Mode m) { d->setMode(m); }
    void addColorStop(double value, const QColor &c) { d->addColorStop(value, c); }
    QVector<double> colorStops() const { return d->colorStops(); }
    QRgb rgb(const QwtInterval &i, double v) const { return d->rgb(i, v); }

    //! A new, independent QwtLinearColorMap (the caller, or Qwt, owns it).
    QwtLinearColorMap *clone() const
    {
        QwtLinearColorMap *m = new QwtLinearColorMap(d->color1(), d->color2(), d->format());
        m->setMode(d->mode());
        const QVector<double> stops = d->colorStops();
        for (int i = 1; i < stops.size() - 1; ++i)
            m->addColorStop(stops[i], QColor::fromRgba(d->rgb(QwtInterval(0, 1), stops[i])));
        return m;
    }

private:
    QSharedPointer<QwtLinearColorMap> d;
};

//! A copyable QwtSymbol (the Qwt 6 one is not); Qwt itself gets a heap copy with clone().
class Symbol : public QwtSymbol
{
public:
    Symbol() : QwtSymbol(QwtSymbol::NoSymbol) {}
    Symbol(QwtSymbol::Style style, const QBrush &brush, const QPen &pen, const QSize &size)
        : QwtSymbol(style, brush, pen, size)
    {
    }
    Symbol(const QwtSymbol &o) : QwtSymbol(o.style(), o.brush(), o.pen(), o.size()) {}
    Symbol(const Symbol &o) : QwtSymbol(o.style(), o.brush(), o.pen(), o.size()) {}
    Symbol &operator=(const Symbol &o)
    {
        setStyle(o.style());
        setBrush(o.brush());
        setPen(o.pen());
        setSize(o.size());
        return *this;
    }
    Symbol *clone() const { return new Symbol(*this); }
};

//! True for a logarithmic axis (Qwt 5: transformation()->type() == Log10).
inline bool isLogEngine(const QwtScaleEngine *e)
{
    return e && dynamic_cast<const QwtLogScaleEngine *>(e) != nullptr;
}
inline bool isLogMap(const QwtScaleMap &m)
{
    return dynamic_cast<const QwtLogTransform *>(m.transformation()) != nullptr;
}

//! Symbol of a curve as a value (NoSymbol when the curve has none).
inline Symbol curveSymbol(const QwtPlotCurve *c)
{
    const QwtSymbol *s = c ? c->symbol() : nullptr;
    return s ? Symbol(*s) : Symbol();
}
//! Sample access in the style of Qwt 5 (QwtPlotCurve::x(i), y(i)).
inline double curveX(const QwtPlotCurve *c, int i) { return c->sample(i).x(); }
inline double curveY(const QwtPlotCurve *c, int i) { return c->sample(i).y(); }

// Curve styles are stored in project files and used by the dialogs as plain numbers with the Qwt 5
// numbering (0 none, 1 lines, 2 sticks, 3 steps, 4 dots); Qwt 6 shifted them by one.
inline int curveStyleToInt(QwtPlotCurve::CurveStyle s)
{
    return s == QwtPlotCurve::UserCurve ? int(s) : int(s) + 1;
}
inline QwtPlotCurve::CurveStyle curveStyleFromInt(int i)
{
    return i == int(QwtPlotCurve::UserCurve) ? QwtPlotCurve::UserCurve
                                             : QwtPlotCurve::CurveStyle(i - 1);
}

// A plot is "paper": dark text on white, also in the dark UI theme (Qt 6 would otherwise hand the
// plot and its axes the dark palette of the application).
inline QPalette paperPalette()
{
    QPalette p;
    p.setColor(QPalette::Window, Qt::white);
    p.setColor(QPalette::Base, Qt::white);
    p.setColor(QPalette::WindowText, Qt::black);
    p.setColor(QPalette::Text, Qt::black);
    p.setColor(QPalette::ButtonText, Qt::black);
    p.setColor(QPalette::Button, QColor(240, 240, 240));
    p.setColor(QPalette::ToolTipText, Qt::black);
    return p;
}

#endif
