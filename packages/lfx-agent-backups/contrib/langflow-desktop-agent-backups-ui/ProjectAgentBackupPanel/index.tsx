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
import useAlertStore from "@/stores/alertStore";

const defaultForm = (): AgentBackupSettings => ({
  repo: "",
  flows_dir: "flows",
  providers_registry: null,
  push: false,
  remote: "origin",
  branch: null,
  api_url: "http://127.0.0.1:7860",
});

export interface ProjectAgentBackupPanelProps {
  projectId: string;
}

export default function ProjectAgentBackupPanel({
  projectId,
}: ProjectAgentBackupPanelProps): JSX.Element | null {
  const { t } = useTranslation();
  const setErrorData = useAlertStore((state) => state.setErrorData);
  const setSuccessData = useAlertStore((state) => state.setSuccessData);
  const { data: settingsData, isLoading: settingsLoading } =
    useGetAgentBackupSettings({ projectId });
  const { data: statusData } = useGetAgentBackupStatus({ projectId });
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

  if (!projectId) {
    return null;
  }

  const onError = (error: unknown) => {
    setErrorData({
      title: t("project.agentBackups.errorTitle"),
      list: [getAxiosErrorDetail(error)],
    });
  };

  const handleSave = () => {
    saveSettings(
      { projectId, settings: form },
      {
        onSuccess: () => {
          setSuccessData({ title: t("project.agentBackups.saved") });
        },
        onError,
      },
    );
  };

  const handleSync = () => {
    saveSettings(
      { projectId, settings: form },
      {
        onSuccess: () => {
          runSync(
            { projectId },
            {
              onSuccess: (result) => {
                setSuccessData({
                  title: t("project.agentBackups.syncDone"),
                  list: result.message ? [result.message] : undefined,
                });
              },
              onError,
            },
          );
        },
        onError,
      },
    );
  };

  const handleRestore = (dryRun: boolean) => {
    runRestore(
      { projectId, dryRun },
      {
        onSuccess: (result) => {
          setSuccessData({
            title: dryRun
              ? t("project.agentBackups.restoreDryRunDone")
              : t("project.agentBackups.restoreDone"),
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
      <div className="mb-4 flex h-24 items-center justify-center rounded-lg border bg-background">
        <Loading />
      </div>
    );
  }

  return (
    <div
      className="mb-4 flex w-full flex-col gap-4 rounded-lg border bg-background p-4 shadow-sm"
      data-testid="project-agent-backups-panel"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold">
            {t("project.agentBackups.title")}
          </h2>
          <p className="mt-1 max-w-2xl text-xs text-muted-foreground">
            {t("project.agentBackups.description")}
          </p>
        </div>
        <Button
          data-testid="project-agent-backups-sync"
          disabled={busy || !form.repo.trim()}
          onClick={handleSync}
          size="sm"
          type="button"
        >
          <ForwardedIconComponent className="mr-2 h-4 w-4" name="GitBranch" />
          {t("project.agentBackups.syncNow")}
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="flex flex-col gap-2 md:col-span-2">
          <Label htmlFor={`agent-backups-repo-${projectId}`}>
            {t("project.agentBackups.repo")}
          </Label>
          <Input
            data-testid="project-agent-backups-repo"
            id={`agent-backups-repo-${projectId}`}
            onChange={(event) =>
              setForm((prev) => ({ ...prev, repo: event.target.value }))
            }
            placeholder="~/langflow-agent-git"
            value={form.repo}
          />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor={`agent-backups-flows-dir-${projectId}`}>
            {t("project.agentBackups.flowsDir")}
          </Label>
          <Input
            id={`agent-backups-flows-dir-${projectId}`}
            onChange={(event) =>
              setForm((prev) => ({ ...prev, flows_dir: event.target.value }))
            }
            value={form.flows_dir}
          />
        </div>
        <div className="flex items-center gap-2">
          <Switch
            checked={form.push}
            id={`agent-backups-push-${projectId}`}
            onCheckedChange={(checked) =>
              setForm((prev) => ({ ...prev, push: checked }))
            }
          />
          <Label htmlFor={`agent-backups-push-${projectId}`}>
            {t("project.agentBackups.pushAfterCommit")}
          </Label>
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor={`agent-backups-remote-${projectId}`}>
            {t("project.agentBackups.remote")}
          </Label>
          <Input
            id={`agent-backups-remote-${projectId}`}
            onChange={(event) =>
              setForm((prev) => ({ ...prev, remote: event.target.value }))
            }
            value={form.remote}
          />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor={`agent-backups-branch-${projectId}`}>
            {t("project.agentBackups.branch")}
          </Label>
          <Input
            id={`agent-backups-branch-${projectId}`}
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

      <div className="flex flex-wrap gap-2">
        <Button
          data-testid="project-agent-backups-save"
          disabled={busy || !form.repo.trim()}
          onClick={handleSave}
          size="sm"
          type="button"
          variant="outline"
        >
          {t("project.agentBackups.saveSettings")}
        </Button>
        <Button
          data-testid="project-agent-backups-restore-dry-run"
          disabled={busy || !form.repo.trim()}
          onClick={() => handleRestore(true)}
          size="sm"
          type="button"
          variant="outline"
        >
          {t("project.agentBackups.restoreDryRun")}
        </Button>
        <Button
          data-testid="project-agent-backups-restore"
          disabled={busy || !form.repo.trim()}
          onClick={() => setRestoreOpen(true)}
          size="sm"
          type="button"
          variant="destructive"
        >
          {t("project.agentBackups.restore")}
        </Button>
      </div>

      <div className="rounded-md bg-muted/40 p-3" role="status">
        <h3 className="text-xs font-medium">
          {t("project.agentBackups.lastStatusTitle")}
        </h3>
        {!status ? (
          <p className="mt-1 text-xs text-muted-foreground">
            {t("project.agentBackups.noStatus")}
          </p>
        ) : (
          <div className="mt-1 flex flex-col gap-1 text-xs">
            <p>
              {t("project.agentBackups.lastRun", {
                time: status.updated_at,
                action: status.action,
              })}
            </p>
            <p className={status.ok ? "text-foreground" : "text-destructive"}>
              {status.message}
            </p>
          </div>
        )}
      </div>

      <p className="text-xs text-muted-foreground">
        {t("project.agentBackups.credentialsNote")}
      </p>

      <DeleteConfirmationModal
        description={t("project.agentBackups.restoreConfirmDescription")}
        note={t("project.agentBackups.restoreConfirmNote")}
        onConfirm={() => handleRestore(false)}
        open={restoreOpen}
        setOpen={setRestoreOpen}
      />
    </div>
  );
}