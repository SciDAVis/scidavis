/***************************************************************************
    File                 : Plot.h
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : Plot window class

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
#ifndef PLOT_H
#define PLOT_H

#include <QObject>
#include <QMap>

#include "QwtCompat.h"
#include <qwt_plot.h>
#include <qwt_plot_canvas.h>
#include <qwt_plot_renderer.h>
#include <qwt_plot_curve.h>
#include <qwt_plot_grid.h>
#include <qwt_plot_marker.h>

class Grid;

//! Plot window class
class Plot : public QwtPlot
{
    Q_OBJECT

public:
    Plot(QWidget *parent = 0, QString name = QString());

    enum LabelFormat { Automatic, Decimal, Scientific, Superscripts };

    Grid *grid() { return (Grid *)d_grid; };
    //! The canvas as a QwtPlotCanvas (QwtPlot::canvas() only returns a QWidget in Qwt 6).
    QwtPlotCanvas *plotCanvas() const { return static_cast<QwtPlotCanvas *>(const_cast<QWidget *>(canvas())); }
    QList<int> curveKeys() { return d_curves.keys(); };
    QList<QwtPlotItem *> curvesList() { return d_curves.values(); };

    int insertCurve(QwtPlotItem *c);
    //! Another curve in the place of this one: the lists of curves are in the order of the keys.
    void replaceCurve(int key, QwtPlotItem *c);
    void removeCurve(int index);

    int closestCurve(int xpos, int ypos, int &dist, int &point);
    QwtPlotCurve *curve(int index);
    QwtPlotItem *plotItem(int index) { return d_curves.value(index); };
    QMap<int, QwtPlotItem *> curves() { return d_curves; };

    QwtPlotMarker *marker(int index) { return d_markers.value(index); };
    QList<int> markerKeys() { return d_markers.keys(); };
    int insertMarker(QwtPlotMarker *m);
    void removeMarker(int index);

    QList<int> getMajorTicksType();
    void setMajorTicksType(int axis, int type);

    QList<int> getMinorTicksType();
    void setMinorTicksType(int axis, int type);

    int minorTickLength() const;
    int majorTickLength() const;
    void setTickLength(int minLength, int majLength);

    int axesLinewidth() const;
    void setAxesLinewidth(int width);

    void setAxisLabelFormat(int axis, char f, int prec);
    void axisLabelFormat(int axis, char &f, int &prec) const;

    int axisLabelFormat(int axis);
    int axisLabelPrecision(int axis);

    void printFrame(QPainter *painter, const QRect &rect) const;

    QColor frameColor();
    const QColor &paletteBackgroundColor() const;

    //! Paint the whole plot (frame included) into \a rect of \a painter.
    void print(QPainter *painter, const QRect &rect) const;

    bool axisValid(int axis) const { return isAxisValid(axis); }

    //! Widget margin around the plot (Qwt 6 has no QwtPlot::setMargin()).
    //! QFrame adds the width of the frame to the margins of the widget: here it is not counted.
    void setMargin(int d)
    {
        d += frameWidth();
        setContentsMargins(d, d, d, d);
    }
    int margin() const { return contentsMargins().left() - frameWidth(); }

protected:
    void drawItems(QPainter *painter, const QRectF &rect, const QwtScaleMap map[axisCnt]) const override;

    void drawInwardTicks(QPainter *painter, const QRectF &rect, const QwtScaleMap &map, int axis,
                         bool min, bool maj) const;
    Grid *d_grid;
    QMap<int, QwtPlotItem *> d_curves;
    QMap<int, QwtPlotMarker *> d_markers;

    int minTickLength, majTickLength;
    int marker_key;
    int curve_key;
};
#endif
