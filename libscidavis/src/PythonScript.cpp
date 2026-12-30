/***************************************************************************
        File                 : PythonScript.cpp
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

#include "PythonScript.h"
#include "PythonScripting.h"
#include "ApplicationWindow.h"

#include <QObject>
#include <QSet>
#include <QVariant>

#include <cstring>
#include <iostream>
#if PY_MAJOR_VERSION >= 3
#define PYUNICODE_AsUTF8 PyUnicode_AsUTF8
#define PYUNICODE_FromString PyUnicode_FromString
#define PYLong_Check PyLong_Check
#define PYLong_AsLong PyLong_AsLong
#define PYCodeObject_cast
#else
#define PYUNICODE_AsUTF8 PyString_AsString
#define PYUNICODE_FromString PyString_FromString
#define PYLong_Check PyInt_Check
#define PYLong_AsLong PyInt_AsLong
#define PYCodeObject_cast (PyCodeObject *)
#endif
using namespace std;

namespace {
struct ScriptGil
{
    PyGILState_STATE state;
    ScriptGil() : state(PyGILState_Ensure()) { }
    ~ScriptGil() { PyGILState_Release(state); }
};
} // namespace

PythonScript::PythonScript(PythonScripting *env, const QString &code, QObject *context,
                           const QString &name)
    : Script(env, code, context, name)
{
    PyCode = nullptr;
    {
        ScriptGil gil;
        // Old: All scripts share a global namespace, and module top-level has its own nonstandard local
        // namespace
        modLocalDict = PyDict_New();
        // A bit of a hack, but we need either IndexError or len() from __builtins__.
        PyDict_SetItemString(modLocalDict, "__builtins__",
                             PyDict_GetItemString(this->env()->globalDict(), "__builtins__"));
        // New: Each script gets its own copy of the global namespace.
        // it is passed as both globals and locals, so top-level assignments are global to this script.
        modGlobalDict = PyDict_Copy(this->env()->globalDict());
        // To read and write program-wide globals, we provide "globals"
        // e.g. ">>> globals.remote_ctl_server = server"
        PyObject *ret;
        ret = PyRun_String("import __main__\n"
                           "globals = __main__",
                           Py_file_input, modLocalDict, modLocalDict);
        if (ret)
            Py_DECREF(ret);
        else
            PyErr_Print();
        ret = PyRun_String("import __main__\n"
                           "globals = __main__",
                           Py_file_input, modGlobalDict, modGlobalDict);
        if (ret)
            Py_DECREF(ret);
        else
            PyErr_Print();
    }
    // "self" is unique to each script, so they can't all run in the __main__ namespace
    setQObject(Context, "self");
}

PythonScript::~PythonScript()
{
    if (Py_IsInitialized()) {
        ScriptGil gil;
        PythonScripting::detachOutput(this); // the code may have kept sys.stdout
        Py_XDECREF(modLocalDict);
        Py_XDECREF(modGlobalDict);
        Py_XDECREF(PyCode);
        Py_XDECREF(stdoutSave);
        Py_XDECREF(stderrSave);
    }
    modLocalDict = nullptr;
    modGlobalDict = nullptr;
    PyCode = nullptr;
    stdoutSave = nullptr;
    stderrSave = nullptr;
}

void PythonScript::setContext(QObject *context)
{
    Script::setContext(context);
    setQObject(Context, "self");
}

bool PythonScript::compile(bool for_eval)
{
    bool success = false;
    QString errMsg;
    {
        ScriptGil gil;
        hasOldGlobals = Code.contains("\nglobal ") || (0 == Code.indexOf("global "));
        PyObject *topLevelLocal = hasOldGlobals ? modLocalDict : modGlobalDict;

        // Support for the convenient col() and cell() functions.
        // This can't be done anywhere else, because we need access to the local
        // variables self, i and j.
        if (Context && Context->inherits("Table")) {
            PyObject *ret = PyRun_String(
                    "def col(c,*arg):\n"
                    "\ttry: return self.column(type(c)==str and c or c-1).valueAt(arg[0]-1)\n"
                    "\texcept(IndexError): return self.column(type(c)==str and c or c-1).valueAt(i-1)\n"
                    "def cell(c,r):\n"
                    "\treturn self.cell(c,r)\n"
                    "def tablecol(t,c):\n"
                    "\treturn self.folder().rootFolder().table(t,True).column(type(c)==str and c or "
                    "c-1).valueAt(i-1)\n",
                    Py_file_input, topLevelLocal, topLevelLocal);
            if (ret)
                Py_DECREF(ret);
            else
                PyErr_Print();
        } else if (Context && Context->inherits("Matrix")) {
            PyObject *ret = PyRun_String("def cell(*arg):\n"
                                         "\ttry: return self.cell(arg[0],arg[1])\n"
                                         "\texcept(IndexError): return self.cell(i,j)\n",
                                         Py_file_input, topLevelLocal, topLevelLocal);
            if (ret)
                Py_DECREF(ret);
            else
                PyErr_Print();
        }
        Py_XDECREF(PyCode);
        // Simplest case: Code is a single expression
        PyCode = Py_CompileString(Code.toUtf8().constData(), Name.toUtf8().constData(),
                                  Py_eval_input);
        isExpression = PyCode != nullptr;

        if (PyCode) {
            success = true;
            isFunction = false;
        } else if (for_eval) {
            // Code contains statements (or errors) and we want to get a return
            // value from it.
            // So we wrap the code into a function definition,
            // execute that (as Py_file_input) and store the function object in PyCode.
            PyErr_Clear(); // silently ignore errors
            PyObject *key, *value;
#if PY_VERSION_HEX >= 0x02050000
            Py_ssize_t i = 0;
#else
            int i = 0;
#endif
            static const QSet<QString> pyKeywords = {
                QStringLiteral("False"),   QStringLiteral("None"),     QStringLiteral("True"),
                QStringLiteral("and"),     QStringLiteral("as"),       QStringLiteral("assert"),
                QStringLiteral("async"),   QStringLiteral("await"),    QStringLiteral("break"),
                QStringLiteral("class"),   QStringLiteral("continue"), QStringLiteral("def"),
                QStringLiteral("del"),     QStringLiteral("elif"),     QStringLiteral("else"),
                QStringLiteral("except"),  QStringLiteral("finally"),  QStringLiteral("for"),
                QStringLiteral("from"),    QStringLiteral("global"),   QStringLiteral("if"),
                QStringLiteral("import"),  QStringLiteral("in"),       QStringLiteral("is"),
                QStringLiteral("lambda"),  QStringLiteral("nonlocal"), QStringLiteral("not"),
                QStringLiteral("or"),      QStringLiteral("pass"),     QStringLiteral("raise"),
                QStringLiteral("return"),  QStringLiteral("try"),      QStringLiteral("while"),
                QStringLiteral("with"),    QStringLiteral("yield"),
            };
            QStringList params;
            while (PyDict_Next(topLevelLocal, &i, &key, &value)) {
                if (!PyUnicode_Check(key) || PyUnicode_IsIdentifier(key) != 1)
                    continue;
                const QString k = QString::fromUtf8(PYUNICODE_AsUTF8(key));
                if (k.isEmpty() || k == QLatin1String("__builtins__") || pyKeywords.contains(k))
                    continue;
                params << k;
            }
            params << QStringLiteral("**__scidavis_extra__");
            const QString signature = params.join(QLatin1Char(','));
            QString fdef = "def __doit__(" + signature + "):\n";
            fdef.append(Code);
            fdef.replace('\n', "\n\t");
            PyCode = Py_CompileString(fdef.toUtf8().constData(), Name.toUtf8().constData(),
                                      Py_file_input);
            if (PyCode) {
                PyObject *tmp = PyDict_New();
                Py_XDECREF(PyEval_EvalCode(PYCodeObject_cast PyCode, topLevelLocal, tmp));
                Py_DECREF(PyCode);
                PyCode = PyDict_GetItemString(tmp, "__doit__");
                Py_XINCREF(PyCode);
                Py_DECREF(tmp);
            }
            success = PyCode != NULL;
            isFunction = success && PyCallable_Check(PyCode);
        } else {
            // Code contains statements (or errors), but we do not need to get
            // a return value.
            PyErr_Clear(); // silently ignore errors
            PyCode = Py_CompileString(Code.toUtf8().constData(), Name.toUtf8().constData(),
                                      Py_file_input);
            success = PyCode != NULL;
            isFunction = false;
        }
        if (!success) {
            compiled = compileErr;
            errMsg = env()->errorMsg();
        } else
            compiled = isCompiled;
    }
    if (!success) {
        if (batchMode)
            cerr << errMsg.toStdString() << endl;
        else
            emit_error(errMsg, 0);
    }
    return success;
}

QVariant PythonScript::eval()
{
    RunGuard running(this);
    // An expression compiled with Py_eval_input works for both eval() and exec() (a formula is
    // evaluated for each row: it must not be compiled for each row);
    // a statement block compiled with Py_file_input must be recompiled for eval().
    if (!isFunction && !isExpression && compiled == isCompiled)
        compiled = notCompiled;
    if (compiled != isCompiled && !compile(true))
        return QVariant();

    QVariant qret;
    QString errMsg;
    {
        ScriptGil gil;
        PyObject *topLevelGlobal = hasOldGlobals ? env()->globalDict() : modGlobalDict;
        PyObject *topLevelLocal = hasOldGlobals ? modLocalDict : modGlobalDict;
        PyObject *pyret = nullptr;
        beginStdoutRedirect();
        struct RedirectGuard
        {
            PythonScript *self;
            ~RedirectGuard() { self->endStdoutRedirect(); }
        } guard { this };
        if (PyCallable_Check(PyCode)) {
            PyObject *empty_tuple = PyTuple_New(0);
            PyObject *kwargs = PyDict_New();
            if (empty_tuple && kwargs) {
                PyObject *k = nullptr, *v = nullptr;
                Py_ssize_t pos = 0;
                while (PyDict_Next(topLevelLocal, &pos, &k, &v)) {
                    if (!PyUnicode_Check(k) || PyUnicode_IsIdentifier(k) != 1)
                        continue;
                    const char *ks = PYUNICODE_AsUTF8(k);
                    if (ks && std::strcmp(ks, "__builtins__") == 0)
                        continue;
                    PyDict_SetItem(kwargs, k, v);
                }
                pyret = PyObject_Call(PyCode, empty_tuple, kwargs);
            }
            Py_XDECREF(kwargs);
            Py_XDECREF(empty_tuple);
        } else
            pyret = PyEval_EvalCode(PYCodeObject_cast PyCode, topLevelGlobal, topLevelLocal);
        if (!pyret) {
            errMsg = env()->errorMsg();
        } else {
            /* None */
            if (pyret == Py_None)
                qret = QVariant("");
            /* bool (must be checked before PyLong_Check since bool subclasses int in Python 3) */
            else if (PyBool_Check(pyret))
                qret = QVariant(pyret == Py_True);
            /* numeric types */
            else if (PyFloat_Check(pyret))
                qret = QVariant(PyFloat_AS_DOUBLE(pyret));
            else if (PyLong_Check(pyret)) {
                qlonglong v = PyLong_AsLongLong(pyret);
                if (v == -1 && PyErr_Occurred())
                    PyErr_Clear(); // overflow: fall through to string conversion
                else
                    qret = QVariant(v);
            } else if (PyNumber_Check(pyret)) {
                PyObject *number = PyNumber_Float(pyret);
                if (number) {
                    qret = QVariant(PyFloat_AS_DOUBLE(number));
                    Py_DECREF(number);
                } else
                    PyErr_Clear();
            }
            /* fallback: try to convert to (unicode) string */
            if (!qret.isValid()) {
                PyObject *pystring = PyObject_Str(pyret);
                if (pystring) {
                    qret = QVariant(QString::fromUtf8(PYUNICODE_AsUTF8(pystring)));
                    Py_DECREF(pystring);
                }
            }
            Py_DECREF(pyret);
            if (PyErr_Occurred()) {
                errMsg = env()->errorMsg();
                qret = QVariant();
            }
        }
    }
    if (!errMsg.isEmpty()) {
        emit_error(errMsg, 0);
        return QVariant();
    }
    return qret;
}

bool PythonScript::exec()
{
    RunGuard running(this);
    if (isFunction)
        compiled = notCompiled;
    if (compiled != Script::isCompiled && !compile(false))
        return false;

    bool ok = false;
    QString errMsg;
    {
        ScriptGil gil;
        PyObject *topLevelGlobal = hasOldGlobals ? env()->globalDict() : modGlobalDict;
        PyObject *topLevelLocal = hasOldGlobals ? modLocalDict : modGlobalDict;
        PyObject *pyret = nullptr;
        beginStdoutRedirect();
        struct RedirectGuard
        {
            PythonScript *self;
            ~RedirectGuard() { self->endStdoutRedirect(); }
        } guard { this };
        if (PyCallable_Check(PyCode)) {
            PyObject *empty_tuple = PyTuple_New(0);
            PyObject *kwargs = PyDict_New();
            if (empty_tuple && kwargs) {
                PyObject *k = nullptr, *v = nullptr;
                Py_ssize_t pos = 0;
                while (PyDict_Next(topLevelLocal, &pos, &k, &v)) {
                    if (!PyUnicode_Check(k) || PyUnicode_IsIdentifier(k) != 1)
                        continue;
                    const char *ks = PYUNICODE_AsUTF8(k);
                    if (ks && std::strcmp(ks, "__builtins__") == 0)
                        continue;
                    PyDict_SetItem(kwargs, k, v);
                }
                pyret = PyObject_Call(PyCode, empty_tuple, kwargs);
            }
            Py_XDECREF(kwargs);
            Py_XDECREF(empty_tuple);
        } else
            pyret = PyEval_EvalCode(PYCodeObject_cast PyCode, topLevelGlobal, topLevelLocal);
        if (pyret) {
            Py_DECREF(pyret);
            ok = true;
        } else {
            errMsg = env()->errorMsg();
        }
    }
    if (ok)
        return true;
    if (batchMode)
        cerr << errMsg.toStdString() << endl;
    else
        emit_error(errMsg, 0);

    return false;
}

void PythonScript::beginStdoutRedirect()
{
    if (!batchMode && env() && env()->sysDict()) {
        Py_XDECREF(stdoutSave);
        Py_XDECREF(stderrSave);
        stdoutSave = PyDict_GetItemString(env()->sysDict(), "stdout");
        Py_XINCREF(stdoutSave);
        stderrSave = PyDict_GetItemString(env()->sysDict(), "stderr");
        Py_XINCREF(stderrSave);
        env()->setQObject(this, "stdout", env()->sysDict());
        env()->setQObject(this, "stderr", env()->sysDict());
    }
}

void PythonScript::endStdoutRedirect()
{
    if (!batchMode && env() && env()->sysDict()) {
        if (stdoutSave) {
            env()->keepNewOutput(stdoutSave);
            PyDict_SetItemString(env()->sysDict(), "stdout", stdoutSave);
            Py_DECREF(stdoutSave);
            stdoutSave = nullptr;
        }
        if (stderrSave) {
            env()->keepNewOutput(stderrSave);
            PyDict_SetItemString(env()->sysDict(), "stderr", stderrSave);
            Py_DECREF(stderrSave);
            stderrSave = nullptr;
        }
    }
}

bool PythonScript::setQObject(QObject *val, const char *name)
{
    if (!Py_IsInitialized())
        return false;
    ScriptGil gil;
    if (!PyDict_GetItemString(modLocalDict, name))
        compiled = notCompiled;
    return (env()->setQObject(val, name, modLocalDict)
            && env()->setQObject(val, name, modGlobalDict));
}

bool PythonScript::setInt(int val, const char *name)
{
    if (!Py_IsInitialized())
        return false;
    ScriptGil gil;
    if (!PyDict_GetItemString(modLocalDict, name))
        compiled = notCompiled;
    return (env()->setInt(val, name, modLocalDict) && env()->setInt(val, name, modGlobalDict));
}

bool PythonScript::setDouble(double val, const char *name)
{
    if (!Py_IsInitialized())
        return false;
    ScriptGil gil;
    if (!PyDict_GetItemString(modLocalDict, name))
        compiled = notCompiled;
    return (env()->setDouble(val, name, modLocalDict)
            && env()->setDouble(val, name, modGlobalDict));
}
