// "Este equipo" inside Dolphin: equipo:/ lists the drives with their letters,
// the network locations and a few everyday tools, in groups.
// The list and the mounting come from nandios-equipo (the only place that knows
// the letters); a mounted drive is its real file:// folder, so Dolphin browses
// it as usual. See docs/31-este-equipo.md.
#include <KIO/WorkerBase>
#include <QCoreApplication>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>
#include <QUrl>
#include <sys/stat.h>

class KIOPluginForMetaData : public QObject
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID "org.kde.kio.worker.equipo" FILE "equipo.json")
};

static KIO::UDSEntry folder(const QString &name, const QString &title, const QString &icon)
{
    KIO::UDSEntry e;
    e.fastInsert(KIO::UDSEntry::UDS_NAME, name);
    e.fastInsert(KIO::UDSEntry::UDS_DISPLAY_NAME, title);
    e.fastInsert(KIO::UDSEntry::UDS_ICON_NAME, icon);
    e.fastInsert(KIO::UDSEntry::UDS_FILE_TYPE, S_IFDIR);
    e.fastInsert(KIO::UDSEntry::UDS_MIME_TYPE, QStringLiteral("inode/directory"));
    e.fastInsert(KIO::UDSEntry::UDS_ACCESS, 0500);
    return e;
}

class Worker : public KIO::WorkerBase
{
public:
    Worker(const QByteArray &pool, const QByteArray &app)
        : KIO::WorkerBase("equipo", pool, app)
    {
    }

    KIO::WorkerResult stat(const QUrl &url) override
    {
        const QString id = url.path().section(u'/', 1, 1);
        statEntry(id.isEmpty() ? folder(QStringLiteral("."), QStringLiteral("Este equipo"), QStringLiteral("nandios-lugar-equipo"))
                               : folder(id, id, QStringLiteral("drive-harddisk")));
        return KIO::WorkerResult::pass();
    }

    KIO::WorkerResult listDir(const QUrl &url) override
    {
        const QString id = url.path().section(u'/', 1, 1);
        QByteArray out;
        if (!id.isEmpty()) { // a drive that is not mounted yet: mount, then go there
            if (!run({QStringLiteral("--montar"), id}, out)) {
                return KIO::WorkerResult::fail(KIO::ERR_WORKER_DEFINED, QStringLiteral("No se pudo abrir la unidad."));
            }
            redirection(QUrl::fromLocalFile(QString::fromUtf8(out).trimmed()));
            return KIO::WorkerResult::pass();
        }
        if (!run({QStringLiteral("--listar")}, out)) {
            return KIO::WorkerResult::fail(KIO::ERR_WORKER_DEFINED, QStringLiteral("No se pudieron leer las unidades."));
        }
        listEntry(folder(QStringLiteral("."), QStringLiteral("Este equipo"), QStringLiteral("nandios-lugar-equipo")));
        const QJsonArray drives = QJsonDocument::fromJson(out).array();
        for (const QJsonValue &value : drives) {
            const QJsonObject d = value.toObject();
            KIO::UDSEntry e = folder(d.value(u"id").toString(), d.value(u"title").toString(), d.value(u"icon").toString());
            if (d.value(u"kind").toString() == u"tool") { // a program: opening it runs it
                e.replace(KIO::UDSEntry::UDS_FILE_TYPE, S_IFREG);
                e.replace(KIO::UDSEntry::UDS_MIME_TYPE, QStringLiteral("application/x-desktop"));
            } else {
                // not "inode/directory": no preview of the files over the disk icon
                e.replace(KIO::UDSEntry::UDS_MIME_TYPE, QStringLiteral("inode/mount-point"));
            }
            // Dolphin groups by type: this is the group's header
            e.fastInsert(KIO::UDSEntry::UDS_DISPLAY_TYPE, d.value(u"group").toString());
            const QString target = d.value(u"url").toString();
            if (!target.isEmpty()) {
                e.fastInsert(KIO::UDSEntry::UDS_URL, target);
            }
            listEntry(e);
        }
        return KIO::WorkerResult::pass();
    }

private:
    static bool run(const QStringList &args, QByteArray &out)
    {
        QProcess p;
        p.start(QStringLiteral("nandios-equipo"), args);
        if (!p.waitForFinished(120000) || p.exitStatus() != QProcess::NormalExit || p.exitCode() != 0) {
            return false;
        }
        out = p.readAllStandardOutput();
        return true;
    }
};

extern "C" int Q_DECL_EXPORT kdemain(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    app.setApplicationName(QStringLiteral("kio_equipo"));
    if (argc != 4) {
        return 1;
    }
    Worker worker(argv[2], argv[3]);
    worker.dispatchLoop();
    return 0;
}

#include "equipo.moc"
