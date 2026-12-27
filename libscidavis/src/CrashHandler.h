/***************************************************************************
    File                 : CrashHandler.h
    Project              : SciDAVis
    Description          : Crash report with a backtrace (Windows) and the dialog that offers it
                           to the user on the next start.

 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *  This program is free software; you can redistribute it and/or modify   *
 *  it under the terms of the GNU General Public License as published by   *
 *  the Free Software Foundation; either version 2 of the License, or      *
 *  (at your option) any later version.                                    *
 *                                                                         *
 ***************************************************************************/
#ifndef CRASHHANDLER_H
#define CRASHHANDLER_H

#include <QString>

class QWidget;

namespace CrashHandler {

/*! Install the handler for unhandled exceptions, std::terminate and abort(). When the program
 *  crashes a text report (version, exception, backtrace) and a small minidump are written to the
 *  folder "crash" next to the program (the temp folder if that one is read-only).
 *  Call it first thing in main(). Only Windows is supported; elsewhere it does nothing. */
void install(const QString &version);

/*! Is the crash report switched on? It is the key CrashReports in the [General] part of
 *  scidavis.ini (true by default). */
bool enabled();

/*! Folder with the reports. */
QString reportDir();

/*! If the previous run left a report that has not been shown yet, tell the user and offer to open
 *  the bug tracker with the report. Call it once the main window is up. */
void offerLastReport(QWidget *parent);

} // namespace CrashHandler

#endif
