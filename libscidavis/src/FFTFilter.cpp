/***************************************************************************
    File                 : FFTFilter.cpp
    Project              : SciDAVis
    --------------------------------------------------------------------
    Copyright            : (C) 2007 by Ion Vasilief
    Email (use @ for *)  : ion_vasilief*yahoo.fr
    Description          : Numerical FFT filtering of data sets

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
#include "FFTFilter.h"

#include <QMessageBox>
#include <QLocale>

#include <gsl/gsl_fft_halfcomplex.h>

#include <algorithm>
#include <cmath>

FFTFilter::FFTFilter(ApplicationWindow *parent, Graph *g, const QString &curveTitle, int m)
    : Filter(parent, g)
{
    d_sort_data = true;
    setDataFromCurve(curveTitle);
    init(m);
}

FFTFilter::FFTFilter(ApplicationWindow *parent, Graph *g, const QString &curveTitle, double start,
                     double end, int m)
    : Filter(parent, g)
{
    d_sort_data = true;
    setDataFromCurve(curveTitle, start, end);
    init(m);
}

void FFTFilter::init(int m)
{
    setObjectName(tr("FFT") + tr("Filtered"));
    setFilterType(m);
    d_points = d_x.size();
    d_offset = true;
    d_low_freq = 0;
    d_high_freq = 0;
}

void FFTFilter::setFilterType(int type)
{
    if (type < 1 || type > 4) {
        QMessageBox::critical((ApplicationWindow *)parent(), tr("SciDAVis") + " - " + tr("Error"),
                              tr("Unknown filter type. Valid values are: 1 - Low pass, 2 - High "
                                 "Pass, 3 - Band Pass, 4 - Band block."));
        d_init_err = true;
        return;
    }
    d_filter_type = (FilterType)type;
}

void FFTFilter::setCutoff(double f)
{
    if (d_filter_type > 2 && d_low_freq == f)
        return;

    d_low_freq = f;
}

void FFTFilter::setBand(double lowFreq, double highFreq)
{
    if (d_filter_type < 3)
        return;
    else if (lowFreq == highFreq) {
        QMessageBox::critical((ApplicationWindow *)parent(), tr("SciDAVis") + " - " + tr("Error"),
                              tr("Please enter different values for the band limits."));
        d_init_err = true;
        return;
    }

    if (lowFreq > highFreq) {
        d_low_freq = highFreq;
        d_high_freq = lowFreq;
    } else {
        d_low_freq = lowFreq;
        d_high_freq = highFreq;
    }
}

void FFTFilter::calculateOutputData(std::vector<double>& x, std::vector<double>& y)
{
    const size_t n = d_x.size();
    // the range may have been changed after the constructor
    d_points = static_cast<int>(n);
    x.resize(n);
    y.resize(n);

    // n points have n - 1 steps between them
    const double delta = (d_x.back() - d_x.front()) / (n - 1);

    // Evenly spaced data are used as they are: interpolation would damp the high frequencies.
    // The tolerance covers x values that were rounded when they were written.
    bool even = true;
    for (size_t i = 0; i < n && even; i++)
        even = std::abs(d_x[i] - (d_x.front() + i * delta)) <= 1e-3 * delta;

    if (even) {
        x = d_x;
        y = d_y;
    } else { // interpolate y to even spacing
        for (size_t i = 0, j = 0; j < n; j++) {
            const double xi = std::min(d_x.front() + j * delta, d_x.back());
            x[j] = xi;
            while (i + 2 < n && xi > d_x[i + 1])
                i++;
            if (d_x[i + 1] != d_x[i])
                y[j] = ((d_x[i + 1] - xi) * d_y[i] + (xi - d_x[i]) * d_y[i + 1])
                        / (d_x[i + 1] - d_x[i]);
            else
                y[j] = d_y[i];
        }
    }

    // n samples, each one step long, make one period
    const double df = 1.0 / (n * delta);
    // Compares the frequency of the i-th coefficient (half-complex order) with f: -1, 0 or 1.
    // A rounding error must not decide on which side of the limit a frequency lies.
    auto compare = [df](size_t i, double f) {
        const double diff = ((i + 1) / 2) * df - f;
        return std::abs(diff) <= 1e-6 * df ? 0 : (diff < 0 ? -1 : 1);
    };

    gsl_fft_real_workspace *work = gsl_fft_real_workspace_alloc(n);
    gsl_fft_real_wavetable *real = gsl_fft_real_wavetable_alloc(n);

    gsl_fft_real_transform(y.data(), 1, n, real, work);
    gsl_fft_real_wavetable_free(real);

    d_explanation = QLocale().toString(d_low_freq) + " ";
    if (d_filter_type > 2)
        d_explanation += tr("to") + " " + QLocale().toString(d_high_freq) + " ";
    d_explanation += tr("Hz") + " ";

    switch ((int)d_filter_type) {
    case 1: // low pass
        d_explanation += tr("Low Pass FFT Filter");
        for (size_t i = 0; i < n; i++)
            if (compare(i, d_low_freq) > 0)
                y[i] = 0;
        break;

    case 2: // high pass
        d_explanation += tr("High Pass FFT Filter");
        for (size_t i = 0; i < n; i++)
            if (compare(i, d_low_freq) < 0)
                y[i] = 0;
        break;

    case 3: // band pass
        d_explanation += tr("Band Pass FFT Filter");
        for (size_t i = d_offset ? 1 : 0; i < n; i++)
            if (compare(i, d_low_freq) <= 0 || compare(i, d_high_freq) >= 0)
                y[i] = 0;
        break;

    case 4: // band block
        d_explanation += tr("Band Block FFT Filter");

        if (!d_offset)
            y[0] = 0; // substract DC offset

        for (size_t i = 1; i < n; i++)
            if (compare(i, d_low_freq) > 0 && compare(i, d_high_freq) < 0)
                y[i] = 0;
        break;
    }

    gsl_fft_halfcomplex_wavetable *hc = gsl_fft_halfcomplex_wavetable_alloc(n);
    gsl_fft_halfcomplex_inverse(y.data(), 1, n, hc, work);
    gsl_fft_halfcomplex_wavetable_free(hc);
    gsl_fft_real_workspace_free(work);
}
