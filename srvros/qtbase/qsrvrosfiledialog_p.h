#pragma once
#include <QtCore/qfileinfo.h>
#include <QtCore/qpointer.h>
#include <QtCore/qtimer.h>
#include <QtWidgets/qmessagebox.h>
#include <qpa/qplatformdialoghelper.h>
#include <srvros/document_dialog.h>

QT_BEGIN_NAMESPACE

// Keep the real QFileDialog responsible for its properties, result and
// signals. Only take over requests representable by the desktop protocol.
class QSrvrOSFileDialogHelper final : public QPlatformFileDialogHelper
{
    QPointer<QWidget> owner;
    QUrl folder;
    QList<QUrl> files;
    QString filter;
    bool pending = false;

public:
    explicit QSrvrOSFileDialogHelper(QWidget *parent) : owner(parent) {}

    bool defaultNameFilterDisables() const override { return false; }
    QUrl directory() const override { return folder; }
    void setDirectory(const QUrl &url) override { folder = url; files.clear(); }
    void selectFile(const QUrl &file) override { files = {file}; }
    QList<QUrl> selectedFiles() const override { return files; }
    void setFilter() override {}
    void selectNameFilter(const QString &value) override { filter = value; }
    QString selectedNameFilter() const override
    {
        return filter.isEmpty() ? options()->nameFilters().value(0) : filter;
    }

    bool show(Qt::WindowFlags, Qt::WindowModality, QWindow *) override
    {
        const auto &o = options();
        if (o->testOption(QFileDialogOptions::DontUseNativeDialog)
            || (o->fileMode() != QFileDialogOptions::ExistingFile
                && o->fileMode() != QFileDialogOptions::AnyFile)
            || (!folder.isEmpty() && !folder.isLocalFile())
            || !o->mimeTypeFilters().isEmpty() || o->nameFilters().size() > 1
            || (!selectedNameFilter().isEmpty()
                && !cleanFilterList(selectedNameFilter()).contains(QStringLiteral("*"))))
            return false;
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
        QString hint = files.value(0).toLocalFile();
        if (hint.isEmpty() && folder.isLocalFile())
            hint = QDir::cleanPath(folder.toLocalFile()) + QLatin1Char('/');
        files.clear();
        char path[SRV_DOCUMENT_PATH];
        if (srv_document_dialog(save ? SRV_DOCUMENT_SAVE_AS : SRV_DOCUMENT_OPEN,
                                hint.toUtf8().constData(), path) != 1) {
            emit reject();
            return;
        }

        QString selected = QString::fromUtf8(path);
        const QString suffix = options()->defaultSuffix();
        if (save && !suffix.isEmpty() && !QFileInfo(selected).fileName().contains(QLatin1Char('.')))
            selected += QLatin1Char('.') + suffix;
        if (save && !options()->testOption(QFileDialogOptions::DontConfirmOverwrite)
            && QFileInfo::exists(selected)) {
            QPointer<QSrvrOSFileDialogHelper> guard(this);
            const auto answer = QMessageBox::question(owner, tr("Replace file?"),
                tr("Replace the existing file?"), QMessageBox::Yes | QMessageBox::Cancel,
                QMessageBox::Cancel);
            if (!guard)
                return;
            if (answer != QMessageBox::Yes) {
                emit reject();
                return;
            }
        }
        folder = QUrl::fromLocalFile(QFileInfo(selected).absolutePath());
        files = {QUrl::fromLocalFile(selected)};
        emit accept();
    }
};

QT_END_NAMESPACE
