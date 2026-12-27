/***************************************************************************
    File                 : PgfplotsExport.cpp
    Description          : Export of a 2D layer to a standalone pgfplots document
 ***************************************************************************/
#include <QStringConverter>
#include "PgfplotsExport.h"
#include "CurveExport.h"
#include <QMap>
#include "Graph.h"
#include "Plot.h"
#include "PlotCurve.h"
#include "Grid.h"

#include <qwt_plot_curve.h>
#include <qwt_symbol.h>
#include <qwt_scale_engine.h>
#include <qwt_scale_div.h>

#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QMessageBox>
#include <QTextStream>

namespace {

// LaTeX text: keep $...$ as the user typed it, escape everything else
QString tex(const QString &s)
{
    QString out;
    bool math = false;
    // Count unescaped '$' first: unmatched '$' should be escaped rather than breaking LaTeX
    int unescapedDollars = 0;
    for (int i = 0; i < s.size(); ++i) {
        if (s[i] == '\\' && i + 1 < s.size() && s[i + 1] == '$') {
            ++i;
            continue;
        }
        if (s[i] == '$')
            ++unescapedDollars;
    }
    const bool allowMath = (unescapedDollars >= 2 && (unescapedDollars % 2 == 0));
    for (int i = 0; i < s.size(); ++i) {
        const QChar c = s[i];
        if (!math && c == '\\' && i + 1 < s.size() && s[i + 1] == '$') {
            out += "\\$";
            ++i;
        } else if (allowMath && c == '$') {
            math = !math;
            out += c;
        } else if (math) {
            out += c;
        } else {
            switch (c.unicode()) {
            case '_': case '%': case '&': case '#': case '{': case '}':
                out += QString("\\") + c; break;
            case '^': out += "\\^{}"; break;
            case '~': out += "\\~{}"; break;
            case '\\': out += "\\textbackslash{}"; break;
            case '$': out += "\\$"; break;
            default: out += c;
            }
        }
    }
    return out;
}

QString num(double v, int prec = 3)
{
    return QString::number(v, 'g', prec);
}

QString colorName(int n) { return QString("sdcolor%1").arg(n); }

QString dash(Qt::PenStyle s)
{
    switch (s) {
    case Qt::DashLine: return "dashed";
    case Qt::DotLine: return "dotted";
    case Qt::DashDotLine: return "dash dot";
    case Qt::DashDotDotLine: return "dash dot dot";
    default: return "solid";
    }
}

QString mark(int style)
{
    switch (style) {
    case QwtSymbol::Ellipse: return "*";
    case QwtSymbol::Rect: return "square*";
    case QwtSymbol::Diamond: return "diamond*";
    case QwtSymbol::Triangle:
    case QwtSymbol::UTriangle: return "triangle*";
    case QwtSymbol::DTriangle: return "triangle*";
    case QwtSymbol::Cross: return "+";
    case QwtSymbol::XCross: return "x";
    default: return "*";
    }
}

QString tableName(int n) // \sdtableA, \sdtableB ... (control sequences cannot contain digits)
{
    QString s;
    do {
        s.prepend(QChar('A' + n % 26));
        n = n / 26 - 1;
    } while (n >= 0);
    return "\\sdtable" + s;
}

// which axes the curve belongs to: 0 is left and bottom
int pair(const ExportCurve &c) { return (c.top ? 1 : 0) + (c.right ? 2 : 0); }

} // namespace

namespace PgfplotsExport {

bool write(Graph *g, const QString &texPath, QString *err)
{
    auto fail = [&](const QString &m) {
        if (err)
            *err = m;
        return false;
    };
    if (!g)
        return fail("no layer");
    Plot *plot = g->plotWidget();
    const QFileInfo fi(texPath);
    const QString base = fi.absolutePath() + "/" + fi.completeBaseName();

    QStringList skipped;
    const QList<ExportCurve> curves = exportCurves(g, &skipped);
    if (curves.isEmpty())
        return fail(QObject::tr("The layer has no curves to export."));

    QStringList colorDefs, tables;
    // the axes left and bottom, then a second pair above it for curves of the right or top axis
    QMap<int, QStringList> plots;
    int n = 0;
    for (const ExportCurve &c : curves) {
        const bool errors = c.kind == ExportCurve::YErrors || c.kind == ExportCurve::XErrors;
        const bool bars = c.kind == ExportCurve::Bars || c.kind == ExportCurve::HorizontalBars;
        const QString datName = fi.completeBaseName() + QString("_%1.dat").arg(n + 1);
        QFile df(base + QString("_%1.dat").arg(n + 1));
        if (!df.open(QIODevice::WriteOnly | QIODevice::Text))
            return fail(df.errorString());
        QTextStream d(&df);
        d << (errors ? "x y minus plus\n" : "x y\n");
        for (int i = 0; i < c.x.size(); ++i) {
            d << QString::number(c.x[i], 'g', 15) << " " << QString::number(c.y[i], 'g', 15);
            if (errors) {
                const double v = c.kind == ExportCurve::XErrors ? c.x[i] : c.y[i];
                d << " " << QString::number(v - c.low[i], 'g', 15) << " " << QString::number(c.high[i] - v, 'g', 15);
            }
            d << "\n";
        }
        d.flush();
        if (df.error() != QFileDevice::NoError)
            return fail(df.errorString());
        df.close();

        const QColor col = c.hasLine || errors ? c.pen.color() : c.symbol.pen().color();
        colorDefs << QString("\\definecolor{%1}{HTML}{%2}").arg(colorName(n), col.name().mid(1).toUpper());
        tables << QString("\\pgfplotstableread{%1}%2").arg(datName, tableName(n));
        const bool filled = c.brush.style() != Qt::NoBrush && !errors;
        if (filled)
            colorDefs << QString("\\definecolor{%1fill}{HTML}{%2}").arg(colorName(n), c.brush.color().name().mid(1).toUpper());

        QStringList opt;
        opt << "color=" + colorName(n);
        const QString width = QString("line width=%1pt").arg(num(qMax(0.3, c.pen.widthF() * 0.75)));
        if (errors) {
            const char *dir = c.kind == ExportCurve::XErrors ? "x" : "y";
            opt << "only marks" << "mark=none" << "forget plot"
                << QString("error bars/.cd, %1 dir=both, %1 explicit, error bar style={%2}, error mark options={%2, mark size=2pt, rotate=90}")
                           .arg(dir, width);
            plots[pair(c)] << QString("\\addplot[%1] table[x=x, y=y, %2 error minus=minus, %2 error plus=plus] {%3};")
                                     .arg(opt.join(", "), dir, tableName(n));
            ++n;
            continue;
        }
        if (c.hasLine || bars) {
            opt << width << dash(c.pen.style());
            switch (c.kind) {
            case ExportCurve::StepsLate: opt << "const plot"; break;
            case ExportCurve::StepsEarly: opt << "const plot mark right"; break;
            case ExportCurve::Sticks: opt << "ycomb"; break;
            case ExportCurve::Bars:
            case ExportCurve::HorizontalBars:
                opt << (c.kind == ExportCurve::Bars ? "ybar" : "xbar") << "bar shift=0pt"
                    << "bar width=" + QString::number(c.barWidth, 'f', 8);
                if (!c.hasLine)
                    opt << "draw=none";
                break;
            default: break;
            }
        } else {
            opt << "only marks";
        }
        if (filled)
            opt << QString("fill=%1fill").arg(colorName(n));
        if (c.hasSymbol && !bars) {
            opt << "mark=" + mark(c.symbol.style());
            opt << QString("mark size=%1pt").arg(num(qMax(0.8, c.symbol.size().width() * 0.375), 2));
            QStringList mo = { "solid" };
            if (c.symbol.style() == QwtSymbol::DTriangle)
                mo << "rotate=180";
            opt << "mark options={" + mo.join(", ") + "}";
        } else {
            opt << "mark=none";
        }
        const QString options = opt.join(", ");
        QString plot = QString("\\addplot[%1] table[x=x, y=y] {%2}%3;")
                               .arg(options, tableName(n), filled && !bars ? " \\closedcycle" : "");
        const QString entry = "\n\\addlegendentry{" + tex(c.title) + "}";
        if (pair(c) == 0)
            plot += entry;
        else // one legend for all axes
            plots[0] << QString("\\addlegendimage{%1}").arg(options) + entry;
        plots[pair(c)] << plot;
        ++n;
    }

    QStringList ax;
    // no width= / height=: a standalone figure takes the size pgfplots gives it, and whoever uses the
    // file (\pgfplotsset, or the options of the axis) decides otherwise
    const QString title = plot->title().text();
    if (!title.isEmpty())
        ax << "title={" + tex(title) + "}";
    auto scale = [&](QStringList &ax, int axis, const char *nm) {
        const QString label = g->axisTitle(axis);
        if (!label.trimmed().isEmpty())
            ax << QString("%1label={%2}").arg(nm, tex(label));
        const QwtScaleDiv d = plot->axisScaleDiv(axis);
        const double lo = d.lowerBound(), hi = d.upperBound();
        ax << QString("%1min=%2").arg(nm, QString::number(qMin(lo, hi), 'g', 12));
        ax << QString("%1max=%2").arg(nm, QString::number(qMax(lo, hi), 'g', 12));
        if (lo > hi)
            ax << QString("%1 dir=reverse").arg(nm);
        if (QwtScaleEngine *e = plot->axisScaleEngine(axis))
            if (isLogEngine(e))
                ax << QString("%1mode=log").arg(nm);
        const ExportTicks ticks = exportTicks(g, axis); // dates, names of months, texts
        if (!ticks.values.isEmpty()) {
            QStringList values, labels;
            for (double v : ticks.values)
                values << QString::number(v, 'g', 15);
            for (const QString &t : ticks.labels)
                labels << "{" + tex(t) + "}";
            ax << QString("%1tick={%2}").arg(nm, values.join(",")) << QString("%1ticklabels={%2}").arg(nm, labels.join(","));
        }
    };
    scale(ax, QwtPlot::xBottom, "x");
    scale(ax, QwtPlot::yLeft, "y");
    bool top = false, right = false;
    for (const ExportCurve &c : curves) {
        top = top || c.top;
        right = right || c.right;
    }
    if (right)
        ax << "axis y line*=left";
    if (top)
        ax << "axis x line*=bottom";

    // grid as set in SciDAVis: major / minor lines per axis with their pens
    if (Grid *grid = plot->grid()) {
        if (grid->xEnabled())
            ax << "xmajorgrids";
        if (grid->yEnabled())
            ax << "ymajorgrids";
        if (grid->xMinEnabled())
            ax << "xminorgrids" << "minor x tick num=4";
        if (grid->yMinEnabled())
            ax << "yminorgrids" << "minor y tick num=4";
        auto style = [&](const char *nm, const QPen &p) {
            ax << QString("%1 grid style={color={rgb,255:red,%2;green,%3;blue,%4}, line width=%5pt, "
                          "%6}")
                          .arg(nm).arg(p.color().red()).arg(p.color().green()).arg(p.color().blue())
                          .arg(num(qMax(0.2, p.widthF() * 0.75)), dash(p.style()));
        };
        style("major", grid->majPenX());
        style("minor", grid->minPenX());
    }
    ax << "legend pos=north east" << "legend cell align=left";

    QFile f(texPath);
    if (!f.open(QIODevice::WriteOnly | QIODevice::Text))
        return fail(f.errorString());
    QTextStream o(&f);
    o.setEncoding(QStringConverter::Utf8);
    o << "% pgfplots figure written by SciDAVis\n"
      << "% compile with: lualatex " << fi.fileName() << "   (or xelatex / pdflatex)\n"
      << "% a standalone figure; the size is not fixed here: set width/height in the axis options\n"
      << "% (or with \\pgfplotsset) or copy the tikzpicture into your document\n"
      << "\\documentclass[border=2pt]{standalone}\n"
      << "\\usepackage{pgfplots}\n"
      << "\\usepackage{pgfplotstable}\n"
      << "\\pgfplotsset{compat=newest}\n"
      << colorDefs.join('\n') << "\n\n"
      << "\\begin{document}\n"
      << tables.join('\n') << "\n"
      << "\\begin{tikzpicture}\n"
      << "\\begin{axis}[\n  " << ax.join(",\n  ") << "\n]\n"
      << plots.value(0).join('\n') << "\n"
      << "\\end{axis}\n";
    for (int p = 1; p <= 3; p++) {
        if (!plots.contains(p))
            continue;
        const bool t = p & 1, r = p & 2;
        QStringList second;
        scale(second, t ? QwtPlot::xTop : QwtPlot::xBottom, "x");
        scale(second, r ? QwtPlot::yRight : QwtPlot::yLeft, "y");
        second << (t ? "axis x line*=top" : "axis x line=none") << (r ? "axis y line*=right" : "axis y line=none");
        o << "\\begin{axis}[\n  " << second.join(",\n  ") << "\n]\n" << plots.value(p).join('\n') << "\n\\end{axis}\n";
    }
    o << "\\end{tikzpicture}\n"
      << "\\end{document}\n";
    o.flush();
    if (f.error() != QFileDevice::NoError)
        return fail(f.errorString());
    if (err && !skipped.isEmpty())
        *err = QObject::tr("These curves cannot be exported and were left out: %1").arg(skipped.join(", "));
    return true;
}

void exportDialog(Graph *g, QWidget *parent)
{
    if (!g)
        return;
    QString path = QFileDialog::getSaveFileName(parent, QObject::tr("Export to pgfplots"),
                                                      QString(), "LaTeX (*.tex)");
    if (path.isEmpty())
        return;
    if (QFileInfo(path).suffix().isEmpty())
        path += ".tex";
    QString err;
    if (!write(g, path, &err))
        QMessageBox::critical(parent, QObject::tr("Export Error"), err);
    else if (!err.isEmpty())
        QMessageBox::information(parent, QObject::tr("Export to pgfplots"), err);
}

} // namespace PgfplotsExport
