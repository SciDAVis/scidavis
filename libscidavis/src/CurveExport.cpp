/***************************************************************************
    File                 : CurveExport.cpp
    Description          : The curves of a layer as gnuplot and pgfplots need them
 ***************************************************************************/
#include "CurveExport.h"
#include "Graph.h"
#include "Plot.h"
#include "PlotCurve.h"
#include "QwtBarCurve.h"
#include "QwtErrorPlotCurve.h"
#include "QwtHistogram.h"

#include <qwt_plot_curve.h>
#include <qwt_scale_div.h>
#include <qwt_scale_draw.h>

#include <cmath>

// the least distance of two neighbours, as the program draws the bars
static double leastStep(const QVector<double> &v, double span)
{
    double step = 0;
    for (int i = 1; i < v.size(); i++) {
        const double d = std::fabs(v[i] - v[i - 1]);
        if (i == 1 || d < step)
            step = d;
    }
    return v.size() < 2 ? span / 5 : step;
}

QList<ExportCurve> exportCurves(Graph *g, QStringList *skipped)
{
    QList<ExportCurve> result;
    Plot *plot = g->plotWidget();
    for (int key : plot->curveKeys()) {
        QwtPlotItem *item = plot->plotItem(key);
        if (!item || !item->isVisible())
            continue;
        QwtPlotCurve *c = plot->curve(key);
        if (!c) {
            *skipped << item->title().text(); // a map
            continue;
        }
        if (c->dataSize() < 1)
            continue;
        auto *pc = dynamic_cast<PlotCurve *>(c);
        const int type = pc ? pc->type() : int(Graph::Line);
        if (type == Graph::Pie || type == Graph::Box || type == Graph::VectXYXY || type == Graph::VectXYAM) {
            *skipped << c->title().text();
            continue;
        }

        ExportCurve e;
        e.title = c->title().text();
        e.pen = c->pen();
        e.brush = c->brush();
        e.symbol = curveSymbol(c);
        e.hasSymbol = e.symbol.style() != QwtSymbol::NoSymbol;
        e.hasLine = c->style() != QwtPlotCurve::NoCurve && e.pen.style() != Qt::NoPen;
        e.top = c->xAxis() == QwtPlot::xTop;
        e.right = c->yAxis() == QwtPlot::yRight;
        for (int i = 0; i < int(c->dataSize()); i++) {
            e.x << curveX(c, i);
            e.y << curveY(c, i);
        }
        auto span = [&](int axis) {
            const QwtScaleDiv div = plot->axisScaleDiv(axis);
            return std::fabs(div.upperBound() - div.lowerBound());
        };

        if (auto *err = dynamic_cast<QwtErrorPlotCurve *>(c)) {
            const bool horizontal = err->xErrors();
            e.kind = horizontal ? ExportCurve::XErrors : ExportCurve::YErrors;
            double dx = 0, dy = 0; // on bars that are moved aside
            if (DataCurve *master = err->masterCurve()) {
                if (master->type() == Graph::VerticalBars)
                    dx = static_cast<QwtBarCurve *>(master)->dataOffset();
                else if (master->type() == Graph::HorizontalBars)
                    dy = static_cast<QwtBarCurve *>(master)->dataOffset();
            }
            for (int i = 0; i < e.x.size(); i++) {
                e.x[i] += dx;
                e.y[i] += dy;
                const double v = horizontal ? e.x[i] : e.y[i], size = err->errorValue(i);
                e.low << (err->minusSide() ? v - size : v);
                e.high << (err->plusSide() ? v + size : v);
            }
        } else if (auto *histogram = dynamic_cast<QwtHistogram *>(c)) {
            e.kind = ExportCurve::Bars;
            const double bin = leastStep(e.x, span(c->xAxis()));
            e.barWidth = bin * (1 - histogram->gap() * 0.01);
            for (double &x : e.x)
                x += bin / 2 + histogram->offset() * 0.01 * e.barWidth;
        } else if (auto *bars = dynamic_cast<QwtBarCurve *>(c)) {
            const bool horizontal = bars->orientation() == QwtBarCurve::Horizontal;
            e.kind = horizontal ? ExportCurve::HorizontalBars : ExportCurve::Bars;
            QVector<double> &along = horizontal ? e.y : e.x;
            e.barWidth = leastStep(along, span(horizontal ? c->yAxis() : c->xAxis())) * (1 - bars->gap() * 0.01);
            for (double &v : along)
                v += bars->offset() * 0.01 * e.barWidth;
        } else if (c->style() == QwtPlotCurve::Steps)
            e.kind = c->testCurveAttribute(QwtPlotCurve::Inverted) ? ExportCurve::StepsLate : ExportCurve::StepsEarly;
        else if (c->style() == QwtPlotCurve::Sticks)
            e.kind = ExportCurve::Sticks;
        result << e;
    }
    return result;
}

ExportTicks exportTicks(Graph *g, int axis)
{
    ExportTicks ticks;
    if (g->axesType()[axis] == Graph::AxisType::Numeric)
        return ticks;
    const QwtScaleDraw *draw = g->plotWidget()->axisScaleDraw(axis);
    const QwtScaleDiv div = g->plotWidget()->axisScaleDiv(axis);
    for (double v : div.ticks(QwtScaleDiv::MajorTick))
        if (div.contains(v)) {
            ticks.values << v;
            ticks.labels << draw->label(v).text();
        }
    return ticks;
}
