/***************************************************************************
    File                 : PluginManager.cpp
    Description          : Python plugins in <app>/plugins/<id>/plugin.json
 ***************************************************************************/
/***************************************************************************
 *  This program is free software; you can redistribute it and/or modify  *
 *  it under the terms of the GNU General Public License as published by  *
 *  the Free Software Foundation; either version 2 of the License, or     *
 *  (at your option) any later version.                                   *
 ***************************************************************************/
#include "PluginManager.h"
#include "globals.h"

#include <QApplication>
#include <QDesktopServices>
#include <QDialogButtonBox>
#include <QDir>
#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QMessageBox>
#include <QPushButton>
#include <QSet>
#include <QTreeWidget>
#include <QUrl>
#include <QVBoxLayout>
#include <QVersionNumber>
#include <QRegularExpression>

#include <algorithm>

#include <zlib.h>

namespace {

//! lang/uk.json of a plugin: {"English text": "translation"}; for "pt-br" also pt.json
QJsonObject translations(const QString &dir, const QString &lang)
{
    QJsonObject all;
    for (const QString &l : { lang.section('-', 0, 0), lang }) {
        QFile f(dir + "/lang/" + l + ".json");
        if (!f.open(QIODevice::ReadOnly))
            continue;
        const QJsonObject o = QJsonDocument::fromJson(f.readAll()).object();
        for (auto it = o.begin(); it != o.end(); ++it)
            all.insert(it.key(), it.value());
    }
    return all;
}

//! a text of plugin.json: a plain English string, translated in lang/, or {"en": "...", "uk": "..."}
QString localized(const QJsonValue &v, const QString &lang, const QJsonObject &texts)
{
    if (v.isString()) {
        const QString t = texts.value(v.toString()).toString();
        return t.isEmpty() ? v.toString() : t;
    }
    if (!v.isObject())
        return QString();
    const QJsonObject o = v.toObject();
    if (o.contains(lang))
        return o.value(lang).toString();
    if (o.contains("en"))
        return o.value("en").toString();
    return o.isEmpty() ? QString() : o.begin().value().toString();
}

quint16 le16(const char *p)
{
    return quint16(quint8(p[0])) | quint16(quint8(p[1])) << 8;
}
quint32 le32(const char *p)
{
    return quint32(le16(p)) | quint32(le16(p + 2)) << 16;
}

constexpr int MAX_ZIP_ENTRIES = 4096;
constexpr quint64 MAX_ZIP_ENTRY_BYTES = 64ULL * 1024ULL * 1024ULL;
constexpr quint64 MAX_ZIP_TOTAL_BYTES = 256ULL * 1024ULL * 1024ULL;

bool isSafeZipPath(const QString &name)
{
    if (name.isEmpty() || name.contains(QChar('\0')))
        return false;
    if (name.startsWith('/') || name.startsWith('\\'))
        return false;
    // Reject Windows drive-qualified paths like "C:foo" or "C:/foo"
    if (name.size() >= 2 && name[1] == QLatin1Char(':'))
        return false;
    const QString norm = QString(name).replace('\\', '/');
    const QStringList parts = norm.split('/', Qt::SkipEmptyParts);
    for (const QString &part : parts) {
        if (part == QLatin1String(".."))
            return false;
    }
    return true;
}

struct ZipEntry
{
    QString name;
    int method = 0;
    quint32 csize = 0;
    quint32 usize = 0;
    qsizetype dataOffset = 0;
    bool isDir = false;
};

bool parseZip(const QByteArray &z, QList<ZipEntry> *entriesOut, QString *error)
{
    if (z.size() < 22) {
        *error = QObject::tr("This is not a zip archive.");
        return false;
    }
    // end of central directory: signature 0x06054b50 within the last 64 KB + 22 bytes
    qsizetype eocd = -1;
    for (qsizetype i = z.size() - 22; i >= 0 && i >= z.size() - 22 - 65535; --i) {
        if (le32(z.constData() + i) == 0x06054b50) {
            eocd = i;
            break;
        }
    }
    if (eocd < 0) {
        *error = QObject::tr("This is not a zip archive.");
        return false;
    }
    const int entries = le16(z.constData() + eocd + 10);
    const qsizetype cdSize = qsizetype(le32(z.constData() + eocd + 12));
    qsizetype p = qsizetype(le32(z.constData() + eocd + 16));
    if (entries < 0 || entries > MAX_ZIP_ENTRIES || p < 0 || p > eocd || p + cdSize > eocd) {
        *error = QObject::tr("The zip archive is damaged.");
        return false;
    }
    quint64 totalUnpacked = 0;
    entriesOut->reserve(entries);
    for (int e = 0; e < entries; ++e) {
        if (p < 0 || p + 46 > eocd || le32(z.constData() + p) != 0x02014b50) {
            *error = QObject::tr("The zip archive is damaged.");
            return false;
        }
        const char *c = z.constData() + p;
        const quint16 versionMadeBy = le16(c + 4);
        const int method = le16(c + 10);
        const quint32 csize = le32(c + 20), usize = le32(c + 24);
        const int nlen = le16(c + 28), xlen = le16(c + 30), clen = le16(c + 32);
        const quint32 extAttr = le32(c + 38);
        const quint32 local = le32(c + 42);
        const qsizetype nextP = p + 46 + qsizetype(nlen) + qsizetype(xlen) + qsizetype(clen);
        if (nlen <= 0 || nextP > eocd) {
            *error = QObject::tr("The zip archive is damaged.");
            return false;
        }
        const QString name = QString::fromUtf8(c + 46, nlen);
        p = nextP;

        if (!isSafeZipPath(name)) {
            *error = QObject::tr("Unsafe file name in the archive: %1").arg(name);
            return false;
        }
        // Reject UNIX symbolic link entries instead of extracting them as plain files.
        const quint16 unixMode = quint16(extAttr >> 16);
        if ((versionMadeBy >> 8) == 3 && ((unixMode & 0170000) == 0120000)) {
            *error = QObject::tr("Symbolic links are not allowed in plugin archives: %1").arg(name);
            return false;
        }
        if (usize > MAX_ZIP_ENTRY_BYTES || totalUnpacked + usize > MAX_ZIP_TOTAL_BYTES) {
            *error = QObject::tr("The archive is too large to unpack safely.");
            return false;
        }
        totalUnpacked += usize;

        ZipEntry ze;
        ze.name = name;
        ze.method = method;
        ze.csize = csize;
        ze.usize = usize;
        ze.isDir = name.endsWith('/') || name.endsWith('\\');
        if (!ze.isDir) {
            if (method == 0 && usize != csize) {
                *error = QObject::tr("The zip archive is damaged.");
                return false;
            }
            if (qsizetype(local) + 30 > eocd || le32(z.constData() + local) != 0x04034b50) {
                *error = QObject::tr("The zip archive is damaged.");
                return false;
            }
            const char *l = z.constData() + local;
            const qsizetype data = qsizetype(local) + 30 + le16(l + 26) + le16(l + 28);
            if (data < 0 || data + qsizetype(csize) > eocd) {
                *error = QObject::tr("The zip archive is damaged.");
                return false;
            }
            ze.dataOffset = data;
        }
        entriesOut->append(ze);
    }
    return true;
}

bool readZipEntry(const QByteArray &z, const ZipEntry &ze, QByteArray *out, QString *error)
{
    if (ze.method == 0) {
        if (ze.usize != ze.csize) {
            *error = QObject::tr("The zip archive is damaged.");
            return false;
        }
        *out = z.mid(ze.dataOffset, qsizetype(ze.csize));
        return true;
    }
    if (ze.method == 8) {
        out->resize(qsizetype(ze.usize));
        z_stream s {};
        s.next_in = reinterpret_cast<Bytef *>(const_cast<char *>(z.constData() + ze.dataOffset));
        s.avail_in = ze.csize;
        s.next_out = reinterpret_cast<Bytef *>(out->data());
        s.avail_out = ze.usize;
        if (inflateInit2(&s, -MAX_WBITS) != Z_OK) {
            *error = "zlib";
            return false;
        }
        const int r = inflate(&s, Z_FINISH);
        inflateEnd(&s);
        if (r != Z_STREAM_END || s.total_out != ze.usize) {
            *error = QObject::tr("Cannot unpack %1 from the archive.").arg(ze.name);
            return false;
        }
        return true;
    }
    *error = QObject::tr("Unsupported compression in the archive (%1).").arg(ze.name);
    return false;
}

//! Unpacks a zip archive (stored and deflate entries) into dest; zlib does the inflating.
bool unzip(const QString &zipPath, const QString &dest, QString *error)
{
    QFile f(zipPath);
    if (!f.open(QIODevice::ReadOnly)) {
        *error = f.errorString();
        return false;
    }
    const QByteArray z = f.readAll();
    QList<ZipEntry> entries;
    if (!parseZip(z, &entries, error))
        return false;

    const QDir root(dest);
    const QString rootAbs = QDir::cleanPath(root.absolutePath()) + "/";
    for (const ZipEntry &ze : entries) {
        const QString target = QDir::cleanPath(root.absoluteFilePath(ze.name));
        if (!(target + "/").startsWith(rootAbs)) {
            *error = QObject::tr("Unsafe file name in the archive: %1").arg(ze.name);
            return false;
        }
        if (ze.isDir) {
            root.mkpath(target);
            continue;
        }
        QByteArray out;
        if (!readZipEntry(z, ze, &out, error))
            return false;
        root.mkpath(QFileInfo(target).absolutePath());
        QFile o(target);
        if (!o.open(QIODevice::WriteOnly) || o.write(out) != out.size()) {
            *error = o.errorString();
            return false;
        }
    }
    return true;
}

} // namespace

QString PluginManager::pluginsDir()
{
    return QCoreApplication::applicationDirPath() + "/plugins";
}

PluginInfo PluginManager::read(const QString &dir, const QString &lang)
{
    PluginInfo p;
    p.dir = dir;
    p.id = QFileInfo(dir).fileName();
    p.name = p.id;
    QFile f(dir + "/plugin.json");
    if (!f.open(QIODevice::ReadOnly)) {
        p.compatible = false;
        p.error = QObject::tr("plugin.json cannot be read");
        return p;
    }
    QJsonParseError err;
    const QJsonDocument doc = QJsonDocument::fromJson(f.readAll(), &err);
    if (!doc.isObject()) {
        p.compatible = false;
        p.error = QObject::tr("plugin.json: %1").arg(err.errorString());
        return p;
    }
    const QJsonObject o = doc.object();
    const QJsonObject texts = translations(dir, lang);
    const QString name = localized(o.value("name"), lang, texts);
    if (!name.isEmpty())
        p.name = name;
    p.version = o.value("version").toString();
    p.description = localized(o.value("description"), lang, texts);
    p.author = o.value("author").toString();
    p.license = o.value("license").toString();
    p.module = o.value("module").toString(p.id);
    p.minVersion = o.value("scidavis").toString();
    p.order = o.value("order").toInt();
    const QJsonObject sub = o.value("submenu").toObject();
    p.submenu = localized(sub.value("text"), lang, texts);
    p.submenuTip = localized(sub.value("tooltip"), lang, texts);
    const QJsonObject hooks = o.value("hooks").toObject();
    for (auto it = hooks.begin(); it != hooks.end(); ++it)
        p.hooks.insert(it.key(), it.value().toString());
    p.startIf = o.value("start_if").toString();
    if (!p.minVersion.isEmpty()
        && QVersionNumber(SciDAVis::version() >> 16, (SciDAVis::version() >> 8) & 0xff, SciDAVis::version() & 0xff)
                < QVersionNumber::fromString(p.minVersion)) {
        p.compatible = false;
        p.error = QObject::tr("needs SciDAVis %1 or newer").arg(p.minVersion);
    }
    for (const QJsonValue &v : o.value("actions").toArray()) {
        const QJsonObject a = v.toObject();
        PluginActionInfo ai;
        ai.id = a.value("id").toString();
        ai.menu = a.value("menu").toString("plugins");
        ai.call = a.value("call").toString();
        ai.text = localized(a.value("text"), lang, texts);
        ai.toolTip = localized(a.value("tooltip"), lang, texts);
        ai.shortcut = a.value("shortcut").toString();
        ai.icon = a.value("icon").toString();
        ai.checkable = a.value("checkable").toBool();
        ai.toolBar = a.value("toolbar").toBool();
        ai.separator = a.value("separator").toBool();
        if (!ai.call.isEmpty() && !ai.text.isEmpty())
            p.actions << ai;
    }
    return p;
}

QList<PluginInfo> PluginManager::scan(const QString &lang, const QStringList &disabled)
{
    QList<PluginInfo> out;
    const QDir d(pluginsDir());
    for (const QString &sub : d.entryList(QDir::Dirs | QDir::NoDotAndDotDot, QDir::Name)) {
        if (sub.startsWith('.') || !QFile::exists(d.filePath(sub + "/plugin.json")))
            continue;
        PluginInfo p = read(d.filePath(sub), lang);
        p.enabled = !disabled.contains(p.id);
        out << p;
    }
    std::sort(out.begin(), out.end(), [](const PluginInfo &a, const PluginInfo &b) {
        return a.name.localeAwareCompare(b.name) < 0;
    });
    return out;
}

bool PluginManager::inspectZip(const QString &zip, PluginInfo *info, QString *error)
{
    QFile f(zip);
    if (!f.open(QIODevice::ReadOnly)) {
        *error = f.errorString();
        return false;
    }
    const QByteArray z = f.readAll();
    QList<ZipEntry> entries;
    if (!parseZip(z, &entries, error))
        return false;

    const ZipEntry *manifest = nullptr;
    QSet<QString> topDirs;
    for (const ZipEntry &ze : entries) {
        const QString norm = QString(ze.name).replace('\\', '/');
        const QStringList parts = norm.split('/', Qt::SkipEmptyParts);
        if (parts.isEmpty())
            continue;
        if (!ze.isDir && parts.size() == 1 && parts[0] == QLatin1String("plugin.json")) {
            manifest = &ze;
            break;
        }
        if (parts.size() >= 1)
            topDirs.insert(parts[0]);
    }
    if (!manifest && topDirs.size() == 1) {
        const QString singleTop = *topDirs.begin();
        for (const ZipEntry &ze : entries) {
            const QString norm = QString(ze.name).replace('\\', '/');
            const QStringList parts = norm.split('/', Qt::SkipEmptyParts);
            if (!ze.isDir && parts.size() == 2 && parts[0] == singleTop
                && parts[1] == QLatin1String("plugin.json")) {
                manifest = &ze;
                break;
            }
        }
    }
    if (!manifest) {
        *error = QObject::tr("The archive has no plugin.json.");
        return false;
    }
    QByteArray raw;
    if (!readZipEntry(z, *manifest, &raw, error))
        return false;
    QJsonParseError jerr;
    const QJsonDocument doc = QJsonDocument::fromJson(raw, &jerr);
    if (!doc.isObject()) {
        *error = QObject::tr("plugin.json: %1").arg(jerr.errorString());
        return false;
    }
    const QJsonObject o = doc.object();
    const QString id = o.value("id").toString();
    static const QRegularExpression valid("^[A-Za-z_][A-Za-z0-9_\\-]*$");
    if (!valid.match(id).hasMatch()) {
        *error = QObject::tr("plugin.json has no valid \"id\".");
        return false;
    }
    if (info) {
        *info = PluginInfo();
        info->id = id;
        const QString n = localized(o.value("name"), QStringLiteral("en"), QJsonObject());
        info->name = n.isEmpty() ? id : n;
        info->version = o.value("version").toString();
        info->author = o.value("author").toString();
        info->description = localized(o.value("description"), QStringLiteral("en"), QJsonObject());
    }
    return true;
}

QString PluginManager::installZip(const QString &zip, QString *error)
{
    QDir root(pluginsDir());
    root.mkpath(".");
    const QString tmp = root.filePath(".install");
    QDir(tmp).removeRecursively();
    if (!unzip(zip, tmp, error)) {
        QDir(tmp).removeRecursively();
        return QString();
    }
    // plugin.json at the top of the zip, or in one folder inside it
    QString src = tmp;
    if (!QFile::exists(tmp + "/plugin.json")) {
        const QStringList subs = QDir(tmp).entryList(QDir::Dirs | QDir::NoDotAndDotDot);
        if (subs.size() == 1 && QFile::exists(tmp + "/" + subs[0] + "/plugin.json"))
            src = tmp + "/" + subs[0];
        else {
            *error = QObject::tr("The archive has no plugin.json.");
            QDir(tmp).removeRecursively();
            return QString();
        }
    }
    QJsonObject o;
    QFile f(src + "/plugin.json");
    if (f.open(QIODevice::ReadOnly)) {
        o = QJsonDocument::fromJson(f.readAll()).object();
        f.close(); // an open file keeps Windows from moving its folder
    }
    const QString id = o.value("id").toString();
    static const QRegularExpression valid("^[A-Za-z_][A-Za-z0-9_\\-]*$");
    if (!valid.match(id).hasMatch()) {
        *error = QObject::tr("plugin.json has no valid \"id\".");
        QDir(tmp).removeRecursively();
        return QString();
    }
    const QString target = root.filePath(id);
    const QString backup = root.filePath("." + id + ".backup");
    QDir(backup).removeRecursively();
    bool hadOld = false;
    if (QFileInfo::exists(target)) {
        if (!QDir().rename(target, backup)) {
            *error = QObject::tr("The old copy of the plugin cannot be replaced (%1). Is a file of it in use? "
                                 "Restart SciDAVis and try again.")
                             .arg(QDir::toNativeSeparators(target));
            QDir(tmp).removeRecursively();
            return QString();
        }
        hadOld = true;
    }
    if (!QDir().rename(src, target)) {
        if (hadOld)
            QDir().rename(backup, target);
        *error = QObject::tr("Cannot move the plugin to %1.").arg(QDir::toNativeSeparators(target));
        QDir(tmp).removeRecursively();
        return QString();
    }
    if (hadOld)
        QDir(backup).removeRecursively();
    QDir(tmp).removeRecursively();
    return id;
}

bool PluginManager::remove(const QString &id, QString *error)
{
    const QString dir = pluginsDir() + "/" + id;
    if (id.isEmpty() || id.contains('/') || id.contains('\\') || id.startsWith('.'))
        return false;
    if (!QDir(dir).removeRecursively()) {
        *error = QObject::tr("Some files of the plugin are in use; restart SciDAVis and delete the folder %1.")
                         .arg(QDir::toNativeSeparators(dir));
        return false;
    }
    return true;
}

// ------------------------------------------------------------------------------------------
PluginDialog::PluginDialog(const QString &lang, const QStringList &disabled, QWidget *parent)
    : QDialog(parent), d_lang(lang), d_disabled(disabled)
{
    setWindowTitle(tr("Plugins"));
    setObjectName("PluginDialog");
    resize(720, 440);

    d_list = new QTreeWidget(this);
    d_list->setObjectName("pluginList");
    d_list->setRootIsDecorated(false);
    d_list->setAlternatingRowColors(true);
    d_list->setHeaderLabels({ tr("Plugin"), tr("Version"), tr("Status") });
    d_list->header()->setSectionResizeMode(0, QHeaderView::Stretch);
    d_list->header()->setSectionResizeMode(1, QHeaderView::ResizeToContents);
    d_list->header()->setSectionResizeMode(2, QHeaderView::ResizeToContents);

    d_details = new QLabel(this);
    d_details->setWordWrap(true);
    d_details->setTextInteractionFlags(Qt::TextSelectableByMouse);
    d_details->setMinimumHeight(70);
    d_details->setAlignment(Qt::AlignTop | Qt::AlignLeft);

    auto *install = new QPushButton(tr("&Install from zip..."), this);
    install->setObjectName("installButton");
    d_remove = new QPushButton(tr("&Remove"), this);
    auto *folder = new QPushButton(tr("Open plugins &folder"), this);
    auto *close = new QDialogButtonBox(QDialogButtonBox::Close, this);

    auto *buttons = new QHBoxLayout();
    buttons->addWidget(install);
    buttons->addWidget(d_remove);
    buttons->addWidget(folder);
    buttons->addStretch();
    buttons->addWidget(close);

    auto *hint = new QLabel(tr("A plugin is a folder with plugin.json and Python code in %1. "
                               "Untick a plugin to hide its menu entries.")
                                    .arg(QDir::toNativeSeparators(PluginManager::pluginsDir())),
                            this);
    hint->setWordWrap(true);

    auto *l = new QVBoxLayout(this);
    l->addWidget(hint);
    l->addWidget(d_list, 1);
    l->addWidget(d_details);
    l->addLayout(buttons);

    connect(install, &QPushButton::clicked, this, &PluginDialog::install);
    connect(d_remove, &QPushButton::clicked, this, &PluginDialog::removeCurrent);
    connect(folder, &QPushButton::clicked, this, &PluginDialog::openFolder);
    connect(close, &QDialogButtonBox::rejected, this, &QDialog::accept);
    connect(d_list, &QTreeWidget::currentItemChanged, this, &PluginDialog::showDetails);
    connect(d_list, &QTreeWidget::itemChanged, this, [this](QTreeWidgetItem *it, int col) {
        if (d_filling || col != 0)
            return;
        const QString id = it->data(0, Qt::UserRole).toString();
        if (it->checkState(0) == Qt::Checked)
            d_disabled.removeAll(id);
        else if (!d_disabled.contains(id))
            d_disabled << id;
        emit pluginsChanged();
    });
    fill();
}

void PluginDialog::fill()
{
    d_filling = true;
    const QString current = d_list->currentItem() ? d_list->currentItem()->data(0, Qt::UserRole).toString()
                                                  : QString();
    d_list->clear();
    d_plugins = PluginManager::scan(d_lang, d_disabled);
    for (const PluginInfo &p : d_plugins) {
        auto *it = new QTreeWidgetItem(d_list);
        it->setText(0, p.name);
        it->setText(1, p.version);
        it->setText(2, !p.compatible ? p.error : (p.enabled ? tr("on") : tr("off")));
        it->setData(0, Qt::UserRole, p.id);
        it->setFlags(it->flags() | Qt::ItemIsUserCheckable);
        it->setCheckState(0, p.enabled ? Qt::Checked : Qt::Unchecked);
        if (!p.compatible)
            it->setForeground(2, palette().color(QPalette::Disabled, QPalette::Text));
        if (p.id == current)
            d_list->setCurrentItem(it);
    }
    if (!d_list->currentItem() && d_list->topLevelItemCount())
        d_list->setCurrentItem(d_list->topLevelItem(0));
    d_filling = false;
    showDetails();
}

void PluginDialog::showDetails()
{
    QTreeWidgetItem *it = d_list->currentItem();
    d_remove->setEnabled(it != nullptr);
    if (!it) {
        d_details->setText(d_plugins.isEmpty() ? tr("No plugins are installed.") : QString());
        return;
    }
    const QString id = it->data(0, Qt::UserRole).toString();
    for (const PluginInfo &p : d_plugins) {
        if (p.id != id)
            continue;
        QStringList menus;
        for (const PluginActionInfo &a : p.actions)
            menus << QString(a.text).remove('&').remove("...");
        QString html = "<b>" + p.name.toHtmlEscaped() + "</b>";
        if (!p.author.isEmpty())
            html += " &mdash; " + p.author.toHtmlEscaped();
        if (!p.license.isEmpty())
            html += " (" + p.license.toHtmlEscaped() + ")";
        html += "<br>" + p.description.toHtmlEscaped();
        if (!menus.isEmpty())
            html += "<br><i>" + tr("Menu entries:") + "</i> " + menus.join(", ").toHtmlEscaped();
        if (!p.error.isEmpty())
            html += "<br><font color='#c0392b'>" + p.error.toHtmlEscaped() + "</font>";
        html += "<br><small>" + QDir::toNativeSeparators(p.dir).toHtmlEscaped() + "</small>";
        d_details->setText(html);
    }
}

void PluginDialog::install()
{
    // SCIDAVIS_TEST_PLUGIN_ZIP: the tests give the archive without the file dialog
    QString zip = qEnvironmentVariable("SCIDAVIS_TEST_PLUGIN_ZIP");
    if (zip.isEmpty())
        zip = QFileDialog::getOpenFileName(this, tr("Install plugin"), QString(), tr("Plugin archives (*.zip)"));
    if (zip.isEmpty())
        return;
    QString error;
    PluginInfo preview;
    if (!PluginManager::inspectZip(zip, &preview, &error)) {
        QMessageBox::warning(this, tr("Install plugin"), error);
        return;
    }
    QString label = preview.name;
    if (!preview.version.isEmpty())
        label += " " + preview.version;
    const QString by = preview.author.isEmpty()
            ? tr("unknown author")
            : preview.author;
    if (QMessageBox::warning(
                this, tr("Install plugin"),
                tr("Install plugin \"%1\" (author: %2)?\n\n"
                   "Plugins contain Python code that runs inside SciDAVis. "
                   "Only install plugins from sources you trust.")
                        .arg(label, by),
                QMessageBox::Yes | QMessageBox::No, QMessageBox::No)
        != QMessageBox::Yes)
        return;
    const QString id = PluginManager::installZip(zip, &error);
    if (id.isEmpty()) {
        QMessageBox::warning(this, tr("Install plugin"), error);
        return;
    }
    d_disabled.removeAll(id);
    fill();
    for (int i = 0; i < d_list->topLevelItemCount(); ++i)
        if (d_list->topLevelItem(i)->data(0, Qt::UserRole).toString() == id)
            d_list->setCurrentItem(d_list->topLevelItem(i));
    emit pluginsChanged();
}

void PluginDialog::removeCurrent()
{
    QTreeWidgetItem *it = d_list->currentItem();
    if (!it)
        return;
    const QString id = it->data(0, Qt::UserRole).toString();
    if (QMessageBox::question(this, tr("Remove plugin"),
                              tr("Delete the plugin \"%1\" and its folder?").arg(it->text(0)))
        != QMessageBox::Yes)
        return;
    QString error;
    if (!PluginManager::remove(id, &error))
        QMessageBox::warning(this, tr("Remove plugin"), error);
    d_disabled.removeAll(id);
    fill();
    emit pluginsChanged();
}

void PluginDialog::openFolder()
{
    QDir().mkpath(PluginManager::pluginsDir());
    QDesktopServices::openUrl(QUrl::fromLocalFile(PluginManager::pluginsDir()));
}
