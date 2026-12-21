import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import ForwardedIconComponent from "@/components/common/genericIconComponent";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loading } from "@/components/ui/loading";
import { Switch } from "@/components/ui/switch";
import { getAxiosErrorDetail } from "@/controllers/API/helpers/get-axios-error-message";
import {
  type AgentBackupSettings,
  useAgentBackupRestore,
  useAgentBackupSync,
  useGetAgentBackupSettings,
  useGetAgentBackupStatus,
  useSaveAgentBackupSettings,
} from "@/controllers/API/queries/extensions/use-agent-backups";
import DeleteConfirmationModal from "@/modals/deleteConfirmationModal";
import SettingsPageHeader from "@/pages/SettingsPage/components/SettingsPageHeader";
import useAlertStore from "@/stores/alertStore";

const defaultForm = (): AgentBackupSettings => ({
  repo: "",
  flows_dir: "flows",
  providers_registry: null,
  project: null,
  push: false,
  remote: "origin",
  branch: null,
  api_url: "http://127.0.0.1:7860",
});

export default function AgentBackupsSettingsPage(): JSX.Element {
  const { t } = useTranslation();
  const setErrorData = useAlertStore((state) => state.setErrorData);
  const setSuccessData = useAlertStore((state) => state.setSuccessData);
  const { data: settingsData, isLoading: settingsLoading } =
    useGetAgentBackupSettings();
  const { data: statusData } = useGetAgentBackupStatus();
  const { mutate: saveSettings, isPending: isSaving } =
    useSaveAgentBackupSettings();
  const { mutate: runSync, isPending: isSyncing } = useAgentBackupSync();
  const { mutate: runRestore, isPending: isRestoring } = useAgentBackupRestore();

  const [form, setForm] = useState<AgentBackupSettings>(defaultForm);
  const [restoreOpen, setRestoreOpen] = useState(false);

  useEffect(() => {
    if (settingsData?.settings) {
      setForm(settingsData.settings);
    }
  }, [settingsData?.settings]);

  const status = statusData?.status;
  const busy = isSaving || isSyncing || isRestoring;

  const onError = (error: unknown) => {
    setErrorData({
      title: t("settings.agentBackups.errorTitle"),
      list: [getAxiosErrorDetail(error)],
    });
  };

  const handleSave = () => {
    saveSettings(form, {
      onSuccess: () => {
        setSuccessData({ title: t("settings.agentBackups.saved") });
      },
      onError,
    });
  };

  const handleSync = () => {
    saveSettings(form, {
      onSuccess: () => {
        runSync(undefined, {
          onSuccess: (result) => {
            setSuccessData({
              title: t("settings.agentBackups.syncDone"),
              list: result.message ? [result.message] : undefined,
            });
          },
          onError,
        });
      },
      onError,
    });
  };

  const handleRestore = (dryRun: boolean) => {
    runRestore(
      { dryRun },
      {
        onSuccess: (result) => {
          setSuccessData({
            title: dryRun
              ? t("settings.agentBackups.restoreDryRunDone")
              : t("settings.agentBackups.restoreDone"),
            list: result.message ? [result.message] : undefined,
          });
          setRestoreOpen(false);
        },
        onError,
      },
    );
  };

  if (settingsLoading) {
    return (
      <div className="flex w-full flex-col gap-6">
        <SettingsPageHeader
          description={t("settings.agentBackups.pageDescription")}
          title={t("settings.agentBackups.pageTitle")}
        />
        <div className="flex h-48 items-center justify-center rounded-lg border bg-background">
          <Loading />
        </div>
      </div>
    );
  }

  return (
    <div className="flex w-full flex-col gap-6">
      <SettingsPageHeader
        description={t("settings.agentBackups.pageDescription")}
        title={t("settings.agentBackups.pageTitle")}
      >
        <Button
          data-testid="agent-backups-sync"
          disabled={busy || !form.repo.trim()}
          onClick={handleSync}
          type="button"
        >
          <ForwardedIconComponent className="mr-2 h-4 w-4" name="RefreshCw" />
          {t("settings.agentBackups.syncNow")}
        </Button>
      </SettingsPageHeader>

      <div className="rounded-lg border bg-background p-4 shadow-sm">
        <div className="grid gap-4 md:grid-cols-2">
          <div className="flex flex-col gap-2 md:col-span-2">
            <Label htmlFor="agent-backups-repo">
              {t("settings.agentBackups.repo")}
            </Label>
            <Input
              data-testid="agent-backups-repo"
              id="agent-backups-repo"
              onChange={(event) =>
                setForm((prev) => ({ ...prev, repo: event.target.value }))
              }
              placeholder="~/langflow-agent-git"
              value={form.repo}
            />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="agent-backups-flows-dir">
              {t("settings.agentBackups.flowsDir")}
            </Label>
            <Input
              id="agent-backups-flows-dir"
              onChange={(event) =>
                setForm((prev) => ({ ...prev, flows_dir: event.target.value }))
              }
              value={form.flows_dir}
            />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="agent-backups-project">
              {t("settings.agentBackups.projectFilter")}
            </Label>
            <Input
              id="agent-backups-project"
              onChange={(event) =>
                setForm((prev) => ({
                  ...prev,
                  project: event.target.value || null,
                }))
              }
              placeholder={t("settings.agentBackups.projectFilterHint")}
              value={form.project ?? ""}
            />
          </div>
          <div className="flex items-center gap-2">
            <Switch
              checked={form.push}
              id="agent-backups-push"
              onCheckedChange={(checked) =>
                setForm((prev) => ({ ...prev, push: checked }))
              }
            />
            <Label htmlFor="agent-backups-push">
              {t("settings.agentBackups.pushAfterCommit")}
            </Label>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="agent-backups-remote">
              {t("settings.agentBackups.remote")}
            </Label>
            <Input
              id="agent-backups-remote"
              onChange={(event) =>
                setForm((prev) => ({ ...prev, remote: event.target.value }))
              }
              value={form.remote}
            />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="agent-backups-branch">
              {t("settings.agentBackups.branch")}
            </Label>
            <Input
              id="agent-backups-branch"
              onChange={(event) =>
                setForm((prev) => ({
                  ...prev,
                  branch: event.target.value || null,
                }))
              }
              value={form.branch ?? ""}
            />
          </div>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            data-testid="agent-backups-save"
            disabled={busy || !form.repo.trim()}
            onClick={handleSave}
            type="button"
            variant="outline"
          >
            {t("settings.agentBackups.saveSettings")}
          </Button>
          <Button
            data-testid="agent-backups-restore-dry-run"
            disabled={busy || !form.repo.trim()}
            onClick={() => handleRestore(true)}
            type="button"
            variant="outline"
          >
            {t("settings.agentBackups.restoreDryRun")}
          </Button>
          <Button
            data-testid="agent-backups-restore"
            disabled={busy || !form.repo.trim()}
            onClick={() => setRestoreOpen(true)}
            type="button"
            variant="destructive"
          >
            {t("settings.agentBackups.restore")}
          </Button>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          {t("settings.agentBackups.credentialsNote")}
        </p>
      </div>

      <div className="rounded-lg border bg-muted/30 p-4" role="status">
        <h3 className="text-sm font-medium">
          {t("settings.agentBackups.lastStatusTitle")}
        </h3>
        {!status ? (
          <p className="mt-2 text-sm text-muted-foreground">
            {t("settings.agentBackups.noStatus")}
          </p>
        ) : (
          <div className="mt-2 flex flex-col gap-2 text-sm">
            <p>
              {t("settings.agentBackups.lastRun", {
                time: status.updated_at,
                action: status.action,
              })}
            </p>
            <p className={status.ok ? "text-foreground" : "text-destructive"}>
              {status.message}
            </p>
            {status.exports.length > 0 ? (
              <ul className="list-disc pl-5 text-xs text-muted-foreground">
                {status.exports.map((line) => (
                  <li key={`${line.flow_id}-${line.status}`}>
                    {line.status} · {line.name}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        )}
      </div>

      <DeleteConfirmationModal
        description={t("settings.agentBackups.restoreConfirmDescription")}
        note={t("settings.agentBackups.restoreConfirmNote")}
        onConfirm={() => handleRestore(false)}
        open={restoreOpen}
        setOpen={setRestoreOpen}
      />
    </div>
  );
}