/***************************************************************************
    File                 : PrinterChoice.h
    Project              : SciDAVis
    Description          : The question which printer to use, the same for all windows
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *  This program is free software; you can redistribute it and/or modify   *
 *  it under the terms of the GNU General Public License as published by   *
 *  the Free Software Foundation; either version 2 of the License, or      *
 *  (at your option) any later version.                                    *
 *                                                                         *
 ***************************************************************************/
#ifndef PRINTERCHOICE_H
#define PRINTERCHOICE_H

#include <QApplication>
#include <QPrintDialog>
#include <QPrinter>
#include <QVariant>

//! False when the user cancels. The tests set the property "printToFile" of the application: then the
//! same pages are painted into this PDF file and no printer is asked.
inline bool choosePrinter(QPrinter &printer, QWidget *parent = nullptr, int lastPage = 0)
{
    const QString file = qApp->property("printToFile").toString();
    if (!file.isEmpty()) {
        printer.setOutputFormat(QPrinter::PdfFormat);
        printer.setOutputFileName(file);
        return true;
    }
    QPrintDialog dialog(&printer, parent);
    if (lastPage > 0)
        dialog.setMinMax(0, lastPage);
    return dialog.exec() == QDialog::Accepted;
}

#endif
