/***************************************************************************
    File                 : GnuplotExport.h
    Description          : Export of a 2D layer to a gnuplot script (+ data files) and
                           "open in gnuplot"
 ***************************************************************************/
#ifndef GNUPLOTEXPORT_H
#define GNUPLOTEXPORT_H

#include <QString>

class Graph;
class QWidget;

namespace GnuplotExport {
//! gnuplot executable: path from the preferences, else the one found in PATH, else empty.
QString findGnuplot();
//! Write <base>.plt and <base>_<n>.dat for the layer. Returns false and sets *err on failure.
bool write(Graph *g, const QString &pltPath, QString *err = nullptr);
//! Export the layer to a user-chosen .plt file (file dialog), optionally running it.
void exportDialog(Graph *g, QWidget *parent);
//! Write to a temporary folder and show the plot in a gnuplot window.
void openInGnuplot(Graph *g, QWidget *parent);
}

#endif
