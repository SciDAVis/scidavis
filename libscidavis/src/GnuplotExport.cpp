/***************************************************************************
    File                 : GnuplotExport.cpp
    Description          : Export of a 2D layer to a gnuplot script (+ data files)
 ***************************************************************************/
#include <QStringConverter>
#include "GnuplotExport.h"
#include "CurveExport.h"
#include "ApplicationWindow.h"
#include "Graph.h"
#include "Plot.h"
#include "PlotCurve.h"
#include "Grid.h"

#include <qwt_plot_curve.h>
#include <qwt_symbol.h>
#include <qwt_scale_engine.h>
#include <qwt_scale_div.h>

#include <QCoreApplication>
#include <QDir>
#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QMessageBox>
#include <QProcess>
#include <QSettings>
#include <QStandardPaths>
#include <QTemporaryDir>
#include <QTextStream>

#include <memory>
#include <vector>

namespace {

QString sanitizeLine(const QString &s)
{
    QString t;
    t.reserve(s.size());
    for (const QChar ch : s) {
        const ushort u = ch.unicode();
        if (u == '\n' || u == '\r' || u == 0x2028 || u == 0x2029 || u == 0x0085 || u < 0x20
            || u == 0x7f)
            t += QLatin1Char(' ');
        else
            t += ch;
    }
    return t;
}

QString q(const QString &s) // single-quoted gnuplot string
{
    QString t = sanitizeLine(s);
    t.replace('\'', "''");
    return "'" + t + "'";
}

QString rgb(const QColor &c)
{
    return "'" + c.name() + "'";
}

int dashType(Qt::PenStyle s)
{
    switch (s) {
    case Qt::DashLine: return 2;
    case Qt::DotLine: return 3;
    case Qt::DashDotLine: return 4;
    case Qt::DashDotDotLine: return 5;
    default: return 1;
    }
}

int pointType(int style) // QwtSymbol::Style -> gnuplot pt (wxt/qt terminals)
{
    switch (style) {
    case QwtSymbol::Ellipse: return 7;
    case QwtSymbol::Rect: return 5;
    case QwtSymbol::Diamond: return 13;
    case QwtSymbol::Triangle:
    case QwtSymbol::UTriangle: return 9;
    case QwtSymbol::DTriangle: return 11;
    case QwtSymbol::Cross: return 1;
    case QwtSymbol::XCross: return 2;
    default: return 7;
    }
}

} // namespace

namespace GnuplotExport {

QString findGnuplot()
{
    QSettings &s = ApplicationWindow::getSettings();
    s.beginGroup("/Gnuplot");
    const QString configured = s.value("/Path").toString().trimmed();
    s.endGroup();
    if (!configured.isEmpty() && QFileInfo::exists(configured))
        return configured;
    return QStandardPaths::findExecutable("gnuplot");
}

bool write(Graph *g, const QString &pltPath, QString *err)
{
    auto fail = [&](const QString &m) {
        if (err)
            *err = m;
        return false;
    };
    if (!g)
        return fail("no layer");
    Plot *plot = g->plotWidget();
    const QFileInfo fi(pltPath);
    const QString base = fi.absolutePath() + "/" + fi.completeBaseName();

    QStringList skipped;
    const QList<ExportCurve> curves = exportCurves(g, &skipped);
    if (curves.isEmpty()) // before a file is made
        return fail(QObject::tr("The layer has no curves to export."));
    bool top = false, right = false;
    for (const ExportCurve &c : curves) {
        top = top || c.top;
        right = right || c.right;
    }

    QFile plt(pltPath);
    if (!plt.open(QIODevice::WriteOnly | QIODevice::Text))
        return fail(plt.errorString());
    QTextStream o(&plt);
    o.setEncoding(QStringConverter::Utf8);

    o << "# gnuplot script written by SciDAVis\n"
      << "# run: gnuplot -persist " << sanitizeLine(fi.fileName()) << "\n"
      << "# for a file instead of a window, uncomment and edit:\n"
      << "#set terminal pngcairo size 1000,700 font 'sans,11'\n"
      << "#set output '" << sanitizeLine(fi.completeBaseName()).replace('\'', "''") << ".png'\n"
      << "#set terminal pdfcairo size 15cm,10cm\n\n";
    o << "set encoding utf8\nset termoption noenhanced\n";

    const QString title = g->plotWidget()->title().text();
    if (!title.isEmpty())
        o << "set title " << q(title) << "\n";
    auto axis = [&](int id, const char *name) {
        const QString label = g->axisTitle(id);
        if (!label.trimmed().isEmpty())
            o << "set " << name << "label " << q(label) << "\n";
        const QwtScaleDiv d = plot->axisScaleDiv(id);
        o << "set " << name << "range [" << QString::number(d.lowerBound(), 'g', 12) << ":"
          << QString::number(d.upperBound(), 'g', 12) << "]\n";
        if (QwtScaleEngine *e = plot->axisScaleEngine(id))
            if (isLogEngine(e))
                o << "set logscale " << name << " 10\n";
        const ExportTicks ticks = exportTicks(g, id); // dates, names of months, texts
        if (!ticks.values.isEmpty()) {
            QStringList list;
            for (int i = 0; i < ticks.values.size(); i++)
                list << q(ticks.labels[i]) + " " + QString::number(ticks.values[i], 'g', 15);
            o << "set " << name << "tics (" << list.join(", ") << ")\n";
        }
        return !ticks.values.isEmpty();
    };
    // bars begin at zero, on a logarithmic axis at its end
    auto barBase = [&](int id) {
        const QwtScaleDiv d = plot->axisScaleDiv(id);
        return isLogEngine(plot->axisScaleEngine(id)) ? qMin(d.lowerBound(), d.upperBound()) : 0.0;
    };
    auto yBase = [&](bool r) { return barBase(r ? QwtPlot::yRight : QwtPlot::yLeft); };
    auto xBase = [&](bool t) { return barBase(t ? QwtPlot::xTop : QwtPlot::xBottom); };
    axis(QwtPlot::xBottom, "x");
    axis(QwtPlot::yLeft, "y");
    if (top) {
        o << "set xtics nomirror\n";
        if (!axis(QwtPlot::xTop, "x2"))
            o << "set x2tics\n";
    }
    if (right) {
        o << "set ytics nomirror\n";
        if (!axis(QwtPlot::yRight, "y2"))
            o << "set y2tics\n";
    }

    // grid: major / minor lines with the pens of the layer
    Grid *grid = plot->grid();
    if (grid) {
        auto lt = [&](int n, const QPen &p) {
            o << "set style line " << n << " lc rgb " << rgb(p.color()) << " lw "
              << QString::number(qMax(0.5, p.widthF()), 'g', 3) << " dt " << dashType(p.style())
              << "\n";
        };
        lt(101, grid->majPenX());
        lt(102, grid->minPenX());
        QStringList tics;
        if (grid->xEnabled())
            tics << "xtics";
        if (grid->yEnabled())
            tics << "ytics";
        if (grid->xMinEnabled())
            tics << "mxtics";
        if (grid->yMinEnabled())
            tics << "mytics";
        if (!tics.isEmpty()) {
            if (grid->xMinEnabled() || grid->yMinEnabled())
                o << "set mxtics\nset mytics\n";
            o << "set grid " << tics.join(' ') << " linestyle 101, linestyle 102\n";
        }
    }
    o << "set key top right\n\n";

    // curves
    QStringList plots;
    int n = 0;
    for (const ExportCurve &c : curves) {
        ++n;
        const QString dat = base + QString("_%1.dat").arg(n);
        QFile df(dat);
        if (!df.open(QIODevice::WriteOnly | QIODevice::Text))
            return fail(df.errorString());
        QTextStream d(&df);
        d.setEncoding(QStringConverter::Utf8);
        const bool bars = c.kind == ExportCurve::Bars || c.kind == ExportCurve::HorizontalBars;
        const bool errors = c.kind == ExportCurve::YErrors || c.kind == ExportCurve::XErrors;
        d << "# " << sanitizeLine(c.title) << "\n"
          << (bars ? "# x y left right bottom top\n" : errors ? "# x y low high\n" : "# x y\n");
        auto num = [](double v) { return QString::number(v, 'g', 15); };
        for (int i = 0; i < c.x.size(); ++i) {
            const double x = c.x[i], y = c.y[i], half = c.barWidth / 2;
            d << num(x) << " " << num(y);
            if (c.kind == ExportCurve::Bars)
                d << " " << num(x - half) << " " << num(x + half) << " " << num(yBase(c.right)) << " " << num(y);
            else if (c.kind == ExportCurve::HorizontalBars)
                d << " " << num(xBase(c.top)) << " " << num(x) << " " << num(y - half) << " " << num(y + half);
            else if (errors)
                d << " " << num(c.low[i]) << " " << num(c.high[i]);
            d << "\n";
        }
        d.flush();
        if (df.error() != QFileDevice::NoError)
            return fail(df.errorString());

        QString with, columns = "1:2";
        switch (c.kind) {
        case ExportCurve::Line:
            with = c.hasLine && c.hasSymbol ? "linespoints" : (c.hasSymbol ? "points" : "lines");
            break;
        case ExportCurve::StepsLate: with = "steps"; break;
        case ExportCurve::StepsEarly: with = "fsteps"; break;
        case ExportCurve::Sticks: with = "impulses"; break;
        case ExportCurve::Bars:
        case ExportCurve::HorizontalBars: with = "boxxyerror"; columns = "1:2:3:4:5:6"; break;
        case ExportCurve::YErrors: with = "yerrorbars"; columns = "1:2:3:4"; break;
        case ExportCurve::XErrors: with = "xerrorbars"; columns = "1:2:3:4"; break;
        }
        const QString file = q(QFileInfo(dat).fileName());
        const QString axes = QString("axes x%1y%2")
                                     .arg(QString::number(c.top ? 2 : 1),
                                          QString::number(c.right ? 2 : 1));
        const QString width = QString::number(qMax(0.5, c.pen.widthF()), 'g', 3);
        const QString title = errors ? QString("notitle") : "title " + q(c.title);
        const bool filled = c.brush.style() != Qt::NoBrush;
        if (bars) {
            const QString border = c.hasLine ? "border lc rgb " + rgb(c.pen.color()) : QString("noborder");
            plots << QString("%1 using %2 %3 with %4 lc rgb %5 lw %6 fs %7 %8 %9")
                             .arg(file, columns, axes, with, rgb(filled ? c.brush.color() : c.pen.color()), width,
                                  filled ? "solid" : "empty", border, title);
            continue;
        }
        if (filled && c.kind == ExportCurve::Line) // the area down to zero, under the line
            plots << QString("%1 using 1:2 %2 with filledcurves y=0 lc rgb %3 notitle").arg(file, axes, rgb(c.brush.color()));
        const bool points = c.hasSymbol && !errors;
        QString spec = QString("%1 using %2 %3 with %4 lc rgb %5 lw %6 dt %7")
                               .arg(file, columns, axes, with,
                                    rgb(c.hasLine || errors ? c.pen.color() : c.symbol.pen().color()),
                                    width, QString::number(dashType(c.pen.style())));
        const QString pt = QString(" pt %1 ps %2")
                                   .arg(QString::number(pointType(c.symbol.style())),
                                        QString::number(qMax(0.4, c.symbol.size().width() / 7.0), 'g', 3));
        if (errors)
            spec += " pt 0"; // a dot: the points belong to the curve
        else if (points && c.kind == ExportCurve::Line)
            spec += pt;
        plots << spec + " " + title;
        if (points && c.kind != ExportCurve::Line)
            plots << QString("%1 using 1:2 %2 with points lc rgb %3%4 notitle").arg(file, axes, rgb(c.symbol.pen().color()), pt);
    }
    o << "plot " << plots.join(", \\\n     ") << "\n";
    o.flush();
    if (plt.error() != QFileDevice::NoError)
        return fail(plt.errorString());
    if (err && !skipped.isEmpty())
        *err = QObject::tr("These curves cannot be exported and were left out: %1").arg(skipped.join(", "));
    return true;
}

void exportDialog(Graph *g, QWidget *parent)
{
    if (!g)
        return;
    QString path = QFileDialog::getSaveFileName(
            parent, QObject::tr("Export to gnuplot"), QString(), "gnuplot script (*.plt *.gp)");
    if (path.isEmpty())
        return;
    if (QFileInfo(path).suffix().isEmpty())
        path += ".plt";
    QString err;
    if (!write(g, path, &err))
        QMessageBox::critical(parent, QObject::tr("Export Error"), err);
    else if (!err.isEmpty())
        QMessageBox::information(parent, QObject::tr("Export to gnuplot"), err);
}

void openInGnuplot(Graph *g, QWidget *parent)
{
    if (!g)
        return;
    const QString exe = findGnuplot();
    if (exe.isEmpty()) {
        QMessageBox::warning(parent, QObject::tr("gnuplot not found"),
                             QObject::tr("gnuplot was not found in PATH.\nSet its location in "
                                         "Edit > Preferences > General > Application > gnuplot."));
        return;
    }
    // Per-call private QTemporaryDir kept alive for the session: prevents symlink races
    // and keeps multiple SciDAVis instances or plots from overwriting each other's script.
    static std::vector<std::unique_ptr<QTemporaryDir>> sessionDirs;
    auto tmp = std::make_unique<QTemporaryDir>(QDir::tempPath() + "/scidavis-gnuplot-XXXXXX");
    if (!tmp->isValid()) {
        QMessageBox::critical(parent, QObject::tr("Export Error"),
                              QObject::tr("Could not create a temporary directory: %1")
                                      .arg(tmp->errorString()));
        return;
    }
    const QString dir = tmp->path();
    const QString plt = dir + "/graph.plt";
    QString err;
    if (!write(g, plt, &err)) {
        QMessageBox::critical(parent, QObject::tr("Export Error"), err);
        return;
    }
    if (!err.isEmpty())
        QMessageBox::information(parent, QObject::tr("Export to gnuplot"), err);
    sessionDirs.push_back(std::move(tmp));
    QProcess::startDetached(exe, { "-persist", plt }, dir);
}

} // namespace GnuplotExport
