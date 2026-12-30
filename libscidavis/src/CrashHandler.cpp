/***************************************************************************
    File                 : CrashHandler.cpp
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
#include "CrashHandler.h"
#include "ApplicationWindow.h"

#include <QApplication>
#include <QClipboard>
#include <QCoreApplication>
#include <QDateTime>
#include <QDesktopServices>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QMessageBox>
#include <QPushButton>
#include <QStandardPaths>
#include <QUrl>
#include <QUrlQuery>

#ifdef Q_OS_WIN
#include <windows.h>
#include <dbghelp.h>
#include <cstdarg>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <exception>
#endif

#ifdef SCIDAVIS_COVERAGE
extern "C" void __gcov_dump(void);
#endif

namespace CrashHandler {

bool enabled()
{
    return ApplicationWindow::getSettings().value("/General/CrashReports", true).toBool();
}

QString reportDir()
{
    QDir d(QCoreApplication::applicationDirPath());
    const QString p = d.filePath("crash");
    if (!QFileInfo(p).isSymLink() && QDir().mkpath(p)) {
        QFile probe(QDir(p).filePath(".w"));
        if (!QFileInfo(probe).isSymLink() && probe.open(QIODevice::WriteOnly)) {
            probe.close();
            probe.remove();
            return p;
        }
    }
    // the program folder is read-only (e.g., Program Files): use a private per-user directory
    QString base = QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation);
    if (base.isEmpty())
        base = QDir::homePath() + "/.scidavis";
    const QString t = base + "/crash";
    QDir().mkpath(t);
    QFile::setPermissions(t, QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ExeOwner);
    return t;
}

#ifdef Q_OS_WIN
namespace {

wchar_t g_dir[MAX_PATH + 1];
char g_version[128];
volatile LONG g_inside = 0;

// ---- dbghelp, loaded at run time (it is part of Windows, so no import library is needed) ----
typedef BOOL(WINAPI *SymInitializeFn)(HANDLE, PCSTR, BOOL);
typedef BOOL(WINAPI *SymFromAddrFn)(HANDLE, DWORD64, PDWORD64, PSYMBOL_INFO);
typedef DWORD(WINAPI *SymSetOptionsFn)(DWORD);
typedef BOOL(WINAPI *StackWalk64Fn)(DWORD, HANDLE, HANDLE, LPSTACKFRAME64, PVOID, PVOID, PVOID,
                                    PVOID, PVOID);
typedef PVOID(WINAPI *SymFunctionTableAccess64Fn)(HANDLE, DWORD64);
typedef DWORD64(WINAPI *SymGetModuleBase64Fn)(HANDLE, DWORD64);
typedef BOOL(WINAPI *MiniDumpWriteDumpFn)(HANDLE, DWORD, HANDLE, int, PVOID, PVOID, PVOID);

void out(HANDLE f, const char *fmt, ...)
{
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    const int n = _vsnprintf(buf, sizeof buf - 1, fmt, ap);
    va_end(ap);
    if (n > 0) {
        DWORD w;
        WriteFile(f, buf, (DWORD)n, &w, nullptr);
    }
}

const char *moduleOf(DWORD64 addr, char *name, size_t n, DWORD64 *base)
{
    HMODULE m = nullptr;
    if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS
                                   | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           (LPCWSTR)(uintptr_t)addr, &m)
        && m) {
        char path[MAX_PATH];
        if (GetModuleFileNameA(m, path, sizeof path)) {
            const char *s = strrchr(path, '\\');
            strncpy(name, s ? s + 1 : path, n - 1);
            name[n - 1] = 0;
            *base = (DWORD64)(uintptr_t)m;
            return name;
        }
    }
    strcpy(name, "?");
    *base = 0;
    return name;
}

void writeReport(CONTEXT *ctx, DWORD code, void *where, EXCEPTION_POINTERS *ep)
{
    if (InterlockedExchange(&g_inside, 1))
        return; // a crash inside the handler
    SYSTEMTIME st;
    GetLocalTime(&st);
    wchar_t base[MAX_PATH * 2];
    _snwprintf(base, MAX_PATH * 2 - 1, L"%s\\crash-%04d%02d%02d-%02d%02d%02d", g_dir, st.wYear,
               st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    wchar_t txt[MAX_PATH * 2 + 8];
    _snwprintf(txt, MAX_PATH * 2 + 7, L"%s.txt", base);
    HANDLE f = CreateFileW(txt, GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE)
        return;

    out(f, "SciDAVis crash report\r\nVersion: %s\r\n", g_version);
    out(f, "Time: %04d-%02d-%02d %02d:%02d:%02d\r\n", st.wYear, st.wMonth, st.wDay, st.wHour,
        st.wMinute, st.wSecond);
    out(f, "Exception: 0x%08lX at %p\r\nImage base: %p\r\n", (unsigned long)code, where,
        (void *)GetModuleHandleW(nullptr));
    char mod[MAX_PATH];
    DWORD64 mbase;
    moduleOf((DWORD64)(uintptr_t)where, mod, sizeof mod, &mbase);
    out(f, "Module: %s+0x%llX\r\n\r\nBacktrace:\r\n", mod,
        (unsigned long long)((DWORD64)(uintptr_t)where - mbase));

    HMODULE dbg = LoadLibraryExA("dbghelp.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!dbg) {
        char sysdir[MAX_PATH];
        UINT len = GetSystemDirectoryA(sysdir, MAX_PATH);
        if (len > 0 && len + 13 < MAX_PATH) {
            strcat(sysdir, "\\dbghelp.dll");
            dbg = LoadLibraryA(sysdir);
        }
    }
    if (dbg && ctx) {
        auto SymInitialize_ = (SymInitializeFn)GetProcAddress(dbg, "SymInitialize");
        auto SymSetOptions_ = (SymSetOptionsFn)GetProcAddress(dbg, "SymSetOptions");
        auto SymFromAddr_ = (SymFromAddrFn)GetProcAddress(dbg, "SymFromAddr");
        auto StackWalk64_ = (StackWalk64Fn)GetProcAddress(dbg, "StackWalk64");
        auto FuncTable_ = (SymFunctionTableAccess64Fn)GetProcAddress(dbg, "SymFunctionTableAccess64");
        auto ModBase_ = (SymGetModuleBase64Fn)GetProcAddress(dbg, "SymGetModuleBase64");
        HANDLE proc = GetCurrentProcess();
        if (SymInitialize_ && StackWalk64_ && FuncTable_ && ModBase_) {
            if (SymSetOptions_)
                SymSetOptions_(0x2 /*UNDNAME*/ | 0x10 /*DEFERRED_LOADS*/);
            SymInitialize_(proc, nullptr, TRUE);
            STACKFRAME64 sf;
            memset(&sf, 0, sizeof sf);
            sf.AddrPC.Offset = ctx->Rip;
            sf.AddrFrame.Offset = ctx->Rbp;
            sf.AddrStack.Offset = ctx->Rsp;
            sf.AddrPC.Mode = sf.AddrFrame.Mode = sf.AddrStack.Mode = AddrModeFlat;
            CONTEXT c = *ctx;
            if (!sf.AddrPC.Offset && !IsBadReadPtr((void *)(uintptr_t)c.Rsp, 8)) {
                // a call of a null pointer: the way back is on the top of the stack
                c.Rip = *(DWORD64 *)(uintptr_t)c.Rsp;
                c.Rsp += 8;
                sf.AddrPC.Offset = c.Rip;
                sf.AddrStack.Offset = c.Rsp;
            }
            for (int i = 0; i < 64; ++i) {
                if (!StackWalk64_(IMAGE_FILE_MACHINE_AMD64, proc, GetCurrentThread(), &sf, &c,
                                  nullptr, (PVOID)FuncTable_, (PVOID)ModBase_, nullptr))
                    break;
                if (!sf.AddrPC.Offset)
                    break;
                moduleOf(sf.AddrPC.Offset, mod, sizeof mod, &mbase);
                char name[600] = "";
                DWORD64 disp = 0;
                if (SymFromAddr_) {
                    alignas(8) char buf[sizeof(SYMBOL_INFO) + 512];
                    memset(buf, 0, sizeof buf);
                    PSYMBOL_INFO si = (PSYMBOL_INFO)buf;
                    si->SizeOfStruct = sizeof(SYMBOL_INFO);
                    si->MaxNameLen = 500;
                    if (SymFromAddr_(proc, sf.AddrPC.Offset, &disp, si))
                        _snprintf(name, sizeof name - 1, " %s+0x%llX", si->Name,
                                  (unsigned long long)disp);
                }
                out(f, "#%-2d %s+0x%llX%s\r\n", i, mod,
                    (unsigned long long)(sf.AddrPC.Offset - mbase), name);
            }
        }
    } else {
        out(f, "(dbghelp.dll is not available)\r\n");
    }
    CloseHandle(f);

    // a small minidump for the developers
    wchar_t dmp[MAX_PATH * 2 + 8];
    _snwprintf(dmp, MAX_PATH * 2 + 7, L"%s.dmp", base);
    HANDLE d = CreateFileW(dmp, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL,
                           nullptr);
    if (d != INVALID_HANDLE_VALUE && dbg) {
        auto Dump = (MiniDumpWriteDumpFn)GetProcAddress(dbg, "MiniDumpWriteDump");
        if (Dump) {
            MINIDUMP_EXCEPTION_INFORMATION info;
            info.ThreadId = GetCurrentThreadId();
            info.ExceptionPointers = ep;
            info.ClientPointers = FALSE;
            Dump(GetCurrentProcess(), GetCurrentProcessId(), d, 0 /*MiniDumpNormal*/,
                 ep ? &info : nullptr, nullptr, nullptr);
        }
        CloseHandle(d);
    } else if (d != INVALID_HANDLE_VALUE) {
        CloseHandle(d);
    }
#ifdef SCIDAVIS_COVERAGE // tests/coverage: a program that dies here writes no counters
    __gcov_dump();
#endif
}

LONG WINAPI unhandledFilter(EXCEPTION_POINTERS *ep)
{
    writeReport(ep->ContextRecord, ep->ExceptionRecord->ExceptionCode,
                ep->ExceptionRecord->ExceptionAddress, ep);
    return EXCEPTION_EXECUTE_HANDLER;
}

void reportHere(DWORD code)
{
    CONTEXT ctx;
    RtlCaptureContext(&ctx);
    writeReport(&ctx, code, (void *)(uintptr_t)ctx.Rip, nullptr);
}

void terminateHandler()
{
    reportHere(0xE0000001); // std::terminate (uncaught C++ exception)
    TerminateProcess(GetCurrentProcess(), 3);
}

void abortHandler(int)
{
    reportHere(0xE0000002); // abort() / qFatal()
    TerminateProcess(GetCurrentProcess(), 3);
}

} // namespace
#endif

void install(const QString &version)
{
#ifdef Q_OS_WIN
    const QString dir = QDir::toNativeSeparators(reportDir());
    const QString clipped = dir.left(MAX_PATH);
    clipped.toWCharArray(g_dir);
    g_dir[clipped.size()] = 0;
    strncpy(g_version, version.toUtf8().constData(), sizeof g_version - 1);
    g_version[sizeof g_version - 1] = 0;
    SetUnhandledExceptionFilter(unhandledFilter);
    std::set_terminate(terminateHandler);
    std::signal(SIGABRT, abortHandler);
    // no system "stopped working" window: the report is ours
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
#else
    Q_UNUSED(version)
#endif
}

void offerLastReport(QWidget *parent)
{
    const QDir d(reportDir());
    const QStringList reports = d.entryList(QStringList() << "crash-*.txt", QDir::Files,
                                            QDir::Name | QDir::Reversed);
    if (reports.isEmpty())
        return;
    const QString txt = d.filePath(reports.first());
    const QString shown = txt + ".shown";
    if (QFileInfo::exists(shown))
        return;
    QFile f(txt);
    if (!f.open(QIODevice::ReadOnly))
        return;
    const QString report = QString::fromUtf8(f.readAll());
    f.close();
    QFile(shown).open(QIODevice::WriteOnly);

    QMessageBox box(QMessageBox::Warning,
                    QCoreApplication::translate("CrashHandler", "SciDAVis closed unexpectedly"),
                    QCoreApplication::translate(
                            "CrashHandler",
                            "The program crashed the last time. A text report with the backtrace was "
                            "saved:\n%1\n\nThe text report holds the program version and function "
                            "names, not your project data. A companion .dmp minidump file in the "
                            "same folder holds thread stacks and registers, which may include "
                            "fragments of open data. Please send the text report to the developers: "
                            "it helps to fix the error.")
                            .arg(QDir::toNativeSeparators(txt)),
                    QMessageBox::NoButton, parent);
    QPushButton *gh = box.addButton(
            QCoreApplication::translate("CrashHandler", "Report on GitHub"),
            QMessageBox::AcceptRole);
    QPushButton *folder = box.addButton(
            QCoreApplication::translate("CrashHandler", "Open the folder"),
            QMessageBox::ActionRole);
    box.addButton(QMessageBox::Close);
    box.exec();
    if (box.clickedButton() == gh) {
        QApplication::clipboard()->setText(report);
        QUrl url("https://github.com/SciDAVis/scidavis/issues/new");
        QUrlQuery q;
        q.addQueryItem("title", "Crash report");
        q.addQueryItem("body",
                       "The program crashed. The report (also copied to the clipboard):\n\n```\n"
                               + report.left(3500) + "\n```\n\nWhat I was doing:\n");
        url.setQuery(q);
        QDesktopServices::openUrl(url);
    } else if (box.clickedButton() == folder) {
        QDesktopServices::openUrl(QUrl::fromLocalFile(d.absolutePath()));
    }
}

} // namespace CrashHandler
