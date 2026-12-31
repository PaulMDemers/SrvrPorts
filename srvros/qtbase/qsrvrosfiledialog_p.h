#pragma once
#include <QtCore/qfileinfo.h>
#include <QtCore/qpointer.h>
#include <QtCore/qtimer.h>
#include <QtCore/qvariant.h>
#include <QtWidgets/qmessagebox.h>
#include <qpa/qplatformdialoghelper.h>
#include <srvros/document_selection.h>

QT_BEGIN_NAMESPACE

// Keep the real QFileDialog responsible for its properties, result and
// signals. Only take over requests representable by the desktop protocol.
class QSrvrOSFileDialogHelper final : public QPlatformFileDialogHelper
{
    QPointer<QWidget> dialog;
    QUrl folder;
    QList<QUrl> files;
    QString filter, mimeFilter;
    srv_document_request request{};
    QStringList names, types;
    bool pending = false;

public:
    explicit QSrvrOSFileDialogHelper(QWidget *widget) : dialog(widget) {}

    bool defaultNameFilterDisables() const override { return false; }
    QUrl directory() const override { return folder; }
    void setDirectory(const QUrl &url) override { folder = url; files.clear(); }
    void selectFile(const QUrl &file) override { files = {file}; }
    QList<QUrl> selectedFiles() const override { return files; }
    void setFilter() override {}
    void selectNameFilter(const QString &value) override
    {
        filter = value;
        mimeFilter = options()->mimeTypeFilters().value(options()->nameFilters().indexOf(value));
    }
    QString selectedNameFilter() const override
    {
        const auto labels = options()->nameFilters();
        return labels.contains(filter) ? filter : labels.value(0);
    }
    void selectMimeTypeFilter(const QString &value) override
    {
        mimeFilter = value;
        filter = options()->nameFilters().value(options()->mimeTypeFilters().indexOf(value));
    }
    QString selectedMimeTypeFilter() const override
    {
        const auto filters = options()->mimeTypeFilters();
        return filters.contains(mimeFilter) ? mimeFilter : filters.value(0);
    }

    bool show(Qt::WindowFlags, Qt::WindowModality, QWindow *) override
    {
        if (!dialog) return false;
        dialog->setProperty(SRV_DOCUMENT_SELECTION_KEY, QVariant());
        const auto &o = options();
        const bool save = o->acceptMode() == QFileDialogOptions::AcceptSave;
        const bool directoryMode = o->fileMode() == QFileDialogOptions::Directory
                                   || o->fileMode() == QFileDialogOptions::DirectoryOnly;
        const bool multiple = o->fileMode() == QFileDialogOptions::ExistingFiles;
        if (o->testOption(QFileDialogOptions::DontUseNativeDialog)
            || (save && (directoryMode || multiple))
            || (!folder.isEmpty() && !folder.isLocalFile())
            || (!files.isEmpty() && !files.first().isLocalFile()))
            return false;

        request = {};
        request.version = SRV_DOCUMENT_BOUND;
        request.mode = directoryMode ? SRV_DOCUMENT_FOLDER : multiple ? SRV_DOCUMENT_OPEN_MANY
                     : save ? SRV_DOCUMENT_SAVE_AS : SRV_DOCUMENT_OPEN;
        names = o->nameFilters();
        types = o->mimeTypeFilters();
        if (!directoryMode && !types.isEmpty()) {
            if (types.size() > SRV_DOCUMENT_FILTERS)
                return false;
            // Qt may omit entries with no installed MIME description.
            // Keep one label per type even in a minimal desktop image.
            if (names.size() != types.size())
                names = types;
            for (const QString &type : std::as_const(types)) {
                auto &group = request.filter[request.filters];
                const QByteArray label = type.toUtf8();
                if (size_t(label.size()) >= sizeof(group.label)
                    || srv_document_mime(&group, label.constData()))
                    return false;
                qstrcpy(group.label, label.constData());
                if (type == selectedMimeTypeFilter())
                    request.selected = request.filters;
                ++request.filters;
            }
        } else if (!directoryMode && !(names.size() == 1 && cleanFilterList(names.first()) == QStringList{QStringLiteral("*")})) {
            if (names.size() > SRV_DOCUMENT_FILTERS)
                return false;
            for (const QString &name : std::as_const(names)) {
                auto &group = request.filter[request.filters];
                const QByteArray label = name.toUtf8();
                if (label.isEmpty() || size_t(label.size()) >= sizeof(group.label))
                    return false;
                qstrcpy(group.label, label.constData());
                // Qt's built-in parser limits the text inside parentheses
                // to ASCII and does not recognize escaped metacharacters.
                const auto open = name.lastIndexOf(QLatin1Char('('));
                const auto patterns = open >= 0 && name.endsWith(QLatin1Char(')'))
                    ? name.mid(open + 1, name.size() - open - 2).split(QLatin1Char(' '), Qt::SkipEmptyParts)
                    : cleanFilterList(name);
                if (patterns.isEmpty())
                    return false;
                for (const QString &pattern : patterns)
                    if (srv_document_pattern(&group, pattern.toUtf8().constData()))
                        return false;
                if (name == selectedNameFilter())
                    request.selected = request.filters;
                ++request.filters;
            }
        }
        QString hint = files.value(0).toLocalFile();
        if (hint.isEmpty() && folder.isLocalFile())
            hint = QDir::cleanPath(folder.toLocalFile()) + QLatin1Char('/');
        const QByteArray path = hint.toUtf8();
        if (size_t(path.size()) >= sizeof(request.path))
            return false;
        qstrcpy(request.path, path.constData());
        // open() returns before showing the picker. QDialog::exec() instead
        // consumes the same request immediately, before the timer fires.
        pending = true;
        QTimer::singleShot(0, this, [this] { exec(); });
        return true;
    }

    void hide() override { pending = false; }

    void exec() override
    {
        if (!pending)
            return;
        pending = false;
        const bool save = options()->acceptMode() == QFileDialogOptions::AcceptSave;
        files.clear();
        srv_document_selection checked;
        if (srv_document_select_bound(&request, &checked) <= 0) {
            emit reject();
            return;
        }
        const auto &result = checked.result;
        QString selected = QString::fromUtf8(result.paths[0]);
        const QString suffix = options()->defaultSuffix();
        if (save && !suffix.isEmpty() && !QFileInfo(selected).fileName().contains(QLatin1Char('.')))
            selected += QLatin1Char('.') + suffix;
        if (save && !options()->testOption(QFileDialogOptions::DontConfirmOverwrite)
            && QFileInfo::exists(selected)) {
            QPointer<QSrvrOSFileDialogHelper> guard(this);
            const auto answer = QMessageBox::question(dialog->parentWidget(), tr("Replace file?"),
                tr("Replace the existing file?"), QMessageBox::Yes | QMessageBox::Cancel,
                QMessageBox::Cancel);
            if (!guard)
                return;
            if (answer != QMessageBox::Yes) {
                emit reject();
                return;
            }
        }
        folder = QUrl::fromLocalFile(request.mode == SRV_DOCUMENT_FOLDER ? selected
                                                                        : QFileInfo(selected).absolutePath());
        files = {QUrl::fromLocalFile(selected)};
        for (int i = 1; i < result.count; ++i)
            files.append(QUrl::fromLocalFile(QString::fromUtf8(result.paths[i])));
        if (request.filters)
            mimeFilter = types.value(result.selected);
        if (request.filters && filter != names.at(result.selected)) {
            filter = names.at(result.selected);
            QPointer<QSrvrOSFileDialogHelper> guard(this);
            emit filterSelected(filter);
            if (!guard)
                return;
        }
        // A default suffix may have changed the actual destination.
        // Never attach a different file's snapshot to that URL.
        if (dialog && selected.toUtf8() == result.paths[0]) {
            QPointer<QSrvrOSFileDialogHelper> guard(this);
            dialog->setProperty(SRV_DOCUMENT_SELECTION_KEY,
                QByteArray(reinterpret_cast<const char *>(&checked), sizeof(checked)));
            if (!guard) return;
        }
        emit accept();
    }
};

QT_END_NAMESPACE
