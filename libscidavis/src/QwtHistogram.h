/***************************************************************************
    File                 : QwtHistogram.h
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2006 by Ion Vasilief, Tilman Benkert
    Email (use @ for *)  : ion_vasilief*yahoo.fr, thzs*gmx.net
    Description          : Histogram class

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
#include "QwtBarCurve.h"

//! Histogram class
class QwtHistogram : public QwtBarCurve
{
public:
    QwtHistogram(Table *t, const QString &name, int startRow, int endRow);

    void copy(const QwtHistogram *h);

    QRectF boundingRect() const;

    void setBinning(bool autoBin, double size, double begin, double end);
    bool autoBinning() { return d_autoBin; };
    double begin() { return d_begin; };
    double end() { return d_end; };
    double binSize() { return d_bin_size; };

    virtual bool loadData();
    void initData(const QVector<double> &Y, int size);

    double mean() { return d_mean; };
    double standardDeviation() { return d_standard_deviation; };
    double minimum() { return d_min; };
    double maximum() { return d_max; };

private:
    void drawSeries(QPainter *painter, const QwtScaleMap &xMap, const QwtScaleMap &yMap, const QRectF &canvasRect, int from, int to) const override;

    bool d_autoBin;
    double d_bin_size = 1.0, d_begin = 0.0, d_end = 0.0;

    //! Variables storing statistical information
    double d_mean, d_standard_deviation, d_min, d_max;
};
