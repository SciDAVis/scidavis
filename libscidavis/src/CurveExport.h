/***************************************************************************
    File                 : CurveExport.h
    Description          : The curves of a layer as gnuplot and pgfplots need them
 ***************************************************************************/
#ifndef CURVE_EXPORT_H
#define CURVE_EXPORT_H

#include "QwtCompat.h"

#include <QBrush>
#include <QPen>
#include <QStringList>
#include <QVector>

class Graph;

//! What is drawn, in the units of the axes; free of the classes of the curves.
struct ExportCurve
{
    enum Kind {
        Line,
        StepsLate, //!< goes along x first, then up or down
        StepsEarly, //!< goes up or down first
        Sticks,
        Bars, //!< x is the middle of the bar, see barWidth
        HorizontalBars,
        YErrors, //!< low and high are the ends of the bars
        XErrors
    };
    Kind kind = Line;
    QString title;
    QVector<double> x, y, low, high;
    double barWidth = 0;
    QPen pen;
    QBrush brush;
    Symbol symbol;
    bool hasLine = false, hasSymbol = false;
    bool top = false, right = false; //!< the axes of the curve
};

//! The labels of an axis with dates, names or texts; an axis with numbers has none.
struct ExportTicks
{
    QVector<double> values;
    QStringList labels;
};

//! The visible curves in the order of drawing; the names of what has no counterpart go to `skipped`.
QList<ExportCurve> exportCurves(Graph *g, QStringList *skipped);
ExportTicks exportTicks(Graph *g, int axis);

#endif
