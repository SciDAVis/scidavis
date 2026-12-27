/***************************************************************************
        File                 : PythonScripting.cpp
        Project              : SciDAVis
--------------------------------------------------------------------
        Copyright            : (C) 2006 by Knut Franke
        Email (use @ for *)  : knut.franke*gmx.de
        Description          : Execute Python code from within SciDAVis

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
// get rid of a compiler warning
#ifdef _POSIX_C_SOURCE
#undef _POSIX_C_SOURCE
#endif
#include <Python.h>
#include <compile.h>
// eval.h no longer exists (merged into Python.h)
#include <frameobject.h>
#include <traceback.h>

#include <iostream>

// sorry for such meaningless macro names, but this way name collision is unlikely
#define qwezstringify(x) x2strtr(x)
#define x2strtr(x) #x

const char* pythonHome = qwezstringify(PYTHONHOME);

#undef qwezstringify
#undef x2strtr


#if PY_VERSION_HEX < 0x020400A1
typedef struct _traceback
{
    PyObject_HEAD struct _traceback *tb_next;
    PyFrameObject *tb_frame;
    int tb_lasti;
    int tb_lineno;
} PyTracebackObject;
#endif

#include "PythonScript.h"
#include "PythonScripting.h"
#include "ApplicationWindow.h"

#include <QObject>
#include <QStringList>
#include <QDir>
#include <QDateTime>
#include <QCoreApplication>

// includes sip.h, which undefines Qt's "slots" macro since SIP 4.6
#include "sipAPIscidavis.h"
extern "C" {
#if PY_MAJOR_VERSION < 3
void initsip();
void initQtCore();
void initQtGui();
void initscidavis();
#define PYUNICODE_AsUTF8 PyString_AsString
#define PYUNICODE_FromString PyString_FromString
#define PYLong_AsLong PyInt_AsLong
#define PYCodeObject_cast (PyCodeObject *)
#else
PyMODINIT_FUNC PyInit_scidavis(void);
#define PYUNICODE_AsUTF8 PyUnicode_AsUTF8
#define PYUNICODE_FromString PyUnicode_FromString
#define PYLong_AsLong PyLong_AsLong
#define PYCodeObject_cast
#endif
}

const char *PythonScripting::langName = "Python";

namespace {
//! Holds the GIL for the scope. Calls from the GUI thread may come while the IPython kernel thread
//! is running Python; touching the interpreter without the lock then crashes at random.
struct Gil
{
    PyGILState_STATE state;
    Gil() : state(PyGILState_Ensure()) { }
    ~Gil() { PyGILState_Release(state); }
};
} // namespace

QString PythonScripting::toString(PyObject *object, bool decref)
{
    QString ret;
    if (!object)
        return "";
    PyObject *repr = PyObject_Str(object);
    if (decref)
        Py_DECREF(object);
    if (!repr)
        return "";
    ret = PYUNICODE_AsUTF8(repr);
    Py_DECREF(repr);
    return ret;
}

PyObject *PythonScripting::eval(const QString &code, PyObject *argDict, const char *name)
{
    Gil gil;
    PyObject *args;
    if (argDict)
        args = argDict;
    else
        args = globals;
    PyObject *ret = NULL;
    PyObject *co = Py_CompileString(code.toUtf8().constData(), name, Py_eval_input);
    if (co) {
        ret = PyEval_EvalCode(PYCodeObject_cast co, globals, args);
        Py_DECREF(co);
    }
    return ret;
}

bool PythonScripting::exec(const QString &code, PyObject *argDict, const char *name)
{
    Gil gil;
    PyObject *args;
    if (argDict)
        args = argDict;
    else
        args = globals;
    PyObject *tmp = NULL;
    PyObject *co = Py_CompileString(code.toUtf8().constData(), name, Py_file_input);
    if (co) {
        tmp = PyEval_EvalCode(PYCodeObject_cast co, globals, args);
        Py_DECREF(co);
    }
    if (!tmp)
        return false;
    Py_DECREF(tmp);
    return true;
}

QString PythonScripting::errorMsg()
{
    if (!Py_IsInitialized())
        return "";
    Gil gil;
    PyObject *exception = 0, *value = 0, *traceback = 0;
    QString msg;
    if (!PyErr_Occurred())
        return "";

    PyErr_Fetch(&exception, &value, &traceback);
    PyErr_NormalizeException(&exception, &value, &traceback);
    if (PyErr_GivenExceptionMatches(exception, PyExc_SyntaxError)) {
        QString text = toString(PyObject_GetAttrString(value, "text"), true);
        msg.append(text + "\n");
        PyObject *offset = PyObject_GetAttrString(value, "offset");
        if (offset && PyLong_Check(offset)) {
            long off = PYLong_AsLong(offset) - 1;
            for (int i = 0; i < off && i < text.size(); i++)
                if (text[i] == '\t')
                    msg.append("\t");
                else
                    msg.append(" ");
            msg.append("^\n");
        }
        Py_XDECREF(offset);
        msg.append("SyntaxError: ");
        msg.append(toString(PyObject_GetAttrString(value, "msg"), true) + "\n");
        msg.append("at ").append(toString(PyObject_GetAttrString(value, "filename"), true));
        msg.append(":").append(toString(PyObject_GetAttrString(value, "lineno"), true));
        msg.append("\n");
        Py_XDECREF(exception);
        Py_XDECREF(value);
    } else {
        msg.append(toString(exception, true)).remove("exceptions.").append(": ");
        msg.append(toString(value, true));
        msg.append("\n");
    }

    if (traceback) {
        // Python >= 3.11 hides the frame/code structs: walk the traceback through attributes.
        PyObject *tb = traceback;
        Py_INCREF(tb);
        while (tb && tb != Py_None) {
            PyObject *fr = PyObject_GetAttrString(tb, "tb_frame");
            PyObject *code = fr ? PyObject_GetAttrString(fr, "f_code") : NULL;
            PyObject *fn = code ? PyObject_GetAttrString(code, "co_filename") : NULL;
            PyObject *nm = code ? PyObject_GetAttrString(code, "co_name") : NULL;
            PyObject *ln = PyObject_GetAttrString(tb, "tb_lineno");
            msg.append("at ").append(fn ? toString(fn, false) : QString("?"));
            msg.append(":").append(ln ? toString(ln, false) : QString("?"));
            if (nm) {
                const QString n = toString(nm, false);
                if (!n.isEmpty() && n != "?")
                    msg.append(" in ").append(n);
            }
            msg.append("\n");
            Py_XDECREF(fn);
            Py_XDECREF(nm);
            Py_XDECREF(ln);
            Py_XDECREF(code);
            Py_XDECREF(fr);
            PyObject *next = PyObject_GetAttrString(tb, "tb_next");
            Py_DECREF(tb);
            tb = next;
        }
        Py_XDECREF(tb);
        PyErr_Clear();
        Py_DECREF(traceback);
    }

    return msg;
}

//! Up to 3.6 the Python files lay next to the program; now they are in pylib/ and plugins/. An update
//! only adds files, so the old ones are moved to update/old-python (one of them may have been edited).
static void putAwayOldFiles()
{
    const QDir app(QCoreApplication::applicationDirPath());
    if (!app.exists("pylib/scidavisPlugins.py")) // not the portable folder
        return;
    static const char *const names[] = {
        "scidavisIPython.py",   "scidavisKernelDialog.py", "scidavisKernels.py",       "scidavisPanel.py",
        "scidavisPluginMath.py", "scidavisPluginUi.py",    "scidavisPlugins.py",       "scidavisRemote.py",
        "scidavisTools.py",     "scidavisUtil.py",         "scidavisrc.py",            "scidavisrc.pyc",
        "kernel/scidavis_kernel.py", "translations/py/uk.json", "translations/py/ru.json"
    };
    bool found = false;
    for (const char *name : names) {
        if (!app.exists(name))
            continue;
        const QString to = app.filePath("update/old-python/" + QFileInfo(name).fileName());
        app.mkpath("update/old-python");
        QFile::remove(to);
        found = QFile::rename(app.filePath(name), to) || found;
    }
    if (!found)
        return;
    QDir(app.filePath("__pycache__")).removeRecursively(); // only compiled copies of the files above
    QDir(app.filePath("kernel/__pycache__")).removeRecursively();
    app.rmdir("kernel"); // only if empty
    app.rmdir("translations/py");
}

PythonScripting::PythonScripting(ApplicationWindow *parent, bool batch)
    : ScriptingEnv(parent, langName)
{
    Q_UNUSED(batch)
    PyObject *mainmod = NULL, *scidavismod = NULL, *sysmod = NULL;
    globals = NULL;
    math = NULL;
    sys = NULL;
    d_initialized = false;
    bool apiExportOk = true;
    const bool alreadyInit = Py_IsInitialized() != 0;
    if (!alreadyInit) {
        // the interpreter lives in <exe dir>/python (portable, no system Python needed)
        static std::wstring home = QDir::toNativeSeparators(bundledHome()).toStdWString();
        Py_SetPythonHome(home.c_str());
        putAwayOldFiles();
#if PY_MAJOR_VERSION >= 3
        PyImport_AppendInittab("scidavis", &PyInit_scidavis);
#endif
        Py_Initialize();
        if (!Py_IsInitialized())
            return;
    }

    {
        Gil gil;
        if (alreadyInit) {
            mainmod = PyImport_ImportModule("__main__");
            if (!mainmod) {
                PyErr_Print();
                return;
            }
            globals = PyModule_GetDict(mainmod);
            Py_DECREF(mainmod);
        } else {
#if PY_MAJOR_VERSION < 3
#ifdef SIP_STATIC_MODULE
            initsip();
            initQtCore();
            initQtGui();
#endif
            initscidavis();
#endif
            mainmod = PyImport_AddModule("__main__");
            if (!mainmod) {
                PyErr_Print();
                return;
            }
            globals = PyModule_GetDict(mainmod);
        }

        if (!globals) {
            PyErr_Print();
            return;
        }
        Py_INCREF(globals);

        math = PyDict_New();
        if (!math)
            PyErr_Print();

        scidavismod = PyImport_ImportModule("scidavis");
        if (scidavismod) {
            PyDict_SetItemString(globals, "scidavis", scidavismod);
            PyObject *scidavisDict = PyModule_GetDict(scidavismod);
            apiExportOk = setQObject(d_parent, "app", scidavisDict);
            PyDict_SetItemString(scidavisDict, "mathFunctions", math);
            Py_DECREF(scidavismod);
        } else
            PyErr_Print();

        sysmod = PyImport_ImportModule("sys");
        if (sysmod) {
            sys = PyModule_GetDict(sysmod);
            Py_INCREF(sys);
            Py_DECREF(sysmod);
        } else
            PyErr_Print();
    }

    if (!apiExportOk)
        QMessageBox::warning(
                d_parent, tr("Failed to export SciDAVis API"),
                tr("Accessing SciDAVis functions or objects from Python code won't work."
                   "Probably your version of SIP differs from the one SciDAVis was compiled "
                   "against;"
                   "try updating SIP or recompiling SciDAVis."));

    d_initialized = true;
}

namespace {
//! environments that were made sys.stdout, the newest one last
QList<PythonScripting *> outputEnvs;

//! the existing Python wrapper of a QObject (new reference) or nullptr
PyObject *wrapperOf(QObject *obj)
{
    if (!sipAPI_scidavis)
        return nullptr;
    const sipTypeDef *type = sipFindType(obj->metaObject()->className());
    PyObject *w = type ? sipGetPyObject(obj, type) : nullptr;
    Py_XINCREF(w);
    return w;
}
} // namespace

void PythonScripting::takeOutput()
{
    // Redirect output to the print(const QString&) signal.
    // Also see method write(const QString&) and Python documentation on
    // sys.stdout and sys.stderr.
    outputEnvs.removeAll(this);
    outputEnvs.append(this);
    setQObject(this, "stdout", sys);
    setQObject(this, "stderr", sys);
}

void PythonScripting::redirectStdIO()
{
    takeOutput();
}

void PythonScripting::detachOutput(QObject *obj)
{
    PyObject *w = wrapperOf(obj);
    if (!w)
        return;
    for (const char *name : { "stdout", "stderr" }) {
        if (PySys_GetObject(name) != w)
            continue;
        PyObject *next = nullptr;
        if (!outputEnvs.isEmpty() && outputEnvs.last() != obj)
            next = sipConvertFromType(outputEnvs.last(), sipFindType("PythonScripting"), nullptr);
        if (!next) {
            PyErr_Clear();
            next = PySys_GetObject(name[3] == 'o' ? "__stdout__" : "__stderr__"); // borrowed
            if (!next)
                next = Py_None; // print() to None does nothing
            Py_INCREF(next);
        }
        PySys_SetObject(name, next);
        Py_DECREF(next);
    }
    sipSimpleWrapper *self = reinterpret_cast<sipSimpleWrapper *>(w);
    sipInstanceDestroyedEx(&self);
    Py_DECREF(w);
}

void PythonScripting::keepNewOutput(PyObject *&saved)
{
    if (outputEnvs.isEmpty() || outputEnvs.last() == this)
        return;
    PyObject *mine = wrapperOf(this);
    if (mine && mine == saved) {
        if (PyObject *w = sipConvertFromType(outputEnvs.last(), sipFindType("PythonScripting"), nullptr)) {
            Py_DECREF(saved);
            saved = w;
        } else
            PyErr_Clear();
    }
    Py_XDECREF(mine);
}

bool PythonScripting::initialize()
{
    if (!d_initialized || !Py_IsInitialized())
        return false;
    Gil gil;

    // A program started with "-x script" writes to the real stdout / stderr. That holds for its whole
    // life: an environment made later by a change of the language must not take the output away.
    static bool keepStdio = false;
    if (d_parent->batchMode())
        keepStdio = true;
    if (!keepStdio)
        takeOutput();
    bool initialized;
    initialized = loadInitFile(QDir::homePath() + "/scidavisrc");
    if (!initialized)
        initialized = loadInitFile(QDir::homePath() + "/.scidavisrc");
#ifdef PYTHON_CONFIG_PATH
    if (!initialized)
        initialized = loadInitFile(PYTHON_CONFIG_PATH "/scidavisrc");
    if (!initialized)
        initialized = loadInitFile(PYTHON_CONFIG_PATH "/.scidavisrc");
#endif
    if (!initialized)
        initialized = loadInitFile(QDir::rootPath() + "etc/scidavisrc");
    for (const char *dir : { "/pylib/", "/" }) // the portable folder; a build folder
        if (!initialized)
            initialized = loadInitFile(QCoreApplication::applicationDirPath() + dir + "scidavisrc");
    if (!initialized)
        initialized = loadInitFile("scidavisrc");

    // PyQt ends the whole program on an unhandled exception in a slot while sys.excepthook is the default one
    PyRun_SimpleString("try:\n"
                       "    import scidavisPlugins\n"
                       "    scidavisPlugins.install_error_hook()\n"
                       "except ImportError:\n"
                       "    pass\n");
    return true;
}

PythonScripting::~PythonScripting()
{
    if (Py_IsInitialized()) {
        Gil gil;
        outputEnvs.removeAll(this);
        detachOutput(this);
        Py_XDECREF(globals);
        Py_XDECREF(math);
        Py_XDECREF(sys);
    }
    globals = NULL;
    math = NULL;
    sys = NULL;
}

#ifndef PYTHON_UTIL_PATH
#define PYTHON_UTIL_PATH "."
#endif

QString PythonScripting::bundledHome()
{
    return QCoreApplication::applicationDirPath() + "/python";
}

bool PythonScripting::available()
{
    static const bool ok = [] {
        const QDir lib(bundledHome() + "/lib");
        const QStringList vers = lib.entryList({ "python3*" }, QDir::Dirs);
        for (const QString &v : vers)
            if (QFileInfo::exists(lib.filePath(v + "/os.py")))
                return true;
        return false;
    }();
    return ok;
}

bool PythonScripting::loadInitFile(const QString &path)
{
    if (!Py_IsInitialized())
        return false;
    Gil gil;
    PyRun_SimpleString("import sys\nsys.path.append('" PYTHON_UTIL_PATH "')");
    QString appDir = QDir::toNativeSeparators(QCoreApplication::applicationDirPath());
    appDir.replace('\\', "\\\\").replace('\'', "\\'");
    PyRun_SimpleString(QString("for p in ('%1\\\\pylib', '%1'):\n"
                               "    if p not in sys.path: sys.path.append(p)\n"
                               "del p\n")
                               .arg(appDir)
                               .toUtf8()
                               .constData());
    QFileInfo pyFile(path + ".py"), pycFile(path + ".pyc");
    bool success = false;
    if (pycFile.isReadable() && (pycFile.lastModified() >= pyFile.lastModified())) {
        // if we have a recent pycFile, use it
        FILE *f = fopen(pycFile.filePath().toLocal8Bit(), "rb");
        if (f) {
            success = PyRun_SimpleFileEx(f, pycFile.filePath().toLocal8Bit(), false) == 0;
            fclose(f);
        }
    } else if (pyFile.isReadable() && pyFile.exists()) {
        // try to compile pyFile to pycFile
        PyObject *compileModule = PyImport_ImportModule("py_compile");
        if (compileModule) {
            PyObject *compile = PyDict_GetItemString(PyModule_GetDict(compileModule), "compile");
            if (compile) {
                PyObject *pyArg = PYUNICODE_FromString(pyFile.filePath().toUtf8().constData());
                PyObject *pycArg = PYUNICODE_FromString(pycFile.filePath().toUtf8().constData());
                PyObject *tmp = (pyArg && pycArg)
                        ? PyObject_CallFunctionObjArgs(compile, pyArg, pycArg, NULL)
                        : NULL;
                Py_XDECREF(pyArg);
                Py_XDECREF(pycArg);
                if (tmp)
                    Py_DECREF(tmp);
                else
                    PyErr_Print();
            } else
                PyErr_Print();
            Py_DECREF(compileModule);
        } else
            PyErr_Print();
        pycFile.refresh();
        if (pycFile.isReadable() && (pycFile.lastModified() >= pyFile.lastModified())) {
            // run the newly compiled pycFile
            FILE *f = fopen(pycFile.filePath().toLocal8Bit(), "rb");
            if (f) {
                success = PyRun_SimpleFileEx(f, pycFile.filePath().toLocal8Bit(), false) == 0;
                fclose(f);
            }
        } else {
            QFile f(pyFile.filePath());
            if (f.open(QIODevice::ReadOnly | QIODevice::Text)) {
                QByteArray data = f.readAll();
                success = (PyRun_SimpleString(data.constData()) == 0);
                f.close();
            }
        }
    }
    return success;
}

bool PythonScripting::isRunning() const
{
    return Py_IsInitialized();
}

bool PythonScripting::setQObject(QObject *val, const char *name, PyObject *dict)
{
    if (!val || !Py_IsInitialized())
        return false;
    Gil gil;
    const sipTypeDef *klass = sipFindType(val->metaObject()->className());
    if (!klass)
        return false;
    PyObject *pyobj = sipConvertFromType(val, klass, NULL);
    if (!pyobj)
        return false;

    if (dict)
        PyDict_SetItemString(dict, name, pyobj);
    else if (globals)
        PyDict_SetItemString(globals, name, pyobj);
    Py_DECREF(pyobj);
    return true;
}

bool PythonScripting::setInt(int val, const char *name, PyObject *dict)
{
    Gil gil;
    PyObject *pyobj = Py_BuildValue("i", val);
    if (!pyobj)
        return false;
    if (dict)
        PyDict_SetItemString(dict, name, pyobj);
    else
        PyDict_SetItemString(globals, name, pyobj);
    Py_DECREF(pyobj);
    return true;
}

bool PythonScripting::setDouble(double val, const char *name, PyObject *dict)
{
    Gil gil;
    PyObject *pyobj = Py_BuildValue("d", val);
    if (!pyobj)
        return false;
    if (dict)
        PyDict_SetItemString(dict, name, pyobj);
    else
        PyDict_SetItemString(globals, name, pyobj);
    Py_DECREF(pyobj);
    return true;
}

const QStringList PythonScripting::mathFunctions() const
{
    Gil gil;
    QStringList flist;
    PyObject *key, *value;
#if PY_VERSION_HEX >= 0x02050000
    Py_ssize_t i = 0;
#else
    int i = 0;
#endif
    while (PyDict_Next(math, &i, &key, &value))
        if (PyCallable_Check(value))
            flist << PYUNICODE_AsUTF8(key);
    flist.sort();
    return flist;
}

const QString PythonScripting::mathFunctionDoc(const QString &name) const
{
    if (!Py_IsInitialized() || !math)
        return "";
    Gil gil;
    PyObject *mathf = PyDict_GetItemString(math, name.toLocal8Bit()); // borrowed
    if (!mathf)
        return "";
    PyObject *pydocstr = PyObject_GetAttrString(mathf, "__doc__"); // new
    QString qdocstr;
    if (pydocstr && PyUnicode_Check(pydocstr))
        qdocstr = QString::fromUtf8(PYUNICODE_AsUTF8(pydocstr));
    else
        PyErr_Clear();
    Py_XDECREF(pydocstr);
    return qdocstr;
}

const QStringList PythonScripting::fileExtensions() const
{
    QStringList extensions;
    extensions << "py"
               << "PY";
    return extensions;
}
