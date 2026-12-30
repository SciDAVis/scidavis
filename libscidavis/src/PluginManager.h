/***************************************************************************
    File                 : PluginManager.h
    Description          : Python plugins in <app>/plugins/<id>/plugin.json and the
                           dialog that lists, switches on/off, installs and removes them
 ***************************************************************************/
/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#ifndef PLUGINMANAGER_H
#define PLUGINMANAGER_H

#include <QDialog>
#include <QHash>
#include <QList>
#include <QString>
#include <QStringList>

class QTreeWidget;
class QPushButton;
class QLabel;

struct PluginActionInfo
{
    QString id; //!< unique inside the plugin
    //! "analysis" (Analysis menus of tables and graphs), "plugins" (Plugins menu), "view" (View menu),
    //! "graph" (Graph menu) or
    //! "submenu" (the submenu of the plugin in Scripting)
    QString menu;
    QString call; //!< function of the plugin module, e.g. "dialog.open_dialog"
    QString text, toolTip, shortcut;
    QString icon; //!< a file of the plugin or the name of an icon of the program
    bool checkable = false, toolBar = false;
    bool separator = false; //!< a line above it in the submenu
};

struct PluginInfo
{
    QString id, dir, name, version, description, author, license, minVersion, module;
    int order = 0; //!< place of its entries in the menu; equal ones are sorted by the name
    bool enabled = true;
    bool compatible = true;
    QString error; //!< why the plugin cannot be used (bad json, too old program)
    QList<PluginActionInfo> actions;
    QString submenu, submenuTip;
    QHash<QString, QString> hooks; //!< event of the program -> function, see plugins/README.md
    QString startIf; //!< setting that asks for the hook "start" when the program starts
};

namespace PluginManager {
//! <app>/plugins
QString pluginsDir();
//! All plugins found in pluginsDir(); texts in the language lang ("uk", "en" ...)
QList<PluginInfo> scan(const QString &lang, const QStringList &disabled);
//! Reads one plugin.json
PluginInfo read(const QString &dir, const QString &lang);
//! Reads plugin.json metadata from a plugin zip archive without unpacking it to disk.
bool inspectZip(const QString &zip, PluginInfo *info, QString *error);
//! Unpacks a plugin zip into pluginsDir() (replacing an older copy); returns the plugin id or
//! an empty string and an error text
QString installZip(const QString &zip, QString *error);
//! Deletes the folder of the plugin
bool remove(const QString &id, QString *error);
}

class PluginDialog : public QDialog
{
    Q_OBJECT
public:
    PluginDialog(const QString &lang, const QStringList &disabled, QWidget *parent = nullptr);
    QStringList disabled() const { return d_disabled; }

Q_SIGNALS:
    //! plugins were switched on/off, installed or removed: menus must be rebuilt
    void pluginsChanged();

private:
    void fill();
    void install();
    void removeCurrent();
    void openFolder();
    void showDetails();

    QString d_lang;
    QStringList d_disabled;
    QList<PluginInfo> d_plugins;
    QTreeWidget *d_list;
    QLabel *d_details;
    QPushButton *d_remove;
    bool d_filling = false;
};

#endif // PLUGINMANAGER_H
